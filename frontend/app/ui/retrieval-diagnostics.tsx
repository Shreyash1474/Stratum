"use client";
import {useState} from "react";
import type {Passage,Trace} from "./retrieval-canvas";
import {budgetStats,omissionRows,type RunConfig} from "./retrieval-run-data";

export function RetrievalDiagnostics({trace,config,onOpenSource}:{trace:Trace;config:RunConfig;onOpenSource?:(p:Passage)=>void}){
 const [filter,setFilter]=useState("");
 const stats=budgetStats(trace),rows=omissionRows(trace),groups=new Map<string,number>();
 for(const row of rows)groups.set(row.label,(groups.get(row.label)??0)+1);
 const visible=filter?rows.filter(row=>row.label===filter):rows;
 const t=config.tuning;
 return <section className="panel retrieval-diagnostics" aria-label="Evidence allocation">
 <header className="rag-between"><div><h2>Evidence allocation</h2><p className="muted">Actual context selection from the completed retrieval snapshot.</p></div><span className="canvas-scope">No generation</span></header>
 <div className="allocation-grid">
 <div className="allocation-meter"><small>Serialized evidence token budget</small>
 {stats?<><strong>{stats.used.toLocaleString()} <span>/ {stats.budget.toLocaleString()}</span></strong><div className="allocation-track" role="meter" aria-label="Used evidence tokens" aria-valuemin={0} aria-valuemax={stats.budget} aria-valuenow={stats.used}><div style={{width:stats.percent+"%"}}/></div><div className="rag-between"><small>{stats.percent.toFixed(1)}% used</small><small>{stats.remaining.toLocaleString()} remaining</small></div></>:<p className="muted">Valid token accounting not reported.</p>}
 <small>{trace.context_tokenizer?.model??"Tokenizer not reported"}{trace.context_tokenizer?.method?" · "+trace.context_tokenizer.method:""}</small>
 </div><dl className="allocation-metrics"><div><dt>Evidence passages</dt><dd>{trace.evidence.length}</dd></div><div><dt>Distinct versions</dt><dd>{new Set(trace.evidence.map(p=>p.document_id)).size}</dd></div><div><dt>Expanded parents</dt><dd>{trace.evidence.filter(p=>p.expanded===true).length}</dd></div><div><dt>Recorded omission events</dt><dd>{rows.length}</dd></div></dl></div>
 <p className="allocation-settings">Requested: Top K {config.topK} · candidates {t.candidateK} · rerank {config.mode==="hybrid_rerank"?t.rerankK:"not used"} · per document {t.maxPerDocument} · parents {t.expandParents?"on":"off"} · {config.includeHistory?"history included":"current versions"}{config.createdAfter?" · from "+config.createdAfter:""}{config.createdBefore?" · through "+config.createdBefore:""}</p>
 <div className="allocation-omissions"><div className="rag-between"><h3>Selection decisions</h3><label>Filter reason <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All decisions</option>{Array.from(groups).map(([label,count])=><option key={label} value={label}>{label} ({count})</option>)}</select></label></div>
 <p className="muted">Recorded events only. A skipped parent may still yield a selected child; candidates without a reported event have no inferred reason.</p>
 {visible.length?<div className="allocation-rows">{visible.map((row,i)=><div className="allocation-row" key={i}><div><strong>{row.passage?.title??"Unresolved passage identity"}</strong><small>{row.passage?"v"+row.passage.version+" · "+row.passage.provenance.sources.map(s=>s.locator).join(" · "):row.chunk_id??"No chunk ID reported"}</small></div><span className="omission-note">{row.label}</span>{row.passage&&onOpenSource&&<button type="button" className="secondary" onClick={()=>onOpenSource(row.passage!)}>Open source version</button>}</div>)}</div>:<p className="muted">No recorded omission events.</p>}</div>
 </section>;
}
