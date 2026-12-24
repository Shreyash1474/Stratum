"use client";
import {useEffect,useMemo,useRef,useState} from "react";
import {ApiError,api} from "./api";
import {Icon} from "./icons";
import type {Doc} from "./types";
import {deriveLabels,docKey,graphTypes,GRAPH_MAX_DOCS,GRAPH_MAX_LABELS,GRAPH_PAGE_LIMIT,summarize,type EntityResponse,type LabelNode,type LoadedDoc,type Mention,typeLabel} from "./entity-graph-data";

type Selection={kind:"document"|"label";key:string};
const graphDocKey=(d:Doc)=>"doc:"+docKey(d);
const graphLabelKey=(n:LabelNode)=>"label:"+n.key;
function EntityNetwork({records,labels,selection,onSelect}:{records:LoadedDoc[];labels:LabelNode[];selection:Selection|null;onSelect:(s:Selection)=>void}){
 const board=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null);
 const edges=useMemo(()=>labels.flatMap(n=>[...new Set(n.mentions.map(m=>graphDocKey(m.doc)))].map(doc=>({doc,label:graphLabelKey(n)}))),[labels]);
 const active=selection?(selection.kind==="document"?"doc:":"label:")+selection.key:"";
 useEffect(()=>{
  const root=board.current,surface=canvas.current;if(!root||!surface)return;
  let frame=0;
  function draw(){
   if(!root||!surface)return;
   const rect=root.getBoundingClientRect(),w=root.clientWidth,h=root.clientHeight,ratio=Math.min(window.devicePixelRatio||1,2);
   if(!w||!h)return;
   surface.width=Math.ceil(w*ratio);surface.height=Math.ceil(h*ratio);
   const ctx=surface.getContext("2d");if(!ctx)return;ctx.scale(ratio,ratio);
   const style=getComputedStyle(root),accent=style.getPropertyValue("--accent").trim(),muted=style.getPropertyValue("--muted").trim();
   const points=new Map(Array.from(root.querySelectorAll<HTMLElement>("[data-graph-node]")).map(el=>[el.dataset.graphNode!,el.getBoundingClientRect()]));
   for(const e of [...edges].sort((a,b)=>Number(a.doc===active||a.label===active)-Number(b.doc===active||b.label===active))){
    const a=points.get(e.doc),b=points.get(e.label);if(!a||!b)continue;
    const left=b.left<a.left,x1=(left?a.left:a.right)-rect.left,y1=a.top+a.height/2-rect.top,x2=(left?b.right:b.left)-rect.left,y2=b.top+b.height/2-rect.top,d=(x2-x1)*.55;
    const selected=e.doc===active||e.label===active;
    ctx.strokeStyle=selected?accent:muted;ctx.globalAlpha=selected?.95:.25;ctx.lineWidth=selected?2:1;
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.bezierCurveTo(x1+d,y1,x2-d,y2,x2,y2);ctx.stroke();
   }
   ctx.globalAlpha=1;
  }
  const schedule=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(draw)};
  const resize=new ResizeObserver(schedule);resize.observe(root);
  const theme=new MutationObserver(schedule);theme.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  schedule();return()=>{cancelAnimationFrame(frame);resize.disconnect();theme.disconnect()};
 },[edges,active]);
 const linkedDocs=new Set(edges.filter(e=>e.label===active).map(e=>e.doc));
 const linkedLabels=new Set(edges.filter(e=>e.doc===active).map(e=>e.label));
 function labelNode(n:LabelNode){
  const key=graphLabelKey(n);
  return <button key={key} type="button" className={"kg-node kg-label-node "+(active===key?"active-node":linkedLabels.has(key)?"linked-node":"")} data-graph-node={key} aria-pressed={active===key} onClick={()=>onSelect({kind:"label",key:n.key})} title={n.value+" · "+typeLabel(n.type)}><small>{typeLabel(n.type)}</small><strong>{n.value}</strong><span>{n.documentCount} {n.documentCount===1?"source":"sources"} · {n.mentions.length} {n.mentions.length===1?"mention":"mentions"}</span></button>
 }
 const left=labels.filter((_,i)=>i%2===0),right=labels.filter((_,i)=>i%2===1);
 return <div className="kg-graph-scroll" tabIndex={0} aria-label="Scrollable document and entity graph">
  <div className="kg-board" ref={board}>
   <canvas ref={canvas} className="kg-links" aria-hidden="true"/>
   <div className="kg-orbit-column"><span className="kg-col-title">Extracted labels</span><div>{left.map(labelNode)}</div></div>
   <div className="kg-orbit-column kg-doc-column"><span className="kg-col-title">Source documents</span><div>{records.map(r=>{const key=graphDocKey(r.doc),count=labels.filter(n=>n.mentions.some(m=>docKey(m.doc)===docKey(r.doc))).length;return <button type="button" key={key} data-graph-node={key} className={"kg-node kg-doc-node "+(active===key?"active-node":linkedDocs.has(key)?"linked-node":"")} aria-pressed={active===key} onClick={()=>onSelect({kind:"document",key:docKey(r.doc)})} title={r.doc.filename}><Icon name="documents" size={18}/><strong>{r.doc.filename}</strong><small>v{r.doc.version} · {count} visible labels</small></button>})}</div></div>
   <div className="kg-orbit-column"><span className="kg-col-title">Extracted labels</span><div>{right.map(labelNode)}</div></div>
  </div>
 </div>;
}

export function KnowledgeGraph({docs,onDocument}:{docs:Doc[];onDocument:(d:Doc)=>void}){
 const [chosen,setChosen]=useState<string[]>([]),[docQuery,setDocQuery]=useState(""),[loaded,setLoaded]=useState<LoadedDoc[]>([]),[loading,setLoading]=useState(false),[progress,setProgress]=useState(""),[error,setError]=useState("");
 const [query,setQuery]=useState(""),[kind,setKind]=useState(""),[confirmed,setConfirmed]=useState(false),[shared,setShared]=useState(false),[selection,setSelection]=useState<Selection|null>(null);
 const controller=useRef<AbortController|null>(null),alive=useRef(true);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;controller.current?.abort()}},[]);
 const ready=docs.filter(d=>d.status==="ready");
 const available=new Set(ready.map(docKey));
 const validChosen=chosen.filter(k=>available.has(k));
 const selectionScope=JSON.stringify(validChosen);
 const originalScope=JSON.stringify(chosen);
 // Document access/version changes invalidate the entire in-memory snapshot.
 useEffect(()=>{if(selectionScope!==originalScope){controller.current?.abort();controller.current=null;setChosen(validChosen);setLoaded([]);setSelection(null);setLoading(false);setProgress("");setError("Document scope changed. Load the graph again.")}},[selectionScope,originalScope]);
 const safeLoaded=selectionScope===originalScope?loaded.filter(r=>available.has(docKey(r.doc))):[];
 const labels=useMemo(()=>deriveLabels(safeLoaded,{query,type:kind,confirmed,shared}),[safeLoaded,query,kind,confirmed,shared]);
 const visible=labels.slice(0,GRAPH_MAX_LABELS);
 const graphRecords=safeLoaded.filter(r=>r.status==="ready"&&r.mismatch===0);
 const active=selection?.kind==="label"&&visible.some(n=>n.key===selection.key)||selection?.kind==="document"&&graphRecords.some(r=>docKey(r.doc)===selection.key)?selection:visible.length?{kind:"label" as const,key:visible[0].key}:graphRecords.length?{kind:"document" as const,key:docKey(graphRecords[0].doc)}:null;
 const activeLabel=active?.kind==="label"?visible.find(n=>n.key===active.key):undefined;
 const activeDoc=active?.kind==="document"?graphRecords.find(r=>docKey(r.doc)===active.key):undefined;
 const mentions:Mention[]=activeLabel?.mentions??(activeDoc?labels.flatMap(n=>n.mentions.filter(m=>docKey(m.doc)===docKey(activeDoc.doc))):[]);
 const [mentionPage,setMentionPage]=useState(0);
 function select(s:Selection){setSelection(s);setMentionPage(0)}
 function toggle(key:string){controller.current?.abort();controller.current=null;setChosen(old=>old.includes(key)?old.filter(k=>k!==key):old.length<GRAPH_MAX_DOCS?[...old,key]:old);setLoaded([]);setSelection(null);setMentionPage(0);setLoading(false);setProgress("");setError("")}
 function clear(){controller.current?.abort();controller.current=null;setChosen([]);setLoaded([]);setSelection(null);setMentionPage(0);setLoading(false);setProgress("");setError("")}
 async function load(){
  if(loading||!validChosen.length)return;
  const selected=validChosen.flatMap(key=>ready.filter(d=>docKey(d)===key));
  const ctrl=new AbortController();controller.current?.abort();controller.current=ctrl;setLoading(true);setLoaded([]);setSelection(null);setMentionPage(0);setError("");
  const records:LoadedDoc[]=[];
  try{
   for(const [i,doc] of selected.entries()){
    if(ctrl.signal.aborted)return;
    setProgress("Reading document "+(i+1)+" of "+selected.length);
    try{
     const response=await api<EntityResponse>("/entities/"+encodeURIComponent(doc.id)+"?limit="+GRAPH_PAGE_LIMIT+"&offset=0",{signal:ctrl.signal});
     if(ctrl.signal.aborted)return;
     const record=summarize(doc,response);
     if(record.mismatch){record.items=[];record.status="version_mismatch"}
     records.push(record);
    }catch(e){
     if(ctrl.signal.aborted)return;
     if(e instanceof ApiError&&e.status===401)throw e;
     records.push({doc,status:e instanceof ApiError&&[403,404].includes(e.status)?"unavailable":"failed_request",total:0,items:[],truncated:false,mismatch:0});
    }
   }
   if(!ctrl.signal.aborted&&alive.current)setLoaded(records);
  }catch(e){if(!ctrl.signal.aborted&&alive.current)setError(e instanceof Error?e.message:"Could not load graph")}
  finally{if(!ctrl.signal.aborted&&alive.current){setLoading(false);setProgress("");controller.current=null}}
 }
 const filteredDocs=ready.filter(d=>d.filename.toLowerCase().includes(docQuery.trim().toLowerCase()));
 const pageSize=12,displayPage=Math.min(mentionPage,Math.max(0,Math.ceil(mentions.length/pageSize)-1));
 return <section className="knowledge-graph-page">
  <header className="canvas-heading"><div><h1>Knowledge graph</h1><p className="muted">Explore extracted business labels and trace every link to a source occurrence.</p></div><span className="canvas-scope"><span className="trace-dot"/> Local entity extraction · read only</span></header>
  <section className="kg-scope panel"><div className="kg-scope-title"><div><h2>Choose source documents</h2><small>Up to {GRAPH_MAX_DOCS} ready documents from the current accessible list. First {GRAPH_PAGE_LIMIT} extracted occurrences per document.</small></div><div className="kg-actions"><button className="secondary" type="button" disabled={!validChosen.length} onClick={clear}>Clear</button><button type="button" disabled={!validChosen.length||loading} onClick={()=>void load()}>{loading?"Loading…":safeLoaded.length?"Reload graph":"Build graph"} <Icon name="arrow" size={14}/></button></div></div>
   <label className="kg-docsearch">Filter documents<input value={docQuery} maxLength={100} onChange={e=>setDocQuery(e.target.value)} placeholder="Search filenames"/></label><div className="kg-doc-picker" role="group" aria-label="Source documents">{filteredDocs.map(d=><label key={docKey(d)} className={validChosen.includes(docKey(d))?"chosen":""}><input type="checkbox" checked={validChosen.includes(docKey(d))} disabled={loading||(!validChosen.includes(docKey(d))&&validChosen.length>=GRAPH_MAX_DOCS)} onChange={()=>toggle(docKey(d))}/><span><strong>{d.filename}</strong><small>{d.department} · v{d.version}</small></span></label>)}{!filteredDocs.length&&<p className="muted">No matching ready documents.</p>}</div>
   <div className="kg-scope-footer"><small>{validChosen.length} / {GRAPH_MAX_DOCS} selected · {ready.length} ready in current list</small>{loading&&<span role="status">{progress}</span>}</div>
   {error&&<p role="alert" className="error">{error}</p>}
  </section>
  {!safeLoaded.length&&!loading&&<section className="kg-empty panel"><Icon name="entities" size={42}/><h2>Find connections in your documents</h2><p>Choose documents and build a graph from their existing entity extractions. No extraction jobs or hosted requests are started.</p></section>}
  {!!safeLoaded.length&&<>
   <section className="kg-coverage" aria-label="Document coverage">{safeLoaded.map(r=><div key={docKey(r.doc)}><span className={"kg-status "+(r.status==="ready"?"ready":"")}>{typeLabel(r.status)}</span><strong>{r.doc.filename}</strong><small>{r.status==="ready"?r.items.length+" / "+r.total+" occurrences read"+(r.truncated||r.items.length<r.total?" · Partial coverage":""):r.status==="not_extracted"?"A document manager can run extraction in Entity intelligence.":r.status==="pending"?"Extraction in progress; reload when ready.":r.status==="version_mismatch"?"Snapshot version mismatch; reload.":"No graph data available."}</small></div>)}</section>
   <section className="kg-result">
    <div className="kg-result-title"><div><h2>Document–entity network</h2><p>Links mean a label was extracted from that document. Shared labels are not proof of entity identity.</p></div><span className="kg-result-count">{visible.length} / {labels.length} labels · {visible.reduce((sum,n)=>sum+n.documentCount,0)} links</span></div>
    <div className="kg-filters"><label>Find label<input value={query} onChange={e=>{setQuery(e.target.value);setMentionPage(0)}} maxLength={100} placeholder="Search business labels"/></label><label>Entity type<select value={kind} onChange={e=>{setKind(e.target.value);setMentionPage(0)}}><option value="">All business types</option>{graphTypes.map(t=><option key={t} value={t}>{typeLabel(t)}</option>)}</select></label><label className="kg-check"><input type="checkbox" checked={shared} onChange={e=>{setShared(e.target.checked);setMentionPage(0)}}/> Shared labels only</label><label className="kg-check"><input type="checkbox" checked={confirmed} onChange={e=>{setConfirmed(e.target.checked);setMentionPage(0)}}/> Confirmed only</label></div>
    {labels.length>GRAPH_MAX_LABELS&&<p className="kg-limit">Showing {GRAPH_MAX_LABELS} labels ordered by source count and mention count. Narrow filters to inspect other labels.</p>}
    <div className="kg-workspace">
     <div className="kg-graph-panel">{visible.length?<EntityNetwork records={graphRecords} labels={visible} selection={active} onSelect={select}/>:<div className="kg-empty"><Icon name="entities" size={38}/><h3>No matching business labels</h3><p>Adjust filters or choose other extracted documents.</p></div>}<footer><span><i/> Selected source link</span><span>Rejected mentions and person/email types excluded.</span></footer></div>
     <aside className="kg-inspector" aria-label="Graph source inspector"><header><Icon name="search" size={17}/><h2>Source inspector</h2></header>
      {activeLabel||activeDoc?<><small className="inspector-kicker">{activeLabel?typeLabel(activeLabel.type):"Source document"}</small><h3>{activeLabel?.value??activeDoc?.doc.filename}</h3><p className="muted">{mentions.length} {mentions.length===1?"occurrence":"occurrences"} in matching loaded data{activeLabel?" · "+activeLabel.documentCount+" source documents":""}</p>{activeDoc&&<button type="button" className="secondary" onClick={()=>onDocument(activeDoc.doc)}>Open document</button>}
       <div className="kg-mentions">{mentions.slice(displayPage*pageSize,(displayPage+1)*pageSize).map(m=><article key={JSON.stringify([docKey(m.doc),m.occurrence.id])}><div className="kg-mention-top"><strong>{m.occurrence.original_text}</strong><span className="kg-review">{m.occurrence.review_status}</span></div><button type="button" className="kg-source-link" onClick={()=>onDocument(m.doc)}>{m.doc.filename} <Icon name="arrow" size={12}/></button><small>v{m.occurrence.document_version} · {m.occurrence.locator} · chars {m.occurrence.start_offset}–{m.occurrence.end_offset}</small><small>{m.occurrence.extraction_method} · {m.occurrence.model_identifier}</small></article>)}</div>
       {mentions.length>pageSize&&<div className="kg-actions"><button className="secondary" disabled={displayPage===0} onClick={()=>setMentionPage(displayPage-1)}>Previous</button><small>{displayPage+1} / {Math.ceil(mentions.length/pageSize)}</small><button className="secondary" disabled={(displayPage+1)*pageSize>=mentions.length} onClick={()=>setMentionPage(displayPage+1)}>Next</button></div>}
      </>:<p className="muted">Select a node to inspect its extracted occurrences.</p>}
      <small>Offsets refer to parsed sections, not raw file bytes. Review status is captured at load time.</small>
     </aside>
    </div>
   </section>
  </>}
 </section>;
}
