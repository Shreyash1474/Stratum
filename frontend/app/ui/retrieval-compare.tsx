"use client";
import {useMemo,useState} from "react";
import type {Passage,Trace} from "./retrieval-canvas";

import {tuningChanges,type RunConfig} from "./retrieval-run-data";
export {sameScope,type RunConfig} from "./retrieval-run-data";
export type RetrievalRun={id:number;config:RunConfig;trace:Trace;wallMs:number};
const keyFor=(p:Passage)=>JSON.stringify([p.document_id,p.version,p.chunk_id]);
const modeNames:Record<string,string>={lexical:"BM25",dense:"Semantic",hybrid:"Hybrid · RRF",hybrid_rerank:"Hybrid + reranker"};
const modeLabel=(mode:string)=>modeNames[mode]??mode;
const duration=(n?:number)=>typeof n==="number"&&Number.isFinite(n)?n.toFixed(1)+" ms":"—";
const locator=(p:Passage)=>p.provenance.sources.map(s=>s.locator).join(" · ")||"No reported locator";
type Row={key:string;a?:Passage;b?:Passage;ar?:number;br?:number;status:"Retained"|"Added"|"Removed"};

export function evidenceRows(a:Trace,b:Trace):Row[]{
 const left=new Map(a.evidence.map((p,i)=>[keyFor(p),{p,rank:i+1}]));
 const right=new Map(b.evidence.map((p,i)=>[keyFor(p),{p,rank:i+1}]));
 return Array.from(new Set([...left.keys(),...right.keys()])).map(key=>{
  const x=left.get(key),y=right.get(key);
  return {key,a:x?.p,b:y?.p,ar:x?.rank,br:y?.rank,status:x&&y?"Retained":y?"Added":"Removed"};
 });
}

function RunColumn({run,label}:{run:RetrievalRun;label:string}){
 const t=run.trace;
 return <section className="compare-run"><div className="compare-run-heading"><span>{label}</span><strong>{modeLabel(t.effective_mode)}</strong></div>
  <div className="compare-run-meta">Requested: {modeLabel(run.config.mode)} · Top K {run.config.topK}</div>
  <small>Pool {run.config.tuning.candidateK} · rerank {run.config.mode==="hybrid_rerank"?run.config.tuning.rerankK:"not used"} · budget {run.config.tuning.budget} · per document {run.config.tuning.maxPerDocument} · parents {run.config.tuning.expandParents?"on":"off"}</small>
  <dl><div><dt>Backend total</dt><dd>{duration(t.timings_ms.total)}</dd></div><div><dt>Browser request</dt><dd>{duration(run.wallMs)}</dd></div><div><dt>Evidence budget</dt><dd>{t.context_tokens} / {t.context_budget}</dd></div><div><dt>Ranked candidates</dt><dd>{t.results.length}</dd></div><div><dt>Evidence passages</dt><dd>{t.evidence.length}</dd></div></dl>
  <small>Embedding: {t.model?.model??"Not reported"} · Reranker: {t.reranker?.model??"Not reported"}</small>
 </section>;
}

function EvidenceSide({passage,rank,label,onOpenSource}:{passage?:Passage;rank?:number;label:string;onOpenSource?:(p:Passage)=>void}){
 return <section className="compare-excerpt"><h3>{label} {rank!==undefined&&<span>E{String(rank).padStart(2,"0")}</span>}</h3>
  {passage?<><strong>{passage.title}</strong><small>v{passage.version} · {locator(passage)}{passage.context_tokens!=null?" · "+passage.context_tokens+" tokens":""}</small>
  <div className="canvas-excerpt" tabIndex={0}>{passage.content}</div>{onOpenSource&&<button type="button" className="secondary" onClick={()=>onOpenSource(passage)}>Open source version</button>}</>:<p className="muted">Not selected in this run. It may still have been retrieved.</p>}
 </section>;
}

export function RetrievalComparison({baseline,current,onOpenSource}:{baseline:RetrievalRun;current:RetrievalRun;onOpenSource?:(p:Passage)=>void}){
 const rows=useMemo(()=>evidenceRows(baseline.trace,current.trace),[baseline,current]);
 const [filter,setFilter]=useState<"All"|"Changes"|"Retained">("All");
 const [selected,setSelected]=useState<string|null>(null);
 const visible=rows.filter(r=>filter==="All"||(filter==="Changes"?r.status!=="Retained"||r.ar!==r.br||r.a?.content!==r.b?.content:r.status==="Retained"));
 const row=visible.find(r=>r.key===selected)??visible[0];
 const retained=rows.filter(r=>r.status==="Retained").length,added=rows.filter(r=>r.status==="Added").length,removed=rows.filter(r=>r.status==="Removed").length;
 const overlap=rows.length?Math.round(100*retained/rows.length)+"%":"—";
 const changes=tuningChanges(baseline.config,current.config);
 const a=baseline.trace.timings_ms.total,b=current.trace.timings_ms.total;
 const delta=Number.isFinite(a)&&Number.isFinite(b)?(b-a>=0?"+":"")+(b-a).toFixed(1)+" ms":"—";
 return <section className="retrieval-comparison" aria-label="Retrieval comparison">
  <header className="compare-header"><div><h2>Evidence delta</h2><p>Same question and filters · completed retrieval snapshots</p></div><span className="canvas-scope">No answer generation</span></header>
  <div className="compare-query"><strong>{baseline.config.query}</strong><small>{baseline.config.department||"All departments"} · {baseline.config.format||"All formats"}{baseline.config.topK!==current.config.topK?" · Top K differs":""} · {baseline.config.includeHistory?"History included":"Current versions"}{baseline.config.createdAfter?" · From "+baseline.config.createdAfter:""}{baseline.config.createdBefore?" · Through "+baseline.config.createdBefore:""}</small>{changes.length>0&&<p className="compare-warning">Settings differ: {changes.join(", ")}. This is not a strategy-only comparison.</p>}</div>
  <div className="compare-runs"><RunColumn run={baseline} label="A / Baseline"/><RunColumn run={current} label="B / Current"/></div>
  <div className="compare-stats">
    {[[retained,"Retained"],[added,"Added"],[removed,"Removed"],[overlap,"Evidence overlap"],[delta,"Backend time Δ"]].map(([value,label])=><div key={label}><small>{label}</small><strong>{value}</strong>{label==="Evidence overlap"&&<span>Shared / union</span>}</div>)}
  </div>
  <div className="compare-table-heading"><div><h3>Passage-level changes</h3><small>Matched by document, version and chunk ID. Ranks are evidence order, not confidence.</small></div><div className="view-switch" aria-label="Passage filter">{(["All","Changes","Retained"] as const).map(f=><button key={f} type="button" className={f===filter?"active":"secondary"} aria-pressed={f===filter} onClick={()=>{setFilter(f);setSelected(null)}}>{f}</button>)}</div></div>
  {!visible.length?<p className="compare-empty">No passages match this filter.{!rows.length?" Neither run selected evidence.":""}</p>:<div className="compare-main">
   <div className="compare-list" aria-label="Compared evidence passages">
    {visible.map(r=>{const p=r.b??r.a!;return <button type="button" key={r.key} className={"compare-row "+(r.key===row?.key?"selected":"")} aria-pressed={r.key===row?.key} onClick={()=>setSelected(r.key)}><span className="compare-row-name"><strong>{p.title}</strong><small>v{p.version} · {locator(p)}</small></span><span className="compare-ranks">{r.ar===undefined?"—":"E"+r.ar} → {r.br===undefined?"—":"E"+r.br}</span><span className={"compare-status "+r.status.toLowerCase()}>{r.status}</span></button>})}
   </div>
   {row&&<div className="compare-inspector"><div className="compare-excerpts"><EvidenceSide label="A / Baseline" passage={row.a} rank={row.ar} onOpenSource={onOpenSource}/><EvidenceSide label="B / Current" passage={row.b} rank={row.br} onOpenSource={onOpenSource}/></div>{row.a&&row.b&&row.a.content!==row.b.content&&<small>Returned excerpts differ for this matched identity. Inspect both versions above.</small>}</div>}
  </div>}
  <footer>Comparison describes retrieval differences, not correctness or causality; timings reflect individual requests. No scores are normalized or treated as confidence.{baseline.config.topK!==current.config.topK?" Different Top K values can change evidence selection.":""}</footer>
 </section>;
}
