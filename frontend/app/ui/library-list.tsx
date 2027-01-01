"use client";
import {useEffect,useState} from "react";
import {api} from "./api";
import {retainEqualSnapshot,observeVisibleRefresh} from "./refresh-data";
import type {Doc,LibraryResponse,LibrarySummary} from "./types";
import {Icon} from "./icons";
import {formatSize,formatDate,stageOf,stages,fileExtensions,type DocumentStage} from "./document-state";
const categories=["hr_policy","financial_report","invoice","procurement","supplier_agreement","legal_contract","cybersecurity_policy","incident_report","compliance_document","operational_report","meeting_minutes","other_unknown"];
const labelCategory=(s:string)=>s.replaceAll("_"," ");
export function LibraryList({selectedId,stage,setStage,onSelect,busy,revision,onSummary}:{selectedId:string|null;stage:DocumentStage;setStage:(s:DocumentStage)=>void;onSelect:(d:Doc)=>void;busy:boolean;revision:number;onSummary:(s:LibrarySummary|null)=>void}){
 const [query,setQuery]=useState(""),[type,setType]=useState(""),[dept,setDept]=useState(""),[scope,setScope]=useState(""),[version,setVersion]=useState(""),[date,setDate]=useState(""),[category,setCategory]=useState(""),[sort,setSort]=useState("recent"),[mode,setMode]=useState<"table"|"grid">("table"),[page,setPage]=useState(0);
 const [result,setResult]=useState<{key:string;data:LibraryResponse|null;error:string}|null>(null);
 const params=new URLSearchParams({q:query.trim(),format:type,department:dept,stage,scope,category,sort,limit:"10",offset:String(page*10)});
 if(version)params.set("version",version);if(date)params.set("uploaded_from",date);
 const key=params.toString(),current=result?.key===key?result:null,visible=current?.data?.items??[],total=current?.data?.total??0;
 const connection=!current?"loading":current.error?"unavailable":"connected";
 const kinds=fileExtensions,depts=["General","Finance","HR","Legal","Procurement","Operations","Cybersecurity","Executive"];
 useEffect(()=>{
  const ctrl=new AbortController();let pending=false;
  async function load(){if(pending||ctrl.signal.aborted)return;pending=true;
   try{const data=await api<LibraryResponse>("/documents/library?"+key,{signal:ctrl.signal});if(ctrl.signal.aborted)return;
    if(!Array.isArray(data.items)||!data.summary||!Number.isInteger(data.total))throw new Error("Invalid library response");
    onSummary(data.summary);
    if(page>0&&page*10>=data.total){setPage(Math.max(0,Math.ceil(data.total/10)-1));return}
    setResult(previous=>retainEqualSnapshot(previous,{key,data,error:""}));
   }catch(e){if(!ctrl.signal.aborted){setResult(previous=>retainEqualSnapshot(previous,{key,data:null,error:e instanceof Error?e.message:"Request failed"}));onSummary(null)}}finally{pending=false}}
  const first=setTimeout(()=>void load(),200);
  const stop=observeVisibleRefresh(()=>void load());
  return()=>{ctrl.abort();clearTimeout(first);stop()};
 },[key,page,revision,onSummary]);
 function reset(){setQuery("");setType("");setDept("");setScope("");setVersion("");setDate("");setCategory("");setStage("all");setSort("recent");setPage(0);}
 function change(fn:()=>void){fn();setPage(0);}
 return <section className="panel library-panel"><div className="rag-between"><h2>Documents</h2><div className="view-switch" aria-label="Document view"><button className={mode==="table"?"active":"secondary"} aria-pressed={mode==="table"} onClick={()=>setMode("table")}>Table</button><button className={mode==="grid"?"active":"secondary"} aria-pressed={mode==="grid"} onClick={()=>setMode("grid")}>Grid</button></div></div>
 <div className="library-search"><Icon name="search"/><input aria-label="Search filenames" placeholder="Search filenames…" maxLength={255} value={query} onChange={e=>change(()=>setQuery(e.target.value))}/></div>
 <div className="library-filters">
 <label>File type<select value={type} onChange={e=>change(()=>setType(e.target.value))}><option value="">All types</option>{kinds.map(k=><option key={k} value={k}>{k.toUpperCase()}</option>)}</select></label>
 <label>Department<select value={dept} onChange={e=>change(()=>setDept(e.target.value))}><option value="">All departments</option>{depts.map(k=><option key={k}>{k}</option>)}</select></label>
 <label>Processing stage<select value={stage} onChange={e=>change(()=>setStage(e.target.value as DocumentStage))}><option value="all">All stages</option><option value="in_progress">In progress</option>{stages.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
 <label>Access<select value={scope} onChange={e=>change(()=>setScope(e.target.value))}><option value="">All scopes</option><option value="organization">Organization</option><option value="private">Private</option></select></label>
 <label>Sort by<select value={sort} onChange={e=>change(()=>setSort(e.target.value))}><option value="recent">Newest</option><option value="oldest">Oldest</option><option value="name">Name</option><option value="size">Largest file</option><option value="version">Latest version</option></select></label>
 <label>Classification<select value={category} onChange={e=>change(()=>setCategory(e.target.value))}><option value="">All categories</option><option value="unclassified">Unclassified</option>{categories.map(c=><option key={c} value={c}>{labelCategory(c)}</option>)}</select></label>
 <label>Version<input type="number" min={1} max={2147483647} placeholder="All versions" value={version} onChange={e=>change(()=>setVersion(e.target.value))}/></label>
 <label>Uploaded from<input type="date" value={date} onChange={e=>change(()=>setDate(e.target.value))}/></label>
 <button className="secondary clear-filters" onClick={reset}>Clear filters</button></div>
 {connection!=="connected"?<p role="status" className="muted">{connection==="loading"?"Loading documents…":current?.error||"Document data unavailable."}</p>:!visible.length?<div className="library-empty"><Icon name="documents" size={28}/><strong>{"No matching documents"}</strong><small>{"Try clearing the filters or upload a document."}</small></div>:mode==="table"?<div className="library-table"><table><thead><tr><th>Name</th><th>Stage</th><th>Size</th><th>Version</th></tr></thead><tbody>{visible.map(d=><tr key={d.id} className={selectedId===d.id?"selected":""}><td><button className="file-name-button" onClick={()=>onSelect(d)}><span className="file-mark">{d.format.toUpperCase()}</span><span>{d.filename}<small>{d.department} · {d.visibility} · {formatDate(d.created_at)}<br/>{d.effective_category?labelCategory(d.effective_category):"Unclassified"}{d.classification_reviewed?" · Reviewed":""}</small></span></button></td><td><span className={"status "+(stageOf(d)==="ready"?"ready":stageOf(d)==="failed"?"failed":"")}>{stageOf(d)}</span><small>{d.chunk_count} chunks</small></td><td>{formatSize(d.size_bytes)}</td><td>v{d.version}</td></tr>)}</tbody></table></div>:<div className="library-grid">{visible.map(d=><button className={"library-tile "+(selectedId===d.id?"selected":"")} key={d.id} onClick={()=>onSelect(d)}><div className="rag-between"><span className="file-mark">{d.format.toUpperCase()}</span><span className={"status "+(stageOf(d)==="ready"?"ready":stageOf(d)==="failed"?"failed":"")}>{stageOf(d)}</span></div><strong>{d.filename}</strong><small>{d.department} · v{d.version} · {d.visibility}</small><small>{formatSize(d.size_bytes)} · {d.chunk_count} chunks</small><small>{d.effective_category?labelCategory(d.effective_category):"Unclassified"}{d.classification_reviewed?" · Reviewed":""}</small></button>)}</div>}
 <footer className="library-pagination"><small>{connection==="connected"?`${total?page*10+1:0}–${Math.min(total,(page+1)*10)} of ${total} matching · ${current?.data?.summary.total} accessible`:"—"}</small><div className="actions"><button className="secondary" disabled={busy||connection!=="connected"||page===0} onClick={()=>setPage(page-1)}>Previous</button><button className="secondary" disabled={busy||connection!=="connected"||(page+1)*10>=total} onClick={()=>setPage(page+1)}>Next</button></div></footer>
 <small className="muted">Filters search all accessible document versions.</small>
 </section>
}
