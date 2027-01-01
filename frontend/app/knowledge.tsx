"use client";
import {api,apiFetch,ApiError} from "./ui/api";
import {useEffect,useRef,useState,useReducer,type FormEvent} from "react";
import {ReportExports} from "./reports";
import {retrievalLifecycle,initialRetrievalState} from "./ui/retrieval-lifecycle";
import {RetrievalDiagnostics} from "./ui/retrieval-diagnostics";
import {defaultTuning,requestFor,validateRun,type Tuning} from "./ui/retrieval-run-data";
import {RetrievalCanvas,type Trace} from "./ui/retrieval-canvas";
import {RetrievalComparison,sameScope,type RetrievalRun,type RunConfig} from "./ui/retrieval-compare";
import {Icon} from "./ui/icons";
import {AnswerEvidence,type AnswerResponse} from "./ui/answer-evidence";
import {ChatStreamDecoder,answerStatus,chatRequest,type ChatEvent} from "./ui/chat-stream";
import {sameCitation,type Citation} from "./ui/answer-evidence-data";

type Source={locator:string};
type Provenance={sources:Source[]};
type Passage={chunk_id:string;title:string;document_id:string;version:number;format?:string;department?:string;provenance:Provenance;content:string;rank?:number;score?:number;reranking_rank?:number;reranking_score?:number;retrieval_rank?:number;rrf_score?:number;lexical_rank?:number;dense_rank?:number;evidence_id?:string;context_tokens?:number};
type Response=AnswerResponse;
type Turn={id:string;question?:string;response?:Response;redacted?:boolean};
type Conversation={id:string;title:string};
type Settings={provider:string;model:string;external:boolean;external_policy:boolean;configured:boolean};
const modes=[["lexical","BM25"],["dense","Semantic"],["hybrid","Hybrid · RRF"],["hybrid_rerank","Hybrid + reranker"]];
const departments=["General","Finance","HR","Legal","Procurement","Operations","Cybersecurity","Executive"];
const formats=["pdf","docx","xlsx","csv","txt","md","html"];
const fmt=(n?:number)=>n==null?"—":n.toFixed(3);
const loc=(p:Provenance)=>p.sources.map(s=>s.locator).join(" · ");
const req=api;
const json=(body:unknown,method="POST"):RequestInit=>({method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
function Timing({values}:{values:Record<string,number>}){
 return <div className="rag-timings">{Object.entries(values).map(([k,v])=><div key={k}><small>{k}</small><strong>{v.toFixed(1)} <small>ms</small></strong></div>)}</div>;
}
function Inline({text,citations,onCitation}:{text:string;citations:Citation[];onCitation:(c:Citation)=>void}){
 // Render a safe Markdown subset (bold, inline code, paragraph spacing); no HTML or links.
 return <div className="rag-answer">{text.split(/(\[\d+\]|\*\*[^*]+\*\*|`[^`]+`)/g).map((part,i)=>{
 const match=part.match(/^\[(\d+)\]$/);
 const c=match&&citations.find(x=>x.number===Number(match[1]));
 if(c)return <button key={i} className="rag-citation" onClick={()=>onCitation(c)} title={c.document_title}>{part}</button>;
 if(part.startsWith("**")&&part.endsWith("**"))return <strong key={i}>{part.slice(2,-2)}</strong>;
 if(part.startsWith("`")&&part.endsWith("`"))return <code key={i}>{part.slice(1,-1)}</code>;
 return <span key={i}>{part}</span>;
 })}</div>;
}
function PassageCard({p,kind,onOpenSource}:{p:Passage;kind:string;onOpenSource?:(p:Passage)=>void}){
 return <article className="rag-passage"><div className="rag-between"><strong>{p.title}</strong><span className="rag-pill">{kind==="rerank"?"#"+p.reranking_rank:kind==="evidence"?"Selected":"#"+p.rank}</span></div><small>v{p.version} · {loc(p.provenance)}</small>
 <div className="rag-scores">{kind==="rerank"?<>Raw logit {fmt(p.reranking_score)} · RRF rank {p.retrieval_rank}</>:kind==="evidence"?<>{p.context_tokens!=null&&p.context_tokens+" tokens · "}RRF {fmt(p.rrf_score)} · logit {fmt(p.reranking_score)}</>:<>Score {fmt(p.score)} {kind==="fusion"&&<>· BM25 rank {p.lexical_rank??"—"} · dense rank {p.dense_rank??"—"}</>}</>}</div>
 <details><summary>Inspect excerpt</summary><p>{p.content}</p></details>{onOpenSource&&<button type="button" className="secondary" onClick={()=>onOpenSource(p)}>Open source version</button>}</article>;
}
export function SearchStudio({initialQuery="",onOpenSource}:{initialQuery?:string;onOpenSource?:(p:Passage)=>void}){
 const [q,setQ]=useState(initialQuery),[dept,setDept]=useState(""),[format,setFormat]=useState(""),[mode,setMode]=useState("hybrid_rerank"),[k,setK]=useState(5);
 const [tuning,setTuning]=useState<Tuning>(defaultTuning),[includeHistory,setIncludeHistory]=useState(false),[createdAfter,setCreatedAfter]=useState(""),[createdBefore,setCreatedBefore]=useState("");
 const [state,dispatch]=useReducer(retrievalLifecycle,initialRetrievalState);
 const [tab,setTab]=useState("rerank"),[display,setDisplay]=useState<"canvas"|"list"|"compare">("canvas");
 const [baseline,setBaseline]=useState<RetrievalRun|null>(null);
 const currentRun=state.phase==="completed"?state.run:null,trace=currentRun?.trace??null;
 const busy=state.phase==="pending",error=state.phase==="failed"?state.error:"";
 const runQuery=currentRun?.config.query??"",wallMs=currentRun?.wallMs??null,runId=state.id;
 const abort=useRef<AbortController|null>(null),sequence=useRef(0);
 useEffect(()=>()=>abort.current?.abort(),[]);
 const formConfig:RunConfig={query:q.trim(),mode,department:dept,format,topK:k,tuning,includeHistory,createdAfter,createdBefore};
 const validation=validateRun(formConfig);
 const canCompare=!!(baseline&&currentRun&&baseline.id!==currentRun.id&&sameScope(baseline.config,currentRun.config));
 const formScopeMatches=!baseline||sameScope(baseline.config,formConfig);
 function pinBaseline(){if(currentRun){setBaseline(currentRun);setDisplay("canvas")}}
 function clearBaseline(){setBaseline(null);if(display==="compare")setDisplay("canvas")}
 function restoreBaseline(){if(baseline){setQ(baseline.config.query);setDept(baseline.config.department);setFormat(baseline.config.format);setK(baseline.config.topK);setIncludeHistory(baseline.config.includeHistory);setCreatedAfter(baseline.config.createdAfter);setCreatedBefore(baseline.config.createdBefore)}}
 async function run(e:FormEvent){
  e.preventDefault();if(busy||abort.current||!q.trim()||validation)return;
  const ctrl=new AbortController(),id=++sequence.current;abort.current=ctrl;
  const config={...formConfig,tuning:{...formConfig.tuning}};dispatch({type:"start",id,query:config.query});const started=performance.now();
  try{
   const r=await req<Trace>("/search/context",{...json(requestFor(config)),signal:ctrl.signal});
   if(abort.current!==ctrl||ctrl.signal.aborted)return;
   const completed:RetrievalRun={id,config,trace:r,wallMs:performance.now()-started};
   if(baseline&&sameScope(baseline.config,config))setDisplay("compare");else if(display==="compare")setDisplay("canvas");
   setTab(r.effective_mode==="lexical"?"lexical":r.effective_mode==="dense"?"dense":r.effective_mode==="hybrid"?"fusion":"rerank");
   dispatch({type:"success",id,run:completed});
  }catch(e){
   if(abort.current!==ctrl||ctrl.signal.aborted)return;
   if(e instanceof ApiError&&(e.status===401||e.status===403)){setBaseline(null);setDisplay("canvas")}
   dispatch({type:"failure",id,error:e instanceof Error?e.message:"Search failed"});
  }finally{if(abort.current===ctrl)abort.current=null}
 }
 function cancel(){
  const ctrl=abort.current;if(!ctrl)return;
  abort.current=null;ctrl.abort();dispatch({type:"cancel",id:sequence.current});
 }
 const tabs=trace?[
 ["lexical","BM25",trace.lexical_results],["dense","Semantic",trace.dense_results],["fusion",trace.effective_mode.startsWith("hybrid")?"RRF":"Retrieval",trace.results],["rerank","Reranked",trace.effective_mode==="hybrid_rerank"?trace.reranked_results:[]],["evidence","Evidence",trace.evidence]
 ] as const:[];
 return <section className="intelligence-canvas"><header className="canvas-heading"><div><h1>Intelligence canvas</h1><p className="muted">Investigate how your knowledge is retrieved, ranked and selected as evidence.</p></div><span className="canvas-scope"><span className="trace-dot"/> Authorized retrieval · no generation</span></header>
 <form className="canvas-command" onSubmit={run}><label className="canvas-query-label">Investigation query</label><div className="canvas-query-line"><Icon name="search" size={24}/><input aria-label="Business question" required maxLength={1000} value={q} disabled={busy} onChange={e=>setQ(e.target.value)} placeholder="Which supplier contracts require security audits?"/><button disabled={busy||!q.trim()||!!validation}>{busy?"Retrieving…":"Run investigation"} <Icon name="arrow" size={16}/></button>{busy&&<button type="button" className="secondary" onClick={cancel}>Stop waiting</button>}</div>
 <div className="canvas-config"><label>Strategy<select disabled={busy} value={mode} onChange={e=>setMode(e.target.value)}>{modes.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label>Department<select disabled={busy} value={dept} onChange={e=>setDept(e.target.value)}><option value="">All departments</option>{departments.map(d=><option key={d}>{d}</option>)}</select></label><label>Format<select disabled={busy} value={format} onChange={e=>setFormat(e.target.value)}><option value="">All formats</option>{formats.map(f=><option key={f}>{f}</option>)}</select></label><label>Top K<select disabled={busy} value={k} onChange={e=>setK(Number(e.target.value))}>{[1,3,5,10].map(v=><option key={v}>{v}</option>)}</select></label></div>
 <details className="retrieval-tuning"><summary>Retrieval settings &amp; scope</summary><div className="tuning-grid">
 {([["Candidate pool","candidateK",[10,20,30]],["Rerank limit","rerankK",[6,12,16,20,30]],["Token budget","budget",[128,512,1024,2048,4096,8192]],["Per-document cap","maxPerDocument",[1,3,6,12]]] as const).map(([label,key,values])=><label key={key}>{label}<select disabled={busy||(key==="rerankK"&&mode!=="hybrid_rerank")} value={tuning[key]} onChange={e=>setTuning(old=>({...old,[key]:Number(e.target.value)}))}>{values.map(v=><option key={v}>{v}</option>)}</select></label>)}
 <label>Uploaded from<input type="date" disabled={busy} value={createdAfter} onChange={e=>setCreatedAfter(e.target.value)}/></label><label>Uploaded through<input type="date" disabled={busy} value={createdBefore} onChange={e=>setCreatedBefore(e.target.value)}/></label>
 </div><div className="tuning-actions"><label><input type="checkbox" disabled={busy} checked={tuning.expandParents} onChange={e=>setTuning(old=>({...old,expandParents:e.target.checked}))}/> Expand parent context</label><label><input type="checkbox" disabled={busy} checked={includeHistory} onChange={e=>setIncludeHistory(e.target.checked)}/> Include historical versions</label><button type="button" className="secondary" disabled={busy} onClick={()=>{setTuning(defaultTuning);setIncludeHistory(false);setCreatedAfter("");setCreatedBefore("")}}>Reset advanced settings</button></div><small className="muted">Upload dates use UTC. History remains authorization-scoped. Parent expansion and limits affect evidence selection; rerank pool is bounded by candidate pool.</small></details>
 {validation&&<p className="error" role="status">{validation}</p>}</form>
 {(baseline||currentRun)&&<div className="compare-pin" aria-label="Comparison baseline"><div><span className="compare-pin-mark">{baseline?"A":"+"}</span><div><strong>{baseline?"Baseline pinned":"Compare retrieval strategies"}</strong><small>{baseline?baseline.config.query+" · "+(modes.find(m=>m[0]===baseline.config.mode)?.[1]??baseline.config.mode)+" · Top K "+baseline.config.topK:"Pin this run, then change strategy and run the same question again."}</small>{baseline&&!formScopeMatches&&<small className="compare-warning">Question or filters changed. Restore baseline scope to compare.</small>}</div></div><div className="compare-pin-actions">{baseline&&!formScopeMatches&&<button type="button" className="secondary" disabled={busy} onClick={restoreBaseline}>Restore scope</button>}{baseline&&<button type="button" className="secondary" disabled={busy} onClick={clearBaseline}>Clear baseline</button>}{currentRun&&(!baseline||baseline.id!==currentRun.id)&&<button type="button" className="secondary" disabled={busy} onClick={pinBaseline}>{baseline?"Replace baseline":"Pin baseline"}</button>}</div></div>}
 {error&&<p role="alert" className="error">{error}</p>}
 {!trace&&<div className="canvas-idle"><div className="canvas-idle-inner"><div className="idle-orbit"><div className="idle-ring outer"/><div className="idle-ring inner"/><div className="idle-core"><Icon name="models" size={35}/></div><div className="idle-label north"><Icon name="documents"/> Lexical</div><div className="idle-label west"><Icon name="search"/> Semantic</div><div className="idle-label east"><Icon name="workflows"/> Rank fusion</div><div className="idle-label south"><Icon name="contracts"/> Evidence</div></div>
 <h2>{busy?"Retrieval request in progress":"Begin an investigation"}</h2><p>{busy?"Waiting for the authenticated retrieval endpoint. Stages and scores appear only when results arrive.":"Enter a question to map its candidate flow and inspect source passages."}</p>{busy&&<div role="status" className="canvas-wait"><span className="indeterminate"/> Awaiting retrieval trace</div>}<small>Architecture illustration · not live execution data</small></div></div>}
 {/* Stable, distinct sibling keys prevent orphaned result nodes during view switches. */}
 {trace&&<><div className="canvas-viewbar"><span>Execution result</span><div className="view-switch" aria-label="Retrieval result view"><button type="button" aria-pressed={display==="canvas"} className={display==="canvas"?"active":"secondary"} onClick={()=>setDisplay("canvas")}><Icon name="workflows" size={16}/> Canvas</button><button type="button" aria-pressed={display==="list"} className={display==="list"?"active":"secondary"} onClick={()=>setDisplay("list")}><Icon name="documents" size={16}/> Ranking list</button>{canCompare&&<button type="button" aria-pressed={display==="compare"} className={display==="compare"?"active":"secondary"} onClick={()=>setDisplay("compare")}>Compare</button>}</div></div>
 {display==="compare"&&canCompare&&baseline&&currentRun?<RetrievalComparison key={"comparison:"+currentRun.id} baseline={baseline} current={currentRun} onOpenSource={onOpenSource}/>:display!=="list"?<RetrievalCanvas key={"canvas:"+runId} trace={trace} question={runQuery} wallMs={wallMs} onOpenSource={onOpenSource}/>:<><div className="panel rag-metrics"><h2>Execution trace</h2><Timing values={trace.timings_ms}/><p className="muted">Embedding: {trace.model?.model??"Not used"} {trace.model?.revision&&" · "+trace.model.revision.slice(0,12)} · Reranker: {trace.reranker?.model??"Not used"}</p><small>Evidence budget: {trace.context_tokens} / {trace.context_budget} tokens · {trace.context_omissions.length} omissions</small></div>
 <div className="panel"><nav className="rag-tabs" aria-label="Ranking stages">{tabs.map(([v,l,items])=><button type="button" key={v} className={tab===v?"rag-tab active":"rag-tab"} onClick={()=>setTab(v)}>{l} <small>{items.length}</small></button>)}</nav><p className="muted">Scores belong to their respective ranking methods, not answer confidence. Candidate lists can exceed top K before context selection.</p>
 {tabs.find(x=>x[0]===tab)?.[2].length===0&&<p className="muted">No results for this stage. Select a compatible strategy or broaden filters.</p>}{tabs.find(x=>x[0]===tab)?.[2].map(p=><PassageCard key={p.chunk_id} p={p} kind={tab} onOpenSource={onOpenSource}/>)}</div></>}{display!=="compare"&&currentRun&&<RetrievalDiagnostics key={"diagnostics:"+currentRun.id} trace={trace} config={currentRun.config} onOpenSource={onOpenSource}/>}</>}
 </section>;
}

export function Assistant({role,initialConversation=null,onInvestigate,onOpenSource}:{role:string;initialConversation?:string|null;onInvestigate?:(q:string)=>void;onOpenSource?:(c:Citation,conversationId:string|null)=>void}){
 const [convs,setConvs]=useState<Conversation[]>([]),[current,setCurrent]=useState<string|null>(null),[turns,setTurns]=useState<Turn[]>([]),[q,setQ]=useState("");
 const [settings,setSettings]=useState<Settings|null>(null),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[stage,setStage]=useState(""),[live,setLive]=useState(""),[error,setError]=useState(""),[preview,setPreview]=useState<Citation|null>(null),[selected,setSelected]=useState<Turn|null>(null),[previewBusy,setPreviewBusy]=useState(false),[copiedTurn,setCopiedTurn]=useState<string|null>(null);
 const [advanced,setAdvanced]=useState(true);
 const [historyEnabled,setHistoryEnabled]=useState(true),[department,setDepartment]=useState(""),[format,setFormat]=useState(""),[topK,setTopK]=useState(6),[conversationSearch,setConversationSearch]=useState(""),[historyLoading,setHistoryLoading]=useState(false),[historyError,setHistoryError]=useState(false);
 const thread=useRef<HTMLDivElement>(null),scrollAfterAnswer=useRef(false);
 const visibleConvs=convs.filter(c=>c.title.toLowerCase().includes(conversationSearch.trim().toLowerCase()));
 useEffect(()=>{if(busy)scrollAfterAnswer.current=true;if((busy||scrollAfterAnswer.current)&&thread.current)thread.current.scrollTop=thread.current.scrollHeight;if(!busy)scrollAfterAnswer.current=false;},[busy,live,stage,turns]);

 const [reportIds,setReportIds]=useState<Record<string,string>>({}),[reportBusy,setReportBusy]=useState(false);
 const abort=useRef<AbortController|null>(null),citationAbort=useRef<AbortController|null>(null),version=useRef(0);
 function clearPreview(){citationAbort.current?.abort();setPreview(null);setPreviewBusy(false)}
 function selectTurn(t:Turn){if(busy)return;clearPreview();setSelected(t)}
 const refresh=()=>req<Conversation[]>("/conversations").then(setConvs);
 useEffect(()=>{let active=true;Promise.all([req<Conversation[]>("/conversations"),req<Settings>("/models/status")]).then(([c,s])=>{if(active){setConvs(c);setSettings(s);}}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;version.current++;abort.current?.abort();citationAbort.current?.abort();};},[]);
 useEffect(()=>{if(initialConversation)void open(initialConversation)},[initialConversation]);
 async function open(id:string,keepDraft=false){const n=++version.current;setHistoryLoading(true);setHistoryError(false);setConsent(false);setCopiedTurn(null);if(!keepDraft)setQ("");setError("");setCurrent(id);setTurns([]);setSelected(null);clearPreview();
 try{const h=await req<{turns:Turn[]}>("/conversations/"+id);if(n===version.current){setTurns(h.turns);setSelected([...h.turns].reverse().find(t=>t.response&&!t.redacted)??null);}}
 catch(e){if(n===version.current){setHistoryError(true);setError(e instanceof Error?e.message:"Conversation unavailable");}}finally{if(n===version.current)setHistoryLoading(false);}}
 function fresh(){version.current++;setHistoryLoading(false);setHistoryError(false);setConsent(false);setCopiedTurn(null);setCurrent(null);setTurns([]);setSelected(null);clearPreview();setQ("");setError("");}
 async function edit(remove=false){if(!current)return;const id=current;
 try{if(remove){if(!window.confirm("Delete this conversation?"))return;await req("/conversations/"+id,{method:"DELETE"});fresh();}
 else{const title=window.prompt("Conversation title",convs.find(c=>c.id===id)?.title??"");if(!title?.trim())return;await req("/conversations/"+id,json({title:title.trim().slice(0,120)},"PATCH"));}await refresh();}
 catch(e){setError(e instanceof Error?e.message:"Conversation update failed");}}
 async function policy(){if(!settings)return;const allowed=!settings.external_policy;
 if(allowed&&!window.confirm("Enable hosted generation for fictional demonstration documents only? The provider may use free-tier inputs to improve its services."))return;
 try{const r=await req<{allowed:boolean}>("/organizations/generation-policy",json({allowed},"PUT"));setSettings({...settings,external_policy:r.allowed});setConsent(false);}
 catch(e){setError(e instanceof Error?e.message:"Policy update failed");}}
 async function saveTurn(t:Turn){
  if(!current||reportBusy||!t.response||reportIds[t.id])return;const n=version.current;setReportBusy(true);setError("");
  try{const count=new Set(t.response.citations.map(e=>e.document_id)).size;
   const r=await req<{report_id:string}>("/reports/from-turn",json({conversation_id:current,turn_id:t.id,report_type:count>1?"cross_document_research":"document_intelligence"}));
   if(n===version.current)setReportIds(old=>({...old,[t.id]:r.report_id}));
  }catch(e){if(n===version.current)setError(e instanceof Error?e.message:"Report failed")}finally{setReportBusy(false)}
 }
 async function cite(c:Citation){
  if(busy||historyLoading||historyError)return;clearPreview();const n=version.current,ctrl=new AbortController();citationAbort.current=ctrl;setPreviewBusy(true);setError("");
  try{const r=await req<Citation>("/citations/"+encodeURIComponent(c.citation_id),{signal:ctrl.signal});if(!ctrl.signal.aborted&&n===version.current){if(!sameCitation(c,r))throw new Error("Citation identity mismatch");setPreview(r);}}
  catch(e){if(!ctrl.signal.aborted&&n===version.current){
   if(e instanceof ApiError&&[403,404,409].includes(e.status)){setTurns([]);setSelected(null);setPreview(null);setHistoryError(true);setError("Citation access changed. Reopen the conversation to revalidate its evidence.");}
   else setError(e instanceof Error?e.message:"Citation unavailable");
  }}finally{if(!ctrl.signal.aborted&&n===version.current)setPreviewBusy(false);}
 }
 async function send(e:FormEvent){e.preventDefault();if(!q.trim()||busy||historyLoading||historyError)return;const question=q.trim(),id=current;const ctrl=new AbortController();abort.current=ctrl;const n=++version.current;setBusy(true);setStage("Starting retrieval");setLive("");setError("");clearPreview();setSelected(null);let completed:Response|null=null;const started=performance.now();let firstDelta:number|null=null;
 try{const r=await apiFetch("/chat/stream",{...json(chatRequest(question,id,consent,advanced,historyEnabled,department,format,topK)),signal:ctrl.signal});
 if(!r.ok||!r.body){const problem=await r.json().catch(()=>null);throw new Error(typeof problem?.detail==="string"?problem.detail:"Chat request failed ("+r.status+")");}
 const reader=r.body.getReader(),decoder=new ChatStreamDecoder();
 const handle=({event,data}:ChatEvent)=>{if(n!==version.current||ctrl.signal.aborted)return;
 if(!data||typeof data!=="object")throw new Error("Invalid chat event");
 const v=data as Record<string,unknown>;
 if(event==="error")throw new Error(typeof v.message==="string"?v.message:"Chat failed");
 if(event==="response_delta"){if(v.validated===true&&typeof v.text==="string"){if(firstDelta===null)firstDelta=performance.now()-started;setLive(s=>s+v.text);}}
 else if(event==="response_completed"){if(completed)throw new Error("Duplicate completion event");completed=v as Response;}
 else if(event!=="citations")setStage(event.replaceAll("_"," "));};
 try{while(true){const {done,value}=await reader.read();if(done){decoder.finish().forEach(handle);break;}decoder.push(value).forEach(handle);}}finally{await reader.cancel().catch(()=>{});}
 if(ctrl.signal.aborted)throw new Error("Request cancelled");const result=completed as Response|null;if(result&&firstDelta!==null)result.timings_ms={...result.timings_ms,first_validated_delta_ui:firstDelta};if(!result||!result.conversation_id||typeof result.answer!=="string"||!Array.isArray(result.citations)||!Array.isArray(result.evidence_supplied)||!Array.isArray(result.limitations)||!Array.isArray(result.follow_up_questions))throw new Error("Response ended before completion. Reopen conversation history before retrying.");
 if(n===version.current){clearPreview();setCurrent(result.conversation_id);const turn={id:result.turn_id??String(n),question,response:result};setTurns(t=>[...t,turn]);setSelected(turn);setQ("");await refresh();}
 }catch(e){if(n===version.current){if(id)setHistoryError(true);setError(ctrl.signal.aborted?"Request cancelled. Reopen history to check for a completed response.":e instanceof Error?e.message:"Chat failed");}}
 finally{if(n===version.current){setBusy(false);setLive("");setStage("");setConsent(false);}}}
 return <section className="rag-view"><div className="intro"><div><h1>Knowledge assistant</h1><p className="muted">Ask questions grounded in your organization’s documents.</p></div>{settings&&<span className="rag-pill" title={settings.model}>Generation: {settings.model==="openai/gpt-oss-120b"?"GPT-OSS 120B":settings.model} · {settings.provider==="groq"?"Groq":settings.provider} · {settings.configured?"Configured":"Disabled"}</span>}</div>
 {error&&<p className="error" role="alert">{error}</p>}
 <div className="rag-layout"><aside className="panel rag-sidebar"><button disabled={busy} onClick={fresh}>+ New conversation</button><h2>Conversations</h2><label className="chat-history-search">Find a conversation<input value={conversationSearch} onChange={e=>setConversationSearch(e.target.value)} placeholder="Search conversation titles"/></label>{convs.length===0?<small>No conversations yet</small>:visibleConvs.length===0?<small>No matching titles</small>:null}<small>Latest {convs.length} listed conversations</small>{visibleConvs.map(c=><button key={c.id} disabled={busy} className={"document "+(c.id===current?"active":"")} onClick={()=>open(c.id)}>{c.title}</button>)}{current&&<div className="rag-controls"><button disabled={busy} className="secondary" onClick={()=>edit()}>Rename</button><button disabled={busy} className="secondary" onClick={()=>edit(true)}>Delete</button></div>}</aside>
 <div className="panel rag-chat"><div className="rag-thread" ref={thread}>{historyLoading?<p role="status">Loading authorized conversation…</p>:null}{turns.length===0&&!busy&&!historyLoading&&!historyError&&<div className="rag-empty"><h2>What would you like to know?</h2><p className="muted">Upload indexed business documents, then ask a question.</p></div>}{turns.map(t=>t.redacted?<article key={t.id} className="muted">This turn is no longer available because its evidence access changed.</article>:<div key={t.id} className="rag-turn"><div className="rag-question">{t.question}</div>{t.response&&<><div className="rag-between"><small>Stratum · {answerStatus(t.response)}</small><button className="secondary rag-small" disabled={busy} aria-pressed={selected?.id===t.id} onClick={()=>selectTurn(t)}>Evidence</button></div><Inline text={t.response.answer} citations={t.response.citations} onCitation={c=>{selectTurn(t);void cite(c);}}/><div className="rag-controls"><button className="secondary rag-small" onClick={()=>navigator.clipboard.writeText(t.response!.answer).then(()=>{setCopiedTurn(t.id);}).catch(()=>setError("Clipboard unavailable"))}>{copiedTurn===t.id?"Copied":"Copy"}</button>{["answered","partially_answered"].includes(t.response.status)&&t.response.citations.length>0&&<button disabled={busy||reportBusy||!!reportIds[t.id]} className="secondary rag-small" onClick={()=>saveTurn(t)}>{reportIds[t.id]?"Report saved":"Save report"}</button>}{t.response.follow_up_questions.map(f=><button disabled={busy} key={f} className="secondary rag-small" onClick={()=>setQ(f)}>{f}</button>)}</div>{reportIds[t.id]&&<ReportExports id={reportIds[t.id]}/>} {t.response.limitations.map(l=><small key={l}>{l}</small>)}</>}</div>)}
 {busy&&<div role="status" className="rag-turn"><small>{stage}…</small>{live&&<p className="rag-answer">{live}</p>}</div>}</div>
 <form onSubmit={send} className="rag-composer">{settings?.external&&<div className="rag-policy"><small>Hosted generation: use fictional, non-confidential data only. Private documents are excluded.</small>{role==="owner"&&<button type="button" className="secondary rag-small" disabled={busy} onClick={policy}>{settings.external_policy?"Disable hosted generation":"Enable hosted generation"}</button>}<label className="rag-check"><input type="checkbox" checked={consent} disabled={busy||!settings.external_policy} onChange={e=>setConsent(e.target.checked)}/>Consent to external generation for this request</label></div>}
 <label>Analysis mode<select value={advanced?"advanced":"baseline"} disabled={busy} onChange={e=>setAdvanced(e.target.value==="advanced")}><option value="advanced">Automatic advanced retrieval</option><option value="baseline">Baseline hybrid retrieval</option></select></label><details className="chat-scope"><summary>Retrieval scope · {department||"All departments"} · {format||"All formats"} · Top {topK}</summary><div className="chat-scope-fields"><label>Department<select value={department} disabled={busy} onChange={e=>setDepartment(e.target.value)}><option value="">All departments</option>{departments.map(d=><option key={d}>{d}</option>)}</select></label><label>Document format<select value={format} disabled={busy} onChange={e=>setFormat(e.target.value)}><option value="">All formats</option>{formats.map(f=><option key={f}>{f}</option>)}</select></label><label>Top K<select value={topK} disabled={busy} onChange={e=>setTopK(Number(e.target.value))}>{[3,5,6,10,12].map(k=><option key={k}>{k}</option>)}</select></label></div><small>Filters constrain current retrieval, not previously recorded conversation evidence.</small></details><label className="rag-check"><input type="checkbox" checked={historyEnabled} disabled={busy||!current} onChange={e=>setHistoryEnabled(e.target.checked)}/>Use previous turns when interpreting this question</label>{historyError&&current&&<button type="button" className="secondary" disabled={historyLoading||busy} onClick={()=>void open(current,true)}>Reload authorized history before retry</button>}<label>Question<textarea required maxLength={1000} value={q} onChange={e=>{setQ(e.target.value);setCopiedTurn(null);}} placeholder="Ask about the Q3 business report" disabled={busy}/></label><div className="rag-between"><small>{q.length}/1000</small>{busy?<button type="button" className="secondary" onClick={()=>abort.current?.abort()}>Cancel request</button>:<button disabled={historyLoading||historyError||!q.trim()||!settings?.configured||!!settings?.external&&(!settings.external_policy||!consent)}>Ask Stratum</button>}</div></form></div>
 <aside className="panel rag-evidence"><h2>Evidence investigation</h2>{selected?.response?<AnswerEvidence key={selected.id} response={selected.response} question={selected.question??""} preview={preview} previewBusy={previewBusy} onCitation={c=>void cite(c)} onClose={clearPreview} onInvestigate={onInvestigate} onOpenSource={onOpenSource?c=>onOpenSource(c,current):undefined}/>:<p className="muted">Select a response to inspect its recorded claims, supplied passages and execution.</p>}</aside></div></section>;
}
