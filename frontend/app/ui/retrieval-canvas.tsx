"use client";
import {useEffect,useMemo,useRef,useState} from "react";
import {Icon} from "./icons";

export type Passage={chunk_id:string;title:string;document_id:string;version:number;format?:string;department?:string;provenance:{sources:{locator:string}[]};content:string;rank?:number;score?:number;reranking_rank?:number;reranking_score?:number;retrieval_rank?:number;rrf_score?:number;lexical_rank?:number;dense_rank?:number;evidence_id?:string;context_tokens?:number;expanded?:boolean};
type Model={model:string;revision?:string;dimension?:number};
export type Trace={model:Model|null;reranker:Model|null;effective_mode:string;results:Passage[];lexical_results:Passage[];dense_results:Passage[];reranked_results:Passage[];evidence:Passage[];context_tokens:number;context_budget:number;timings_ms:Record<string,number>;context_tokenizer?:{model:string;revision?:string;method?:string}|null;context_omissions:{chunk_id?:string;reason?:string}[]};
type Stage="lexical"|"dense"|"fusion"|"rerank"|"evidence";
type Lane={id:Stage;title:string;items:Passage[];enabled:boolean;timing?:number;scoreLabel:string};
const identity=(p:Passage)=>JSON.stringify([p.document_id,p.version,p.chunk_id]);
const ms=(n?:number)=>typeof n==="number"&&Number.isFinite(n)?n.toFixed(1)+" ms":"—";
const score=(n?:number)=>typeof n==="number"&&Number.isFinite(n)?n.toFixed(3):"—";
const pathLabel=(s:Stage)=>({lexical:"BM25",dense:"Semantic",fusion:"Retrieval",rerank:"Rerank",evidence:"Evidence"}[s]);
function rankedValue(p:Passage,s:Stage,i:number){return s==="rerank"?p.reranking_rank??i+1:s==="evidence"?i+1:p.rank??i+1}
function stageScore(p:Passage,s:Stage){return s==="rerank"?score(p.reranking_score):s==="evidence"?(p.context_tokens==null?"—":p.context_tokens+" tok"):score(p.score)}
export function RetrievalCanvas({trace,question,wallMs,onOpenSource}:{trace:Trace;question:string;wallMs:number|null;onOpenSource?:(p:Passage)=>void}){
 const lanes=useMemo<Lane[]>(()=>{
  const mode=trace.effective_mode;
  return [
   {id:"lexical",title:"Lexical",items:trace.lexical_results,enabled:mode!=="dense",timing:trace.timings_ms.lexical,scoreLabel:"BM25"},
   {id:"dense",title:"Semantic",items:trace.dense_results,enabled:mode!=="lexical",timing:trace.timings_ms.dense,scoreLabel:"Similarity"},
   {id:"fusion",title:mode.startsWith("hybrid")?"Rank fusion":"Ranked results",items:trace.results,enabled:true,timing:trace.timings_ms.fusion,scoreLabel:mode.startsWith("hybrid")?"RRF":"Score"},
   {id:"rerank",title:"Reranking",items:mode==="hybrid_rerank"?trace.reranked_results:[],enabled:mode==="hybrid_rerank",timing:trace.timings_ms.reranking,scoreLabel:"Raw logit"},
   {id:"evidence",title:"Evidence",items:trace.evidence,enabled:true,timing:trace.timings_ms.context,scoreLabel:"Tokens"},
  ];
 },[trace]);
 const [selection,setSelection]=useState<{stage:Stage;key:string}|null>(()=>{const first=trace.evidence[0]??trace.results[0];return first?{stage:trace.evidence.length?"evidence":"fusion",key:identity(first)}:null});
 const [focused,setFocused]=useState(false);
 const [compact,setCompact]=useState(false);
 const board=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null);
 const selectedKey=selection?.key;
 const selectedLane=lanes.find(l=>l.id===selection?.stage);
 const selected=selectedLane?.items.find(p=>identity(p)===selectedKey);
 const selectedRanks=lanes.flatMap(l=>l.items.flatMap((p,i)=>identity(p)===selectedKey?[{id:l.id,rank:rankedValue(p,l.id,i)}]:[]));
 const edges=useMemo(()=>{
  const ids:([Stage,Stage])[]=[["lexical","fusion"],["dense","fusion"],...(trace.effective_mode==="hybrid_rerank"?[["fusion","rerank"],["rerank","evidence"]] as [Stage,Stage][]:[["fusion","evidence"]] as [Stage,Stage][])];
  return ids.flatMap(([from,to])=>{const left=lanes.find(x=>x.id===from)!.items,right=lanes.find(x=>x.id===to)!.items;const keys=new Set(right.map(identity));return left.filter(p=>keys.has(identity(p))).map(p=>({from,to,key:identity(p)}))});
 },[lanes,trace.effective_mode]);
 const visibleLanes=useMemo(()=>lanes.map(l=>({...l,items:focused&&selectedKey?l.items.filter(p=>identity(p)===selectedKey):l.items})),[lanes,focused,selectedKey]);
 useEffect(()=>{
  const root=board.current,layer=canvas.current;if(!root||!layer)return;
  let frame=0;
  const draw=()=>{
   const rect=root.getBoundingClientRect(),w=root.clientWidth,h=root.clientHeight,ratio=Math.min(window.devicePixelRatio||1,2);
   if(!w||!h)return;
   layer.width=Math.ceil(w*ratio);layer.height=Math.ceil(h*ratio);
   const ctx=layer.getContext("2d");if(!ctx)return;
   ctx.scale(ratio,ratio);ctx.clearRect(0,0,w,h);
   const theme=getComputedStyle(root);const accent=theme.getPropertyValue("--accent").trim();const muted=theme.getPropertyValue("--subtle").trim();
   const points=new Map<string,DOMRect>();
   root.querySelectorAll<HTMLElement>("[data-flow-stage][data-flow-key]").forEach(el=>points.set(el.dataset.flowStage+"|"+el.dataset.flowKey,el.getBoundingClientRect()));
   const sorted=[...edges].sort((a,b)=>Number(a.key===selectedKey)-Number(b.key===selectedKey));
   for(const edge of sorted){
    const a=points.get(edge.from+"|"+edge.key),b=points.get(edge.to+"|"+edge.key);if(!a||!b)continue;
    const x1=a.right-rect.left,y1=a.top+a.height/2-rect.top,x2=b.left-rect.left,y2=b.top+b.height/2-rect.top;
    const d=Math.max(15,(x2-x1)*.48);const active=edge.key===selectedKey;
    ctx.strokeStyle=active?accent:muted;ctx.globalAlpha=active?.95:.22;ctx.lineWidth=active?2.2:1;
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.bezierCurveTo(x1+d,y1,x2-d,y2,x2,y2);ctx.stroke();
   }
   ctx.globalAlpha=1;
  };
  const schedule=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(draw)};
  const observer=new ResizeObserver(schedule);observer.observe(root);
  const themeObserver=new MutationObserver(schedule);themeObserver.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  schedule();return()=>{cancelAnimationFrame(frame);observer.disconnect();themeObserver.disconnect()};
 },[edges,selectedKey,visibleLanes,compact]);
 function reveal(el:HTMLElement|null|undefined){
  const scroller=board.current?.parentElement;if(!scroller||!el)return;
  const s=scroller.getBoundingClientRect(),t=el.getBoundingClientRect();
  scroller.scrollTo({top:scroller.scrollTop+t.top-s.top-12,left:Math.max(0,scroller.scrollLeft+t.left-s.left-12),behavior:"auto"});
 }
 function jumpToStage(stage:Stage){reveal(board.current?.querySelector<HTMLElement>(".lane-"+stage))}
 function jumpToRank(stage:Stage,key:string){
  setSelection({stage,key});
  const el=Array.from(board.current?.querySelectorAll<HTMLElement>("[data-flow-stage][data-flow-key]")??[]).find(n=>n.dataset.flowStage===stage&&n.dataset.flowKey===key);
  reveal(el);
 }
 function lane(l:Lane){
  return <section className={"flow-lane lane-"+l.id} key={l.id}>
   <header><div className="flow-lane-title"><span className={"flow-stage-dot "+(l.enabled?"active":"")}/><strong>{l.title}</strong><span className="flow-stage-count">{l.items.length}</span></div><small>{l.enabled?ms(l.timing)+" · "+l.scoreLabel:"Not used in this strategy"}</small></header>
   {!l.items.length?<div className="flow-no-match">{l.enabled?(focused?"No matching candidate":"No candidates"):"Skipped"}</div>:l.items.map((p,i)=>{
    const original=lanes.find(x=>x.id===l.id)!.items.findIndex(x=>identity(x)===identity(p));
    const key=identity(p),active=key===selectedKey,rank=rankedValue(p,l.id,original<0?i:original);
    return <button className={"flow-node "+(active?"linked ":"")+(active&&selection?.stage===l.id?"inspected ":"")+(l.id==="evidence"?"evidence-node":"")} key={key} data-flow-stage={l.id} data-flow-key={key} title={p.title+" · "+p.provenance.sources.map(s=>s.locator).join(" · ")} aria-label={l.title+" rank "+rank+": "+p.title} aria-pressed={active&&selection?.stage===l.id} onClick={()=>setSelection({stage:l.id,key})}>
     <span className="flow-node-rank">{l.id==="evidence"?"E":"#"}{String(rank).padStart(2,"0")}</span><span className="flow-node-body"><strong>{p.title}</strong><small>{stageScore(p,l.id)} · v{p.version}</small><small className="flow-locator">{p.provenance.sources.map(s=>s.locator).join(" · ")||"No locator"}</small></span><span className="flow-port"/>
    </button>
   })}
  </section>
 }
 const omissions=selected?trace.context_omissions.filter(o=>o.chunk_id===selected.chunk_id):[];
 return <section className="investigation-result" aria-label="Retrieval execution canvas">
  <div className="canvas-execution-heading"><div><span className="trace-dot"/> <strong>Retrieval completed</strong><small>{question}</small></div><div className="canvas-execution-metrics"><div><small>Backend total</small><strong>{ms(trace.timings_ms.total)}</strong></div><div><small>Browser request</small><strong>{ms(wallMs??undefined)}</strong></div><div><small>Evidence tokens</small><strong>{trace.context_tokens} / {trace.context_budget}</strong></div></div></div>
  <div className="canvas-workspace">
   <div className="canvas-graph-panel">
    <div className="graph-toolbar"><div><h2>Candidate flow</h2><small>Matching chunk identity across actual ranking stages.</small></div><div className="graph-controls"><select aria-label="Jump to stage" value="" onChange={e=>{if(e.target.value)jumpToStage(e.target.value as Stage)}}><option value="">Jump to stage</option>{lanes.map(l=><option key={l.id} value={l.id}>{l.title}</option>)}</select><button type="button" className={focused?"selected-control":"secondary"} disabled={!selectedKey} aria-pressed={focused} onClick={()=>setFocused(v=>!v)}>{focused?"Show all candidates":"Isolate path"}</button><button type="button" className="secondary" aria-pressed={compact} onClick={()=>setCompact(v=>!v)}>{compact?"Expand nodes":"Compact nodes"}</button></div></div>
    <div className="graph-scroll" tabIndex={0} aria-label="Scrollable ranking graph">
     <div className={"flow-board "+(compact?"compact":"")} ref={board}><canvas ref={canvas} className="flow-connections" aria-hidden="true"/><div className="flow-branch">{lane(visibleLanes[0])}{lane(visibleLanes[1])}</div>{lane(visibleLanes[2])}{lane(visibleLanes[3])}{lane(visibleLanes[4])}</div>
    </div>
    <footer className="graph-caption"><span><i/> Selected passage path</span><span>{edges.length} matching stage links · {trace.evidence.length} selected passages</span></footer>
   </div>
   <aside className="canvas-evidence" aria-label="Passage inspector"><header><Icon name="search" size={17}/><h2>Passage inspector</h2></header>
    {selected&&selectedLane?<><small className="inspector-kicker">{selectedLane.title} · {selected.format??"document"} · v{selected.version}</small><h3>{selected.title}</h3><small>{selected.provenance.sources.map(s=>s.locator).join(" · ")||"No reported source locator"}</small>
    <div className="rank-history">{selectedRanks.map(r=><button type="button" key={r.id} className={selection?.stage===r.id?"active":"secondary"} onClick={()=>jumpToRank(r.id,selectedKey!)}><small>{pathLabel(r.id)}</small><strong>{r.id==="evidence"?"E":"#"}{r.rank}</strong></button>)}</div>
    <div className="passage-stat"><span>{selectedLane.scoreLabel}</span><strong>{stageScore(selected,selectedLane.id)}</strong></div>
    {selectedLane.id==="rerank"&&selected.retrieval_rank!=null&&selected.reranking_rank!=null&&<div className="passage-stat"><span>Rank change</span><strong>{selected.retrieval_rank} → {selected.reranking_rank}</strong></div>}
    <div className="passage-stat"><span>Evidence selection</span><strong>{trace.evidence.some(p=>identity(p)===selectedKey)?"Selected":"Not selected"}</strong></div>
    {selected.expanded&&<small>Context expanded to source parent.</small>}
    {omissions.map((o,i)=><small className="omission-note" key={i}>{o.reason?.replaceAll("_"," ")??"Omission reported"}</small>)}
    <div className="excerpt-heading"><span>Source excerpt</span></div><div className="canvas-excerpt" tabIndex={0}>{selected.content}</div>
    {onOpenSource&&<button className="secondary" type="button" onClick={()=>onOpenSource(selected)}>Open source version</button>}<small>Ranking scores are method-specific, not answer confidence.</small></>:<p className="muted">No candidates returned for this query.</p>}
   </aside>
  </div>
  <div className="trace-system"><div><small>Embedding model</small><strong>{trace.model?.model??"Not used"}</strong></div><div><small>Cross-encoder</small><strong>{trace.reranker?.model??"Not used"}</strong></div><div><small>Context omissions</small><strong>{trace.context_omissions.length}</strong></div><div><small>Execution scope</small><strong>Retrieval only · no answer generated</strong></div></div>
 </section>
}
