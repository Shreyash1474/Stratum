"use client";
import {useState} from "react";
import type {Doc} from "./types";
import {Icon} from "./icons";
import {stageOf,stages,formatSize,formatDate} from "./document-state";

export function IndexAtlas({docs,loaded,onDocument}:{docs:Doc[];loaded:boolean;onDocument:(d:Doc)=>void}){
 const [groupBy,setGroupBy]=useState<"department"|"format">("department");
 const [selectedId,setSelectedId]=useState("");
 const [query,setQuery]=useState("");
 const matches=loaded?docs.filter(d=>d.filename.toLowerCase().includes(query.trim().toLowerCase())):[];
 const selected=matches.find(d=>d.id===selectedId)??matches[0];
 const groups=Object.entries(matches.reduce<Record<string,Doc[]>>((acc,d)=>{
  const key=groupBy==="format"?d.format.toUpperCase():d.department||"Unassigned";
  (acc[key]??=[]).push(d);return acc;
 },Object.create(null))).sort(([a],[b])=>a.localeCompare(b));
 return <section className="atlas-panel" aria-label="Knowledge index atlas">
  <header className="atlas-toolbar">
   <div><h2><Icon name="models" size={19}/> Knowledge index atlas</h2><small>Inspect accessible document records by department or format.</small></div>
   <div className="atlas-controls"><label><span className="atlas-field-label">Group by</span><select aria-label="Atlas group by" value={groupBy} onChange={e=>setGroupBy(e.target.value as "department"|"format")}><option value="department">Department</option><option value="format">File type</option></select></label><label><span className="atlas-field-label">Filter</span><input aria-label="Atlas search" placeholder="Filename…" value={query} onChange={e=>setQuery(e.target.value)}/></label></div>
  </header>
  <div className="atlas-layout">
   <div className="atlas-map">
    <div className="atlas-map-header"><span>{loaded?matches.length:"—"} records {query?"matching":"shown"}</span><span><i className="atlas-dot ready"/> Indexed <i className="atlas-dot pending"/> Pending <i className="atlas-dot failed"/> Failed</span></div>
    {!loaded?<div className="atlas-empty">Document data unavailable.</div>:!matches.length?<div className="atlas-empty">{docs.length?"No matching filenames.":"Upload a document to populate the index atlas."}</div>:<div className="atlas-groups">{groups.map(([group,items])=><section className="atlas-group" key={group}>
      <div className="atlas-group-heading"><strong>{group}</strong><small>{items.length} {items.length===1?"record":"records"}</small></div>
      <div className="atlas-nodes">{items.map(d=><button key={d.id} aria-label={"Inspect atlas document "+d.filename} aria-pressed={selected?.id===d.id} title={d.filename+" · "+stageOf(d)} className={"atlas-node "+(selected?.id===d.id?"selected ":"")+stageOf(d)} onClick={()=>setSelectedId(d.id)}>
       <span className="atlas-node-meta"><span className="atlas-dot"/><span>{d.format.toUpperCase()}</span><span>v{d.version}</span></span>
       <strong>{d.filename}</strong>
       <span className="atlas-node-count">{d.chunk_count} chunks <Icon name="arrow" size={12}/></span>
      </button>)}</div>
    </section>)}</div>}
   </div>
   <aside className="atlas-inspector" aria-label="Selected atlas document">
    <div className="inspector-title"><Icon name="search" size={16}/> Record inspector</div>
    {selected?<><div className="inspector-file"><span className="file-mark">{selected.format.toUpperCase()}</span><strong>{selected.filename}</strong></div>
    <span className={"status "+(stageOf(selected)==="ready"?"ready":stageOf(selected)==="failed"?"failed":"")}>{stages.find(s=>s.id===stageOf(selected))?.label}</span>
    <div className="inspector-counts"><div><strong>{selected.chunk_count}</strong><small>Chunks</small></div><div><strong>{selected.index_count}</strong><small>Vectors</small></div></div>
    <dl className="inspector-fields"><dt>Department</dt><dd>{selected.department}</dd><dt>Version</dt><dd>v{selected.version}</dd><dt>Access</dt><dd>{selected.visibility}</dd><dt>File size</dt><dd>{formatSize(selected.size_bytes)}</dd><dt>Uploaded</dt><dd>{formatDate(selected.created_at)}</dd><dt>Chunking</dt><dd>{selected.chunk_status}</dd><dt>Index</dt><dd>{selected.index_status}</dd>{selected.index_model&&<><dt>Embedding model</dt><dd>{selected.index_model}</dd></>}</dl>
    <button className="secondary inspector-open" onClick={()=>onDocument(selected)}>Open source inspector <Icon name="arrow" size={15}/></button>
    </>:<p className="muted">No document selected.</p>}
   </aside>
  </div>
  <footer className="atlas-footer"><span>One tile per accessible document record. Grouping is metadata, not semantic similarity.</span><span>{docs.length===100?"First 100 records":"Current document snapshot"}</span></footer>
 </section>
}
