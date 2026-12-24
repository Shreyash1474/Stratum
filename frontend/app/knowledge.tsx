"use client";
import {api,apiFetch,ApiError} from "./ui/api";
import {useEffect,useRef,useState,type FormEvent} from "react";
import {ReportExports} from "./reports";
import {RetrievalCanvas,type Trace} from "./ui/retrieval-canvas";
import {RetrievalComparison,sameScope,type RetrievalRun,type RunConfig} from "./ui/retrieval-compare";
import {Icon} from "./ui/icons";

type Source={locator:string};
type Provenance={sources:Source[]};
type Passage={chunk_id:string;title:string;document_id:string;version:number;format?:string;department?:string;provenance:Provenance;content:string;rank?:number;score?:number;reranking_rank?:number;reranking_score?:number;retrieval_rank?:number;rrf_score?:number;lexical_rank?:number;dense_rank?:number;evidence_id?:string;context_tokens?:number};
type Citation={citation_id:string;document_id:string;number:number;document_title:string;version:number;provenance:Provenance;source_excerpt:string;content?:string};
type Response={query_analysis?:{intent:string;strategy:string;standalone_query:string;clarification_required:boolean};advanced_retrieval?:{workflow:string;branch_count:number;correction_count:number;coverage_status:string;covered_groups:number;total_groups:number;linked_hops:number};status:string;answer:string;citations:Citation[];evidence_supplied:Passage[];provider:string;model:string;usage:{input_tokens?:number;output_tokens?:number;total_tokens?:number};timings_ms:Record<string,number>;limitations:string[];follow_up_questions:string[];conversation_id?:string;turn_id?:string};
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
function PassageCard({p,kind}:{p:Passage;kind:string}){
 return <article className="rag-passage"><div className="rag-between"><strong>{p.title}</strong><span className="rag-pill">{kind==="rerank"?"#"+p.reranking_rank:kind==="evidence"?"Selected":"#"+p.rank}</span></div><small>v{p.version} · {loc(p.provenance)}</small>
 <div className="rag-scores">{kind==="rerank"?<>Raw logit {fmt(p.reranking_score)} · RRF rank {p.retrieval_rank}</>:kind==="evidence"?<>{p.context_tokens!=null&&p.context_tokens+" tokens · "}RRF {fmt(p.rrf_score)} · logit {fmt(p.reranking_score)}</>:<>Score {fmt(p.score)} {kind==="fusion"&&<>· BM25 rank {p.lexical_rank??"—"} · dense rank {p.dense_rank??"—"}</>}</>}</div>
 <details><summary>Inspect excerpt</summary><p>{p.content}</p></details></article>;
}
export function SearchStudio(){
 const [q,setQ]=useState(""),[dept,setDept]=useState(""),[format,setFormat]=useState(""),[mode,setMode]=useState("hybrid_rerank"),[k,setK]=useState(5);
 const [trace,setTrace]=useState<Trace|null>(null),[tab,setTab]=useState("rerank"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[display,setDisplay]=useState<"canvas"|"list"|"compare">("canvas");
 const [runQuery,setRunQuery]=useState(""),[wallMs,setWallMs]=useState<number|null>(null),[runId,setRunId]=useState(0);
 const [currentRun,setCurrentRun]=useState<RetrievalRun|null>(null),[baseline,setBaseline]=useState<RetrievalRun|null>(null);
 const abort=useRef<AbortController|null>(null);
 useEffect(()=>()=>abort.current?.abort(),[]);
 const formConfig:RunConfig={query:q.trim(),mode,department:dept,format,topK:k};
 const canCompare=!!(baseline&&currentRun&&baseline.id!==currentRun.id&&sameScope(baseline.config,currentRun.config));
 const formScopeMatches=!baseline||sameScope(baseline.config,formConfig);
 function pinBaseline(){if(currentRun){setBaseline(currentRun);setDisplay("canvas")}}
 function clearBaseline(){setBaseline(null);if(display==="compare")setDisplay("canvas")}
 function restoreBaseline(){if(baseline){setQ(baseline.config.query);setDept(baseline.config.department);setFormat(baseline.config.format);setK(baseline.config.topK)}}
 async function run(e:FormEvent){
  e.preventDefault();if(busy||!q.trim())return;const ctrl=new AbortController();abort.current?.abort();abort.current=ctrl;const config={...formConfig};setTrace(null);setCurrentRun(null);setBusy(true);setError("");setRunQuery(q.trim());setWallMs(null);const started=performance.now();
  try{const r=await req<Trace>("/search/context",{...json({query:q.trim(),mode,top_k:k,candidate_k:20,rerank_k:16,...(dept?{department:dept}:{}),...(format?{document_type:format}:{})}),signal:ctrl.signal});
   if(!ctrl.signal.aborted){const elapsed=performance.now()-started;setTrace(r);setWallMs(elapsed);setCurrentRun({id:runId+1,config,trace:r,wallMs:elapsed});if(baseline&&sameScope(baseline.config,config))setDisplay("compare");else if(display==="compare")setDisplay("canvas");setTab(r.effective_mode==="lexical"?"lexical":r.effective_mode==="dense"?"dense":r.effective_mode==="hybrid"?"fusion":"rerank");setRunId(v=>v+1);}
  }catch(e){if(!ctrl.signal.aborted){if(e instanceof ApiError&&(e.status===401||e.status===403)){setBaseline(null);setDisplay("canvas")}setError(e instanceof Error?e.message:"Search failed")}}finally{if(!ctrl.signal.aborted)setBusy(false);}
 }
 function cancel(){abort.current?.abort();setBusy(false);setTrace(null);setCurrentRun(null);setError("Stopped waiting for retrieval. The server may still finish the request.");}
 const tabs=trace?[
 ["lexical","BM25",trace.lexical_results],["dense","Semantic",trace.dense_results],["fusion",trace.effective_mode.startsWith("hybrid")?"RRF":"Retrieval",trace.results],["rerank","Reranked",trace.effective_mode==="hybrid_rerank"?trace.reranked_results:[]],["evidence","Evidence",trace.evidence]
 ] as const:[];
 return <section className="intelligence-canvas"><header className="canvas-heading"><div><h1>Intelligence canvas</h1><p className="muted">Investigate how your knowledge is retrieved, ranked and selected as evidence.</p></div><span className="canvas-scope"><span className="trace-dot"/> Authorized retrieval · no generation</span></header>
 <form className="canvas-command" onSubmit={run}><label className="canvas-query-label">Investigation query</label><div className="canvas-query-line"><Icon name="search" size={24}/><input aria-label="Business question" required maxLength={1000} value={q} disabled={busy} onChange={e=>setQ(e.target.value)} placeholder="Which supplier contracts require security audits?"/><button disabled={busy||!q.trim()}>{busy?"Retrieving…":"Run investigation"} <Icon name="arrow" size={16}/></button>{busy&&<button type="button" className="secondary" onClick={cancel}>Stop waiting</button>}</div>
 <div className="canvas-config"><label>Strategy<select disabled={busy} value={mode} onChange={e=>setMode(e.target.value)}>{modes.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label>Department<select disabled={busy} value={dept} onChange={e=>setDept(e.target.value)}><option value="">All departments</option>{departments.map(d=><option key={d}>{d}</option>)}</select></label><label>Format<select disabled={busy} value={format} onChange={e=>setFormat(e.target.value)}><option value="">All formats</option>{formats.map(f=><option key={f}>{f}</option>)}</select></label><label>Top K<select disabled={busy} value={k} onChange={e=>setK(Number(e.target.value))}>{[1,3,5,10].map(v=><option key={v}>{v}</option>)}</select></label></div></form>
 {(baseline||currentRun)&&<div className="compare-pin" aria-label="Comparison baseline"><div><span className="compare-pin-mark">{baseline?"A":"+"}</span><div><strong>{baseline?"Baseline pinned":"Compare retrieval strategies"}</strong><small>{baseline?baseline.config.query+" · "+(modes.find(m=>m[0]===baseline.config.mode)?.[1]??baseline.config.mode)+" · Top K "+baseline.config.topK:"Pin this run, then change strategy and run the same question again."}</small>{baseline&&!formScopeMatches&&<small className="compare-warning">Question or filters changed. Restore baseline scope to compare.</small>}</div></div><div className="compare-pin-actions">{baseline&&!formScopeMatches&&<button type="button" className="secondary" disabled={busy} onClick={restoreBaseline}>Restore scope</button>}{baseline&&<button type="button" className="secondary" disabled={busy} onClick={clearBaseline}>Clear baseline</button>}{currentRun&&(!baseline||baseline.id!==currentRun.id)&&<button type="button" className="secondary" disabled={busy} onClick={pinBaseline}>{baseline?"Replace baseline":"Pin baseline"}</button>}</div></div>}
 {error&&<p role="alert" className="error">{error}</p>}
 {!trace&&<div className="canvas-idle"><div className="canvas-idle-inner"><div className="idle-orbit"><div className="idle-ring outer"/><div className="idle-ring inner"/><div className="idle-core"><Icon name="models" size={35}/></div><div className="idle-label north"><Icon name="documents"/> Lexical</div><div className="idle-label west"><Icon name="search"/> Semantic</div><div className="idle-label east"><Icon name="workflows"/> Rank fusion</div><div className="idle-label south"><Icon name="contracts"/> Evidence</div></div>
 <h2>{busy?"Retrieval request in progress":"Begin an investigation"}</h2><p>{busy?"Waiting for the authenticated retrieval endpoint. Stages and scores appear only when results arrive.":"Enter a question to map its candidate flow and inspect source passages."}</p>{busy&&<div role="status" className="canvas-wait"><span className="indeterminate"/> Awaiting retrieval trace</div>}<small>Architecture illustration · not live execution data</small></div></div>}
 {trace&&<><div className="canvas-viewbar"><span>Execution result</span><div className="view-switch" aria-label="Retrieval result view"><button type="button" aria-pressed={display==="canvas"} className={display==="canvas"?"active":"secondary"} onClick={()=>setDisplay("canvas")}><Icon name="workflows" size={16}/> Canvas</button><button type="button" aria-pressed={display==="list"} className={display==="list"?"active":"secondary"} onClick={()=>setDisplay("list")}><Icon name="documents" size={16}/> Ranking list</button>{canCompare&&<button type="button" aria-pressed={display==="compare"} className={display==="compare"?"active":"secondary"} onClick={()=>setDisplay("compare")}>Compare</button>}</div></div>
 {display==="compare"&&canCompare&&baseline&&currentRun?<RetrievalComparison key={currentRun.id} baseline={baseline} current={currentRun}/>:display!=="list"?<RetrievalCanvas key={runId} trace={trace} question={runQuery} wallMs={wallMs}/>:<><div className="panel rag-metrics"><h2>Execution trace</h2><Timing values={trace.timings_ms}/><p className="muted">Embedding: {trace.model?.model??"Not used"} {trace.model?.revision&&" · "+trace.model.revision.slice(0,12)} · Reranker: {trace.reranker?.model??"Not used"}</p><small>Evidence budget: {trace.context_tokens} / {trace.context_budget} tokens · {trace.context_omissions.length} omissions</small></div>
 <div className="panel"><nav className="rag-tabs" aria-label="Ranking stages">{tabs.map(([v,l,items])=><button type="button" key={v} className={tab===v?"rag-tab active":"rag-tab"} onClick={()=>setTab(v)}>{l} <small>{items.length}</small></button>)}</nav><p className="muted">Scores belong to their respective ranking methods, not answer confidence. Candidate lists can exceed top K before context selection.</p>
 {tabs.find(x=>x[0]===tab)?.[2].length===0&&<p className="muted">No results for this stage. Select a compatible strategy or broaden filters.</p>}{tabs.find(x=>x[0]===tab)?.[2].map(p=><PassageCard key={p.chunk_id} p={p} kind={tab}/>)}</div></>}</>}
 </section>;
}

export function Assistant({role,initialConversation=null}:{role:string;initialConversation?:string|null}){
 const [convs,setConvs]=useState<Conversation[]>([]),[current,setCurrent]=useState<string|null>(null),[turns,setTurns]=useState<Turn[]>([]),[q,setQ]=useState("");
 const [settings,setSettings]=useState<Settings|null>(null),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[stage,setStage]=useState(""),[live,setLive]=useState(""),[error,setError]=useState(""),[preview,setPreview]=useState<Citation|null>(null),[selected,setSelected]=useState<Response|null>(null),[copy,setCopy]=useState(false);
 const [advanced,setAdvanced]=useState(true);
 const [reportIds,setReportIds]=useState<Record<string,string>>({}),[reportBusy,setReportBusy]=useState(false);
 const abort=useRef<AbortController|null>(null),version=useRef(0);
 const refresh=()=>req<Conversation[]>("/conversations").then(setConvs);
 useEffect(()=>{let active=true;Promise.all([req<Conversation[]>("/conversations"),req<Settings>("/models/status")]).then(([c,s])=>{if(active){setConvs(c);setSettings(s);}}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;version.current++;abort.current?.abort();};},[]);
 useEffect(()=>{if(initialConversation)void open(initialConversation)},[initialConversation]);
 async function open(id:string){const n=++version.current;setError("");setCurrent(id);setTurns([]);setSelected(null);setPreview(null);
 try{const h=await req<{turns:Turn[]}>("/conversations/"+id);if(n===version.current){setTurns(h.turns);setSelected([...h.turns].reverse().find(t=>t.response)?.response??null);}}
 catch(e){if(n===version.current)setError(e instanceof Error?e.message:"Conversation unavailable");}}
 function fresh(){version.current++;setCurrent(null);setTurns([]);setSelected(null);setPreview(null);setQ("");setError("");}
 async function edit(remove=false){if(!current)return;const id=current;
 try{if(remove){if(!window.confirm("Delete this conversation?"))return;await req("/conversations/"+id,{method:"DELETE"});fresh();}
 else{const title=window.prompt("Conversation title",convs.find(c=>c.id===id)?.title??"");if(!title?.trim())return;await req("/conversations/"+id,json({title:title.trim().slice(0,120)},"PATCH"));}await refresh();}
 catch(e){setError(e instanceof Error?e.message:"Conversation update failed");}}
 async function policy(){if(!settings)return;const allowed=!settings.external_policy;
 if(allowed&&!window.confirm("Enable hosted generation for fictional demonstration documents only? The provider may use free-tier inputs to improve its services."))return;
 try{const r=await req<{allowed:boolean}>("/organizations/generation-policy",json({allowed},"PUT"));setSettings({...settings,external_policy:r.allowed});setConsent(false);}
 catch(e){setError(e instanceof Error?e.message:"Policy update failed");}}
 async function saveTurn(t:Turn){
  if(!current||reportBusy||!t.response)return;setReportBusy(true);setError("");
  try{const count=new Set(t.response.citations.map(e=>e.document_id)).size;
   const r=await req<{report_id:string}>("/reports/from-turn",json({conversation_id:current,turn_id:t.id,report_type:count>1?"cross_document_research":"document_intelligence"}));
   setReportIds(old=>({...old,[t.id]:r.report_id}));
  }catch(e){setError(e instanceof Error?e.message:"Report failed")}finally{setReportBusy(false)}
 }
 async function cite(c:Citation){const n=version.current;setPreview(null);try{const r=await req<Citation>("/citations/"+encodeURIComponent(c.citation_id));if(n===version.current)setPreview(r);}catch(e){if(n===version.current)setError(e instanceof Error?e.message:"Citation unavailable");}}
 async function send(e:FormEvent){e.preventDefault();if(!q.trim()||busy)return;const question=q.trim(),id=current;const ctrl=new AbortController();abort.current=ctrl;const n=++version.current;setBusy(true);setStage("Starting retrieval");setLive("");setError("");setPreview(null);setSelected(null);let completed:Response|null=null;const started=performance.now();let firstDelta:number|null=null;
 try{const r=await apiFetch("/chat/stream",{...json({query:question,conversation_id:id,allow_external:consent,use_history:!!id,advanced_query:advanced}),signal:ctrl.signal});
 if(!r.ok||!r.body)throw new Error("Chat request failed ("+r.status+")");
 const reader=r.body.getReader(),dec=new TextDecoder();let buffer="";
 const handle=(block:string)=>{const event=block.split("\n").find(l=>l.startsWith("event: "))?.slice(7);const data=block.split("\n").find(l=>l.startsWith("data: "))?.slice(6);if(!event||!data)return;const v=JSON.parse(data);
 if(event==="error")throw new Error(v.message||"Chat failed");
 if(event==="response_delta"){if(v.validated){if(firstDelta===null)firstDelta=performance.now()-started;setLive(s=>s+v.text);}}
 else if(event==="response_completed")completed=v as Response;
 else if(event!=="citations")setStage(event.replaceAll("_"," "));};
 try{while(true){const {done,value}=await reader.read();if(done)break;buffer+=dec.decode(value,{stream:true});let at:number;while((at=buffer.indexOf("\n\n"))>=0){handle(buffer.slice(0,at));buffer=buffer.slice(at+2);}}}finally{await reader.cancel().catch(()=>{});}
 const result=completed as Response|null;if(result&&firstDelta!==null)result.timings_ms={...result.timings_ms,first_validated_delta_ui:firstDelta};if(!result||!result.conversation_id)throw new Error("Response ended before completion. Reopen conversation history before retrying.");
 if(n===version.current){setCurrent(result.conversation_id);setTurns(t=>[...t,{id:result.turn_id??String(n),question,response:result}]);setSelected(result);setQ("");await refresh();}
 }catch(e){if(n===version.current)setError(ctrl.signal.aborted?"Request cancelled. Reopen history to check for a completed response.":e instanceof Error?e.message:"Chat failed");}
 finally{if(n===version.current){setBusy(false);setLive("");setStage("");setConsent(false);}}}
 return <section className="rag-view"><div className="intro"><div><h1>Knowledge assistant</h1><p className="muted">Ask questions grounded in your organization’s documents.</p></div>{settings&&<span className="rag-pill" title={settings.model}>Generation: {settings.model==="openai/gpt-oss-120b"?"GPT-OSS 120B":settings.model} · {settings.provider==="groq"?"Groq":settings.provider} · {settings.configured?"Configured":"Disabled"}</span>}</div>
 {error&&<p className="error" role="alert">{error}</p>}
 <div className="rag-layout"><aside className="panel rag-sidebar"><button disabled={busy} onClick={fresh}>+ New conversation</button><h2>Conversations</h2>{convs.length===0&&<small>No conversations yet</small>}{convs.map(c=><button key={c.id} disabled={busy} className={"document "+(c.id===current?"active":"")} onClick={()=>open(c.id)}>{c.title}</button>)}{current&&<div className="rag-controls"><button disabled={busy} className="secondary" onClick={()=>edit()}>Rename</button><button disabled={busy} className="secondary" onClick={()=>edit(true)}>Delete</button></div>}</aside>
 <div className="panel rag-chat"><div className="rag-thread">{turns.length===0&&!busy&&<div className="rag-empty"><h2>What would you like to know?</h2><p className="muted">Upload indexed business documents, then ask a question.</p></div>}{turns.map(t=>t.redacted?<article key={t.id} className="muted">This turn is no longer available because its evidence access changed.</article>:<div key={t.id} className="rag-turn"><div className="rag-question">{t.question}</div>{t.response&&<><div className="rag-between"><small>Stratum · {t.response.status.replaceAll("_"," ")}</small><button className="secondary rag-small" onClick={()=>{setSelected(t.response!);setPreview(null);}}>Evidence</button></div><Inline text={t.response.answer} citations={t.response.citations} onCitation={c=>{setSelected(t.response!);cite(c);}}/><div className="rag-controls"><button className="secondary rag-small" onClick={()=>navigator.clipboard.writeText(t.response!.answer).then(()=>{setCopy(true);}).catch(()=>setError("Clipboard unavailable"))}>{copy?"Copied":"Copy"}</button>{["answered","partially_answered"].includes(t.response.status)&&t.response.citations.length>0&&<button disabled={busy||reportBusy} className="secondary rag-small" onClick={()=>saveTurn(t)}>Save report</button>}{t.response.follow_up_questions.map(f=><button disabled={busy} key={f} className="secondary rag-small" onClick={()=>setQ(f)}>{f}</button>)}</div>{reportIds[t.id]&&<ReportExports id={reportIds[t.id]}/>} {t.response.limitations.map(l=><small key={l}>{l}</small>)}</>}</div>)}
 {busy&&<div role="status" className="rag-turn"><small>{stage}…</small>{live&&<p className="rag-answer">{live}</p>}</div>}</div>
 <form onSubmit={send} className="rag-composer">{settings?.external&&<div className="rag-policy"><small>Hosted generation: use fictional, non-confidential data only. Private documents are excluded.</small>{role==="owner"&&<button type="button" className="secondary rag-small" disabled={busy} onClick={policy}>{settings.external_policy?"Disable hosted generation":"Enable hosted generation"}</button>}<label className="rag-check"><input type="checkbox" checked={consent} disabled={busy||!settings.external_policy} onChange={e=>setConsent(e.target.checked)}/>Consent to external generation for this request</label></div>}
 <label>Analysis mode<select value={advanced?"advanced":"baseline"} disabled={busy} onChange={e=>setAdvanced(e.target.value==="advanced")}><option value="advanced">Automatic advanced retrieval</option><option value="baseline">Baseline hybrid retrieval</option></select></label><label>Question<textarea required maxLength={1000} value={q} onChange={e=>{setQ(e.target.value);setCopy(false);}} placeholder="Ask about the Q3 business report" disabled={busy}/></label><div className="rag-between"><small>{q.length}/1000</small>{busy?<button type="button" className="secondary" onClick={()=>abort.current?.abort()}>Cancel request</button>:<button disabled={!q.trim()||!settings?.configured||!!settings?.external&&(!settings.external_policy||!consent)}>Ask Stratum</button>}</div></form></div>
 <aside className="panel rag-evidence"><h2>Evidence</h2>{!selected&&!preview&&<p className="muted">Source excerpts and generation metrics will appear here.</p>}{preview&&<article><div className="rag-between"><strong>{preview.document_title}</strong><button className="secondary rag-small" onClick={()=>setPreview(null)}>Close</button></div><small>v{preview.version} · {loc(preview.provenance)}</small><blockquote>{preview.source_excerpt}</blockquote><p>{preview.content}</p></article>}{selected&&<><small>{selected.provider} · {selected.model}</small><p className="muted">{selected.usage.total_tokens??0} reported tokens · {selected.evidence_supplied.length} supplied passages</p><Timing values={selected.timings_ms}/>{selected.query_analysis&&<article><h3>Query plan</h3><p>{selected.query_analysis.intent} · {selected.query_analysis.strategy}</p><small>Standalone query</small><p>{selected.query_analysis.standalone_query}</p></article>}{selected.advanced_retrieval&&<article><h3>Retrieval coverage</h3><p>{selected.advanced_retrieval.workflow} · {selected.advanced_retrieval.coverage_status}</p><p>{selected.advanced_retrieval.covered_groups}/{selected.advanced_retrieval.total_groups} groups · {selected.advanced_retrieval.branch_count} branches · {selected.advanced_retrieval.correction_count} corrections · {selected.advanced_retrieval.linked_hops} linked hops</p><small>Coverage heuristic, not a probability of correctness.</small></article>}{selected.citations.map(c=><button key={c.citation_id} className="document" onClick={()=>cite(c)}><span>[{c.number}] {c.document_title}<small>{loc(c.provenance)}</small></span></button>)}{selected.evidence_supplied.map(p=><PassageCard key={p.evidence_id} p={p} kind="evidence"/>)}</>}</aside></div></section>;
}
