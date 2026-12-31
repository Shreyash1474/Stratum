"use client";
import {apiFetch} from "./ui/api";
import {validExecutionId} from "./ui/workflow-approval-data";
import {useEffect,useState} from "react";
import {recorded,entryGap,entryPercent,limits,NAMES,type Trace} from "./ui/workflow-trace-data";

type Job={id:string;tool_name:string;status:string;approval_state:string;attempts:number;created_at:string;updated_at:string;expires_at:string;approved_at?:string|null;error_code:string|null};
type Details=Job&{trace:Trace|null};
const ACTIVE=["ready","running","awaiting_approval"];
const title=(s:string)=>s.replaceAll("_"," ");
const timestamp=(s?:string|null)=>s&&Number.isFinite(Date.parse(s))?new Date(s).toLocaleString():"Not recorded";
const ms=(n:number)=>n.toFixed(2)+" ms";
function Status({value}:{value:string}){const tone=value==="completed"||value==="approved"?"success":value==="failed"||value==="rejected"?"error":ACTIVE.includes(value)?"warning":"neutral";return <span className={"wo-status "+tone}><i/>{title(value)}</span>}
async function request<T>(path:string,method="GET",signal?:AbortSignal):Promise<T>{
 const r=await apiFetch("/agent/executions"+path,{method,signal,cache:"no-store"});
 if(!r.ok)throw new Error("Workflow request failed ("+r.status+")");return r.json();
}
function ExecutionTrace({trace,tool}:{trace:Trace;tool:string}){
 const [index,setIndex]=useState(0);
 const nodes=trace.nodes,current=nodes[index],end=nodes[nodes.length-1].elapsed_ms;
 return <section className="wo-trace" aria-label="Recorded execution trace">
  <div className="wo-section-head"><div><h2>Recorded execution path</h2><p className="muted">LangGraph node entries · completed snapshot</p></div><span className="wo-mono">{trace.graph_steps} steps / {trace.tool_calls} tool calls</span></div>
  <div className="wo-path-scroll" tabIndex={0} aria-label="Scrollable execution path">
   <div className="wo-path">{nodes.map((n,i)=><div key={n.node} className="wo-step"><button className={"wo-node "+(index===i?"selected":"")} aria-pressed={index===i} onClick={()=>setIndex(i)}><span className="wo-mono wo-node-tag">ENTRY {i+1} <span className="wo-entry-dot"/></span><strong>{NAMES[n.node]}</strong><span className="wo-mono">+{ms(n.elapsed_ms)}</span></button>{i<nodes.length-1&&<span aria-hidden="true" className="wo-connector">→</span>}</div>)}</div>
  </div>
  <div className="wo-timeline">
   <div className="wo-section-head"><h3>Elapsed time to node entry</h3><span className="wo-mono">0 – {ms(end)}</span></div>
   {nodes.map((n,i)=><button key={n.node} className={"wo-time-row "+(index===i?"selected":"")} aria-pressed={index===i} onClick={()=>setIndex(i)}><span>{NAMES[n.node]}</span><span className="wo-track" aria-hidden="true"><span style={{width:entryPercent(trace,i)+"%"}}/><i style={{left:entryPercent(trace,i)+"%"}}/></span><code>{ms(n.elapsed_ms)}</code></button>)}
  </div>
  <div className="wo-node-inspector" aria-label="Node inspector"><div><span className="wo-mono muted">SELECTED NODE</span><h3>{NAMES[current.node]}</h3><code>{current.node}</code></div><dl><dt>Entry from graph start</dt><dd>{ms(current.elapsed_ms)}</dd><dt>Gap since previous entry</dt><dd>{index?ms(entryGap(trace,index)!):"Not applicable"}</dd><dt>Tool</dt><dd>{current.node==="execute_tool"?title(tool):"Not applicable"}</dd></dl></div>
  <p className="wo-note">Entry gaps include intervening work and overhead; they are not measured node durations. Finalize entry is not total completion time. No tool arguments or outputs are persisted in this trace.</p>
  <div className="wo-budget"><h3>Execution limits</h3><div>{limits(trace).map(([k,v])=><div key={k}><small>{title(k)}</small><strong>{v}</strong></div>)}</div></div>
 </section>
}
export function WorkflowStudio({initialExecution=""}:{initialExecution?:string}){
 const [direct,setDirect]=useState(initialExecution),[lookup,setLookup]=useState(initialExecution);
 const [jobs,setJobs]=useState<Job[]>([]),[selected,setSelected]=useState(initialExecution),[detail,setDetail]=useState<Details|null>(null),[page,setPage]=useState(0),[more,setMore]=useState(false),[refresh,setRefresh]=useState(0),[listError,setListError]=useState(""),[detailError,setDetailError]=useState(""),[loading,setLoading]=useState(true),[inspecting,setInspecting]=useState(false),[busy,setBusy]=useState(false),[confirm,setConfirm]=useState(false),[filter,setFilter]=useState("all"),[search,setSearch]=useState("");
 useEffect(()=>{const controller=new AbortController();setLoading(true);setJobs([]);setMore(false);setListError("");request<{items:Job[];has_more:boolean}>("?limit=20&offset="+page*20,"GET",controller.signal).then(r=>{if(!controller.signal.aborted){setJobs(r.items);setMore(r.has_more);setSelected(s=>direct?s:r.items.some(j=>j.id===s)?s:"");setLoading(false)}}).catch(e=>{if(!controller.signal.aborted){setListError(e.message);if(!direct)setSelected("");setLoading(false)}});return()=>controller.abort()},[page,refresh]);
 useEffect(()=>{const controller=new AbortController();setDetail(null);setDetailError("");setConfirm(false);setInspecting(false);if(selected&&!loading&&(direct===selected||jobs.some(j=>j.id===selected))){setInspecting(true);request<Details>("/"+encodeURIComponent(selected)+"/inspect","GET",controller.signal).then(r=>{if(!controller.signal.aborted){if(r.id!==selected)throw new Error("Execution identity mismatch");setDetail(r);setInspecting(false)}}).catch(e=>{if(!controller.signal.aborted){setDetailError(e.message);setInspecting(false)}})}return()=>controller.abort()},[selected,loading,jobs,direct]);
 const reload=()=>{setDetail(null);setConfirm(false);setLoading(true);setRefresh(x=>x+1)};
 async function cancel(){if(!detail||busy||!confirm)return;setBusy(true);setDetailError("");try{await request("/"+encodeURIComponent(detail.id)+"/cancel","POST");reload()}catch(e){setDetail(null);setDetailError(e instanceof Error?e.message:"Cancellation failed")}finally{setConfirm(false);setBusy(false)}}
 const visible=jobs.filter(j=>(filter==="all"||(filter==="active"?ACTIVE.includes(j.status):j.status===filter))&&(j.tool_name+" "+j.id).toLowerCase().includes(search.trim().toLowerCase()));
 const changePage=(next:number)=>{setDirect("");setSelected("");setDetail(null);setLoading(true);setPage(next)};
 return <div className="wo-workspace">
  <section className="intro"><div><h1>Workflow observatory</h1><p className="muted">Inspect your durable agent executions, approval checkpoints and recorded LangGraph paths.</p></div><button className="secondary" disabled={busy||loading} onClick={reload}>Refresh executions</button></section>
  <div className="wo-stats" aria-label="Current execution page statistics">{[["Executions",jobs.length],["Completed",jobs.filter(j=>j.status==="completed").length],["Active",jobs.filter(j=>ACTIVE.includes(j.status)).length],["Failed",jobs.filter(j=>j.status==="failed").length]].map(([label,value])=><div key={label}><small>{label}</small><strong>{loading?"—":value}</strong></div>)}<div><small>Scope</small><strong className="wo-scope">Your executions</strong><small>Page {page+1} · up to 20</small></div></div>
  <div className="wo-split">
   <section className="panel wo-queue"><div className="wo-section-head"><h2>Execution register</h2><span className="wo-mono muted">{visible.length} / {jobs.length}</span></div>
    <form className="wo-id-lookup" onSubmit={e=>{e.preventDefault();const id=lookup.trim().toLowerCase();if(!validExecutionId(id)||busy||loading)return;setDetail(null);setLoading(true);setDirect(id);setSelected(id);setRefresh(x=>x+1)}}><label>Inspect by execution ID<input value={lookup} onChange={e=>setLookup(e.target.value)} placeholder="Exact execution UUID"/></label><button type="submit" className="secondary" disabled={busy||loading||!validExecutionId(lookup.trim())}>Open execution</button></form>
    <label>Find on this page<input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Tool or execution ID"/></label>
    <label>Status<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All statuses</option><option value="active">Active</option>{["completed","failed","cancelled","expired","rejected"].map(s=><option key={s} value={s}>{title(s)}</option>)}</select></label>
    {listError&&<p role="alert" className="error">{listError}</p>}
    {loading?<p role="status" className="muted">Loading executions…</p>:!listError&&<div className="wo-job-list">{visible.map(j=><button key={j.id} className={"wo-job "+(selected===j.id?"selected":"")} aria-pressed={selected===j.id} disabled={busy} onClick={()=>{if(selected!==j.id){setDirect("");setDetail(null);setSelected(j.id)}}}><div><strong>{title(j.tool_name)}</strong><Status value={j.status}/></div><span className="wo-mono">{j.id.slice(0,8)} · {j.attempts} attempts</span><small>{timestamp(j.created_at)}</small></button>)}{!visible.length&&<p className="muted">{jobs.length?"No matching executions on this page.":"No executions on this page."}</p>}</div>}
    <div className="wo-page"><button className="secondary" disabled={!page||busy||loading} onClick={()=>changePage(page-1)}>Previous</button><span>Page {page+1}</span><button className="secondary" disabled={!more||busy||loading} onClick={()=>changePage(page+1)}>Next</button></div>
   </section>
   <section className="panel wo-detail" aria-label="Execution inspection">
    {detailError&&<p role="alert" className="error">{detailError}</p>}
    {loading||inspecting?<p role="status" className="muted">Loading execution snapshot…</p>:!detail&&!detailError?<div className="wo-empty"><h2>Select an execution</h2><p className="muted">Review its checkpoint and recorded node entries. Approval and resume remain in the originating workflow.</p></div>:null}
    {detail&&<><div className="wo-section-head wo-detail-head"><div>{direct===detail.id&&<small className="muted">Exact-ID inspection</small>}<h2>{title(detail.tool_name)}</h2><code>{detail.id}</code></div><Status value={detail.status}/></div>
    <div className="wo-checkpoint"><div><small>Approval state</small><Status value={detail.approval_state}/></div><div><small>Attempts</small><strong>{detail.attempts}</strong></div><div><small>Last update</small><strong>{timestamp(detail.updated_at)}</strong></div></div>
    <details className="wo-metadata"><summary>Checkpoint timestamps and expiry</summary><dl><dt>Created</dt><dd>{timestamp(detail.created_at)}</dd><dt>Approved</dt><dd>{timestamp(detail.approved_at)}</dd><dt>Updated</dt><dd>{timestamp(detail.updated_at)}</dd><dt>Expires</dt><dd>{timestamp(detail.expires_at)}</dd></dl></details>
    {detail.error_code&&<p className="wo-error">Recorded error: <code>{detail.error_code}</code></p>}
    {ACTIVE.includes(detail.status)&&<div className="wo-action">{confirm?<><p>Cancel this execution? A cancelled checkpoint cannot resume.</p><button className="secondary" disabled={busy} onClick={()=>setConfirm(false)}>Keep execution</button><button disabled={busy} onClick={cancel}>{busy?"Cancelling…":"Confirm cancellation"}</button></>:<button className="secondary" disabled={busy} onClick={()=>setConfirm(true)}>Cancel execution</button>}</div>}
    {detail.trace&&recorded(detail.trace)&&detail.status==="completed"?<ExecutionTrace key={detail.id} trace={detail.trace} tool={detail.tool_name}/>:<div className="wo-checkpoint-only"><h2>Checkpoint only</h2><p>{detail.trace?"No valid completed trace to display.":"No completed graph trace recorded."}</p><p className="muted">The current status and error code are recorded, but individual failed or pending nodes, retry history and tool outputs are not retained.</p></div>}
    <p className="wo-note">Approval and resume require the exact original structured action in its source workflow. Refresh to read the latest server snapshot.</p></>}
   </section>
  </div>
 </div>
}
