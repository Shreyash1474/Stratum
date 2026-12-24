"use client";
import {apiFetch} from "./ui/api";
import {useEffect,useState} from "react";
type Job={id:string;tool_name:string;status:string;approval_state:string;attempts:number;created_at:string;updated_at:string;expires_at:string;error_code:string|null};
type Trace={route:string;nodes:{node:string;elapsed_ms:number}[];graph_steps:number;tool_calls:number;budgets:Record<string,number>};
type Details=Job&{trace:Trace|null};
async function request<T>(path:string,method="GET"):Promise<T>{
 const r=await apiFetch("/agent/executions"+path,{method,cache:"no-store"});
 if(!r.ok)throw new Error("Workflow request failed ("+r.status+")");return r.json();
}
export function WorkflowStudio(){
 const [jobs,setJobs]=useState<Job[]>([]),[selected,setSelected]=useState(""),[detail,setDetail]=useState<Details|null>(null),[page,setPage]=useState(0),[more,setMore]=useState(false),[refresh,setRefresh]=useState(0),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 useEffect(()=>{let live=true;setJobs([]);setMore(false);request<{items:Job[];has_more:boolean}>("?limit=20&offset="+page*20).then(r=>{if(live){setJobs(r.items);setMore(r.has_more)}}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[page,refresh]);
 useEffect(()=>{let live=true;setDetail(null);if(selected)request<Details>("/"+selected+"/inspect").then(r=>{if(live)setDetail(r)}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[selected,refresh]);
 async function cancel(){if(!detail)return;setBusy(true);setError("");try{await request("/"+detail.id+"/cancel","POST");setRefresh(x=>x+1)}catch(e){setError(e instanceof Error?e.message:"Cancellation failed")}finally{setBusy(false)}}
 return <section className="panel"><h1>Workflow inspector</h1><p className="muted">Your durable tool executions only. No raw documents, tool arguments or outputs are stored in the trace.</p>
 <button className="secondary" disabled={busy} onClick={()=>{setError("");setRefresh(x=>x+1)}}>Refresh executions</button>{error&&<p role="alert" className="error">{error}</p>}
 <div className="business-table"><table><thead><tr><th>Tool</th><th>Status</th><th>Approval</th><th>Created</th><th/></tr></thead><tbody>{jobs.map(j=><tr key={j.id}><td>{j.tool_name}</td><td>{j.status}</td><td>{j.approval_state}</td><td>{new Date(j.created_at).toLocaleString()}</td><td><button className="secondary" disabled={busy} onClick={()=>setSelected(j.id)}>Inspect</button></td></tr>)}</tbody></table></div>
 {!jobs.length&&<p className="muted">No executions on this page.</p>}<div className="actions"><button disabled={!page||busy} onClick={()=>{setSelected("");setPage(x=>x-1)}}>Previous</button><button disabled={!more||busy} onClick={()=>{setSelected("");setPage(x=>x+1)}}>Next</button></div>
 {detail&&<article><h2>{detail.tool_name}</h2><p style={{overflowWrap:"anywhere"}}>{detail.id}</p><p>{detail.status} · {detail.attempts} attempts · {detail.approval_state}</p><p>Expires {new Date(detail.expires_at).toLocaleString()}</p>{detail.error_code&&<p>Error: {detail.error_code}</p>}
 {["ready","running","awaiting_approval"].includes(detail.status)&&<button disabled={busy} onClick={cancel}>Cancel execution</button>}
 {detail.trace?<><h3>Executed LangGraph path</h3><ol className="workflow-nodes">{detail.trace.nodes.map(n=><li key={n.node}><strong>{n.node.replaceAll("_"," ")}</strong><small>{n.elapsed_ms.toFixed(2)} ms from start</small></li>)}</ol><p>{detail.trace.graph_steps} steps · {detail.trace.tool_calls} tool calls</p><p>Limits: {Object.entries(detail.trace.budgets).map(([k,v])=>k.replaceAll("_"," ")+": "+v).join(" · ")}</p></>:<p className="muted">No completed graph trace recorded. Earlier executions and interrupted work have checkpoint status only.</p>}
 <p className="muted">Resume and approval require the exact original structured action in its source workflow.</p></article>}</section>
}
