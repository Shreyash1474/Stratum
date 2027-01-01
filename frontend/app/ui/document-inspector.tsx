"use client";
import {TechnicalDetails} from "./technical-details";
import {useEffect,useRef,useState,type FormEvent} from "react";
import {api,apiFetch,ApiError} from "./api";
import {retainEqualSnapshot,observeVisibleRefresh} from "./refresh-data";
import {fileAccept,fileIssue,formatDate,formatSize,stageOf} from "./document-state";
import {PdfPreview} from "./pdf-preview";
import type {Doc,Section,Chunk} from "./types";

type Detail=Doc&{section_count:number};
type Version={id:string;filename:string;version:number;status:string;created_at:string};
type Grant={user_id:string;email:string};
type Tab="pdf"|"sections"|"chunks"|"versions"|"access"|"operations";
const tabs:[Tab,string][]=[["sections","Source sections"],["pdf","PDF preview"],["chunks","Inspect chunks"],["versions","Versions"],["access","Access"],["operations","Operations"]];
const denied=(e:unknown)=>e instanceof ApiError&&[401,403,404].includes(e.status);
const message=(e:unknown)=>e instanceof Error?e.message:"Request failed";
const json=(data:unknown)=>({method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});

export function DocumentInspector({id,busy,onSelect,onClose,onChanged}:{id:string;busy:boolean;onSelect:(id:string)=>void;onClose:()=>void;onChanged:()=>Promise<void>}){
 const [doc,setDoc]=useState<Detail|null>(null),[error,setError]=useState(""),[revision,setRevision]=useState(0);
 const request=useRef<AbortController|null>(null);
 useEffect(()=>{
  let active=true;
  async function load(){
   if(request.current)return;
   const ctrl=new AbortController();request.current=ctrl;
   try{
    const result=await api<Detail>("/documents/"+encodeURIComponent(id),{signal:ctrl.signal});
    if(!active||ctrl.signal.aborted)return;
    if(result.id!==id)throw new Error("Unexpected document identity");
    setDoc(previous=>retainEqualSnapshot(previous,result));setError("");
   }catch(e){if(active&&!ctrl.signal.aborted){setDoc(null);setError(denied(e)?"Document is no longer accessible.":message(e))}}
   finally{if(request.current===ctrl)request.current=null}
  }
  void load();const stop=observeVisibleRefresh(()=>void load());
  return()=>{active=false;stop();request.current?.abort();request.current=null};
 },[id,revision]);
 function invalidate(){request.current?.abort();request.current=null;setDoc(null);setError("Document access changed. Refresh to recheck.");}
 return <section className="panel doc-inspector" aria-label="Document source inspector">
  <div className="rag-between"><h2>Source inspection</h2><div className="actions"><button className="secondary" onClick={()=>{setDoc(null);setRevision(v=>v+1)}}>Refresh</button><button className="secondary" onClick={onClose}>Close</button></div></div>
  {!doc?<p role={error?"alert":"status"} className={error?"error":"muted"}>{error||"Checking document access…"}</p>:<InspectorBody key={doc.id+":"+doc.can_manage} doc={doc} busy={busy} onSelect={onSelect} onClose={onClose} onDenied={invalidate} onChanged={async()=>{setRevision(v=>v+1);await onChanged()}}/>}
 </section>
}

function InspectorBody({doc,busy,onSelect,onClose,onDenied,onChanged}:{doc:Detail;busy:boolean;onSelect:(id:string)=>void;onClose:()=>void;onDenied:()=>void;onChanged:()=>Promise<void>}){
 const path="/documents/"+encodeURIComponent(doc.id);
 const [tab,setTab]=useState<Tab>("sections"),[page,setPage]=useState(0),[kind,setKind]=useState("child"),[epoch,setEpoch]=useState(0);
 const [sections,setSections]=useState<Section[]>([]),[chunks,setChunks]=useState<Chunk[]>([]),[total,setTotal]=useState(0),[versions,setVersions]=useState<Version[]>([]),[grants,setGrants]=useState<Grant[]>([]);
 const [loading,setLoading]=useState(false),[readError,setReadError]=useState(""),[error,setError]=useState(""),[info,setInfo]=useState(""),[working,setWorking]=useState(false);
 const [versionFile,setVersionFile]=useState<File|null>(null),[shareEmail,setShareEmail]=useState(""),[strategy,setStrategy]=useState("structural"),[chunkSize,setChunkSize]=useState("256");
 const life=useRef<AbortController|null>(null);
 useEffect(()=>{const ctrl=new AbortController();life.current=ctrl;return()=>{ctrl.abort();life.current=null}},[]);
 const unavailable=doc.status!=="ready",chunksUnavailable=doc.chunk_status!=="ready"||unavailable;
 useEffect(()=>{
  const ctrl=new AbortController();
  setReadError("");setLoading(false);setSections([]);setChunks([]);setTotal(0);setVersions([]);setGrants([]);
  if((tab==="sections"&&unavailable)||(tab==="chunks"&&chunksUnavailable)||(tab==="access"&&!doc.can_manage)||tab==="operations"||tab==="pdf")return;
  setLoading(true);
  async function load(){
   try{
    if(tab==="sections"){const r=await api<Section[]>(path+"/sections?limit=50&offset="+page*50,{signal:ctrl.signal});if(!ctrl.signal.aborted)setSections(r)}
    if(tab==="chunks"){const r=await api<{items:Chunk[];count:number}>(path+"/chunks?kind="+kind+"&limit=50&offset="+page*50,{signal:ctrl.signal});if(!ctrl.signal.aborted){setChunks(r.items);setTotal(r.count)}}
    if(tab==="versions"){const r=await api<Version[]>(path+"/versions",{signal:ctrl.signal});if(!ctrl.signal.aborted)setVersions(r)}
    if(tab==="access"){const r=await api<Grant[]>(path+"/grants",{signal:ctrl.signal});if(!ctrl.signal.aborted)setGrants(r)}
   }catch(e){if(!ctrl.signal.aborted){setReadError(message(e));if(denied(e))onDenied()}}
   finally{if(!ctrl.signal.aborted)setLoading(false)}
  }
  void load();return()=>ctrl.abort();
 },[path,tab,page,kind,epoch,unavailable,chunksUnavailable,doc.can_manage,doc.chunk_count,doc.index_revision,doc.index_status]);
 function selectTab(next:Tab){if(next===tab)return;setTab(next);setPage(0);setSections([]);setChunks([]);setTotal(0);setVersions([]);setGrants([]);setError("");setInfo("");setReadError("");setVersionFile(null);setShareEmail("");setLoading(true)}
 const disabled=busy||working;
 async function act(fn:(signal:AbortSignal)=>Promise<void>){
  const ctrl=life.current;if(!ctrl||disabled)return;
  setWorking(true);setError("");setInfo("");
  try{await fn(ctrl.signal)}catch(e){if(!ctrl.signal.aborted){setError(message(e));if(e instanceof ApiError&&[401,403].includes(e.status))onDenied()}}finally{if(!ctrl.signal.aborted)setWorking(false)}
 }
 async function mutate(suffix:string,init:RequestInit,success:string,signal:AbortSignal){
  const result=await api<{status?:string}>(path+suffix,{...init,signal});
  if(signal.aborted)return;
  setInfo(result.status==="failed"?"Request recorded but processing could not be queued. Check status and retry.":success);
  setEpoch(v=>v+1);await onChanged();
 }
 function download(){void act(async signal=>{
  const response=await apiFetch(path+"/download",{signal});
  if(!response.ok){if([401,403,404].includes(response.status))onDenied();throw new ApiError(response.status,"Original download unavailable ("+response.status+")")}
  if(!response.headers.get("content-type")?.startsWith("application/octet-stream"))throw new Error("Unexpected download content type");
  const blob=await response.blob();
  if(signal.aborted)return;
  if(blob.size!==doc.size_bytes||blob.size>10*1024*1024)throw new Error("Unexpected download size");
  const url=URL.createObjectURL(blob);
  try{const anchor=document.createElement("a");anchor.href=url;anchor.download=doc.filename;anchor.click();setInfo("Download requested.")}finally{setTimeout(()=>URL.revokeObjectURL(url),1000)}
 })}
 function submitVersion(e:FormEvent){e.preventDefault();if(!versionFile)return;const issue=fileIssue(versionFile);if(issue){setError(issue);return}void act(async signal=>{
  const body=new FormData();body.append("file",versionFile);
  const result=await api<{id:string;version:number;status:string}>(path+"/versions",{method:"POST",body,signal});
  if(signal.aborted)return;setVersionFile(null);await onChanged();if(!signal.aborted)onSelect(result.id);
 })}
 // Version labels are derived from the authorized response, not from library pagination.
 const latest=versions.reduce<Version|undefined>((best,v)=>!best||v.version>best.version?v:best,undefined);
 const versionEligible=doc.can_manage&&!loading&&!readError&&latest?.id===doc.id;
 return <div className="doc-detail">
  <div className="doc-detail-title"><span className="file-mark">{doc.format.toUpperCase()}</span><div><h3>{doc.filename}</h3><small>v{doc.version} · {doc.visibility} · {doc.can_manage?"Manage access":"Read only"}</small></div></div>
  <dl className="document-meta"><dt>File size</dt><dd>{formatSize(doc.size_bytes)}</dd><dt>Uploaded</dt><dd>{formatDate(doc.created_at)}</dd><dt>Department</dt><dd>{doc.department}</dd><dt>Processing stage</dt><dd>{stageOf(doc)}</dd><dt>Extracted sections</dt><dd>{doc.section_count}</dd><dt>Retrieval chunks</dt><dd>{doc.chunk_count}</dd><dt>Indexed vectors</dt><dd>{doc.index_count}</dd></dl>
  <div className="doc-pipeline" aria-label="Document processing states">{[["Parsing",doc.status,doc.error],["Chunking",doc.chunk_status,doc.chunk_error],["Vector index",doc.index_status,doc.index_error]].map(([label,status,issue])=><div key={label}><small>{label}</small><strong className={status==="failed"?"doc-failed":""}>{status}</strong>{issue&&<small role="alert">{issue}</small>}</div>)}</div>
  <div className="actions"><button className="secondary" disabled={disabled} onClick={download}>Download original</button><small>Exact version · attachment</small></div>
  <div className="doc-tabs" aria-label="Document inspection views">{tabs.filter(([id])=>(id!=="operations"||doc.can_manage)&&(id!=="pdf"||doc.format==="pdf")).map(([id,label])=><button key={id} className={tab===id?"active":"secondary"} aria-pressed={tab===id} disabled={disabled} onClick={()=>selectTab(id)}>{label}</button>)}</div>
  {error&&<p role="alert" className="error">{error}</p>}{info&&<p role="status" className="info">{info}</p>}
  {loading?<p role="status" className="muted">Loading {tab}…</p>:readError?<p role="alert" className="error">{readError} <button className="secondary" onClick={()=>setEpoch(v=>v+1)}>Retry read</button></p>:<>
  {tab==="pdf"&&<PdfPreview path={path} onDenied={onDenied}/>}
  {tab==="sections"&&(unavailable?<p className="muted">Source sections become available after successful parsing.</p>:<>
   <p className="muted">Parsed source preview · v{doc.version}. Original layout may differ.</p>
   {!sections.length&&<p className="muted">No extracted sections on this page.</p>}
   <div className="doc-content">{sections.map(s=><article key={s.position}><small>{s.locator} · Section {s.position+1}</small><p>{s.content}</p></article>)}</div>
   <Pagination page={page} total={doc.section_count} change={n=>{setSections([]);setChunks([]);setLoading(true);setPage(n)}}/>
  </>)}
  {tab==="chunks"&&<><label>Chunk kind<select value={kind} onChange={e=>{setChunks([]);setKind(e.target.value);setPage(0)}}><option value="child">Retrieval</option><option value="parent">Parent</option></select></label>
   <TechnicalDetails title="Indexing configuration" fields={[["Chunking strategy",doc.chunk_strategy||"Not reported"],["Embedding model",doc.index_model||"No index model reported"],["Index revision",doc.index_revision||"Not reported"]]}/>
   {chunksUnavailable?<p className="muted">Chunks become available when chunking is ready.</p>:<>{!chunks.length&&<p className="muted">No chunks available for this selection.</p>}<div className="doc-content">{chunks.map(c=><article key={c.id}><small>Chunk {c.position+1} · {c.token_count} lexical tokens{c.model_token_count!=null&&" · "+c.model_token_count+" model tokens"} · {c.provenance.sources.map(s=>s.locator).join(", ")}</small><p>{c.content}</p>{c.parent_id&&<TechnicalDetails title="Parent reference" fields={[["Parent chunk ID",c.parent_id]]}/>}</article>)}</div><Pagination page={page} total={total} change={n=>{setSections([]);setChunks([]);setLoading(true);setPage(n)}}/></>}
  </>}
  {tab==="versions"&&<><h3>Version history</h3><p className="muted">Accessible versions of this document family. Select a version to inspect its own immutable source.</p>
   <div className="doc-version-list">{[...versions].sort((a,b)=>b.version-a.version).map(v=><button key={v.id} className={"doc-version "+(v.id===doc.id?"selected":"secondary")} disabled={disabled||v.id===doc.id} onClick={()=>onSelect(v.id)}><span className="file-mark">v{v.version}</span><span><strong>{v.filename}</strong><small>{formatDate(v.created_at)} · {v.status}{v.id===latest?.id?" · Latest accessible":""}</small></span><small>{v.id===doc.id?"Viewing":"Inspect →"}</small></button>)}</div>
   {!versions.length&&<p className="muted">No accessible versions reported.</p>}
   {doc.can_manage&&<form className="doc-action-form" onSubmit={submitVersion}><label>Upload new version<input type="file" accept={fileAccept} disabled={!versionEligible||disabled} onChange={e=>{const f=e.target.files?.[0];const issue=f?fileIssue(f):"";setError(issue);setVersionFile(issue?null:f??null);if(issue)e.target.value=""}}/></label><button disabled={!versionEligible||disabled||!versionFile}>New version</button>{!versionEligible&&<small>Open the latest accessible version to add a revision. The server validates the actual latest version.</small>}</form>}
  </>}
  {tab==="access"&&<><h3>Document access</h3><p>{doc.visibility==="private"?"Private — owner and explicitly granted organization members.":"Organization — accessible to organization members."}</p>
   {!doc.can_manage?<p className="muted">You have read access. Only the document owner can manage explicit grants.</p>:<>
    <h3>Explicit grants on this version</h3><p className="muted">Grant and revoke operations apply to the document family, including existing versions. Organization visibility is not removed by revoking an explicit grant.</p>
    {!grants.length&&<p className="muted">No explicit grants recorded.</p>}
    <div className="doc-grants">{grants.map(g=><div key={g.user_id}><span>{g.email}</span><button className="secondary" disabled={disabled} onClick={()=>{if(window.confirm("Revoke explicit access for "+g.email+" across this document family?"))void act(signal=>mutate("/grants/"+encodeURIComponent(g.user_id),{method:"DELETE"},"Explicit access revoked.",signal))}}>Revoke</button></div>)}</div>
    {doc.visibility==="private"&&<form className="doc-action-form" onSubmit={e=>{e.preventDefault();void act(async signal=>{await mutate("/grants",json({email:shareEmail}),"Access granted.",signal);if(!signal.aborted)setShareEmail("")})}}><label>Member email<input type="email" required value={shareEmail} disabled={disabled} onChange={e=>setShareEmail(e.target.value)}/></label><button disabled={disabled||!shareEmail}>Grant access</button></form>}
   </>}
  </>}
  {tab==="operations"&&doc.can_manage&&<><h3>Processing operations</h3><p className="muted">Rebuild operations affect the selected version only.</p>
   <div className="actions">{doc.status==="failed"&&<button disabled={disabled} onClick={()=>void act(signal=>mutate("/retry",{method:"POST"},"Retry requested.",signal))}>Retry</button>}
   <button className="secondary" disabled={disabled||chunksUnavailable||["embedding","indexing"].includes(doc.index_status)} onClick={()=>void act(signal=>mutate("/index/rebuild",{method:"POST"},"Vector indexing queued.",signal))}>Rebuild vector index</button></div>
   <form className="doc-action-form" onSubmit={e=>{e.preventDefault();void act(signal=>mutate("/chunks/rebuild",json({strategy,max_tokens:Number(chunkSize),overlap:32}),"Re-chunking queued.",signal))}}><label>Strategy<select value={strategy} onChange={e=>setStrategy(e.target.value)}>{["structural","fixed","recursive","table","parent_child","semantic"].map(v=><option key={v}>{v}</option>)}</select></label><label>Lexical token budget<select value={chunkSize} onChange={e=>setChunkSize(e.target.value)}>{["128","256","512","1024"].map(v=><option key={v}>{v}</option>)}</select></label><button disabled={disabled||unavailable||doc.chunk_status==="chunking"}>Re-chunk</button></form>
   <div className="doc-danger"><h3>Delete this version</h3><p className="muted">Removes this document version and its associated extracted content. This cannot be undone.</p><button className="secondary" disabled={disabled||doc.status==="processing"} onClick={()=>{if(window.confirm("Delete "+doc.filename+" v"+doc.version+"?"))void act(async signal=>{await api(path,{method:"DELETE",signal});if(!signal.aborted){onClose();await onChanged()}})}}>Delete</button></div>
  </>}
  </>}
 </div>
}
function Pagination({page,total,change}:{page:number;total:number;change:(page:number)=>void}){
 return <div className="doc-page"><small>{total?Math.min(page*50+1,total):0}–{Math.min((page+1)*50,total)} of {total}</small><div className="actions"><button className="secondary" disabled={page===0} onClick={()=>change(page-1)}>Previous</button><button className="secondary" disabled={(page+1)*50>=total} onClick={()=>change(page+1)}>Next</button></div></div>
}
