"use client";
import {TechnicalDetails} from "./ui/technical-details";
import {apiFetch} from "./ui/api";
import {useEffect,useState} from "react";
type Doc={id:string;filename:string;status:string;version:number;can_manage:boolean};
type Entity={id:string;entity_type:string;original_text:string;normalized_value:string;locator:string;section_position:number;start_offset:number;end_offset:number;model_identifier:string;extraction_method:string;review_status:string;document_version:number;extracted_at:string};
type Result={status:string;truncated?:boolean;total:number;items:Entity[]};
type Model={model:string;rules:string;types:string[]};
async function request(path:string,init?:RequestInit){
 const r=await apiFetch("/entities"+path,{cache:"no-store",...init});
 if(!r.ok){const j=await r.json().catch(()=>null);throw new Error(typeof j?.detail==="string"?j.detail:"Entity extraction unavailable")}
 return r.json();
}
const label=(s:string)=>s.replaceAll("_"," ");
export function EntityStudio({docs,onOpenSource}:{docs:Doc[];onOpenSource?:(id:string)=>void}){
 const [id,setId]=useState(""),[meta,setMeta]=useState<Model|null>(null),[result,setResult]=useState<Result|null>(null),[kind,setKind]=useState(""),[q,setQ]=useState(""),[page,setPage]=useState(0),[error,setError]=useState(""),[busy,setBusy]=useState(false),[revision,setRevision]=useState(0);
 const document=docs.find(d=>d.id===id&&d.status==="ready");
 useEffect(()=>{let active=true;request("/model").then(m=>{if(active)setMeta(m)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[]);
 useEffect(()=>{let active=true;setResult(null);setError("");if(!document)return;
  const query=new URLSearchParams({q,limit:"50",offset:String(page*50)});if(kind)query.set("entity_type",kind);
  let timer:ReturnType<typeof setTimeout>;
  const refresh=async()=>{try{const r=await request("/"+id+"?"+query);if(active){setResult(r);if(r.status==="pending")timer=setTimeout(refresh,2000)}}catch(e){if(active)setError(e instanceof Error?e.message:"Entity extraction unavailable")}};
  refresh();return()=>{active=false;clearTimeout(timer)};
 },[id,document?.id,kind,q,page,revision]);
 async function act(entity?:Entity,status?:string){
  setBusy(true);setError("");try{await request("/"+id+(entity?"/"+entity.id+"/review":"/extract"),entity?{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({status})}:{method:"POST"});setRevision(v=>v+1)}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}
 }
 return <section className="panel"><h1>Entity intelligence</h1><p className="muted">Local named entity recognition with source-aware business extraction.</p>
 {error&&<p className="error" role="alert">{error}</p>}
 {meta&&<TechnicalDetails title="Extraction configuration" fields={[["NLP model",meta.model],["Extraction rules",meta.rules]]}/>}
 <label>Document<select value={id} disabled={busy} onChange={e=>{setId(e.target.value);setPage(0)}}><option value="">Select a ready document</option>{docs.filter(d=>d.status==="ready").map(d=><option value={d.id} key={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 {document&&<><div className="actions">{onOpenSource&&<button disabled={busy} className="secondary" onClick={()=>onOpenSource(document.id)}>Open source version</button>}<p>Status: {label(result?.status||"loading")}</p>{document.can_manage&&<button disabled={busy||result?.status==="pending"} onClick={()=>act()}>Run extraction</button>}</div>
 {result?.truncated&&<p className="muted">Extraction is partial because the source exceeded a processing limit.</p>}
 <div className="actions"><label>Entity type<select value={kind} onChange={e=>{setKind(e.target.value);setPage(0)}}><option value="">All entity types</option>{meta?.types.map(t=><option key={t} value={t}>{label(t)}</option>)}</select></label><label>Search entity<input value={q} maxLength={100} onChange={e=>{setQ(e.target.value);setPage(0)}}/></label></div>
 {result?.status==="ready"&&<><p>{result.total} matching occurrences</p><div style={{overflowX:"auto"}}><table><thead><tr><th>Type</th><th>Original / normalized</th><th>Source</th><th>Extraction method</th><th>Review</th></tr></thead><tbody>{result.items.map(e=><tr key={e.id}><td>{label(e.entity_type)}</td><td style={{overflowWrap:"anywhere",maxWidth:"360px"}}>{e.original_text}<br/><small>{e.normalized_value}</small></td><td>{e.locator}<br/><small>v{e.document_version} · chars {e.start_offset}–{e.end_offset}</small></td><td>{label(e.extraction_method)}<TechnicalDetails title="Model identifier" fields={[["Model",e.model_identifier]]}/></td><td>{e.review_status}{document.can_manage&&<div className="actions"><button className="secondary" disabled={busy} onClick={()=>act(e,"confirmed")}>Confirm</button><button className="secondary" disabled={busy} onClick={()=>act(e,"rejected")}>Reject</button></div>}</td></tr>)}</tbody></table></div><div className="actions"><button disabled={page===0} onClick={()=>setPage(p=>p-1)}>Previous</button><button disabled={(page+1)*50>=result.total} onClick={()=>setPage(p=>p+1)}>Next</button></div></>}
 </>}
 <p className="muted">Extracted entities are candidates for review; names are not merged across documents.</p><TechnicalDetails title="Extraction methodology">Offsets refer to the parsed section, not raw file bytes.</TechnicalDetails></section>
}
