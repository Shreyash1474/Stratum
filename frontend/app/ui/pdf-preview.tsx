"use client";
import {useEffect,useRef,useState} from "react";
import {apiFetch,ApiError} from "./api";
export function PdfPreview({path,onDenied}:{path:string;onDenied:()=>void}){
 const [page,setPage]=useState(1),[attempt,setAttempt]=useState(0),[result,setResult]=useState<{page:number;url:string;pages:number}|null>(null),[error,setError]=useState("");
 const denied=useRef(onDenied);denied.current=onDenied;
 useEffect(()=>{
  const ctrl=new AbortController();let url="";
  setResult(null);setError("");
  async function load(){
   try{
    const r=await apiFetch(path+"/pdf-preview?page="+page,{signal:ctrl.signal});
    if(!r.ok){const data=await r.json().catch(()=>null);throw new ApiError(r.status,typeof data?.detail==="string"?data.detail:"PDF preview unavailable")}
    const pages=Number(r.headers.get("X-Stratum-PDF-Pages"));
    if(r.headers.get("content-type")!=="image/png"||!Number.isInteger(pages)||pages<page)throw new Error("Invalid preview response");
    const blob=await r.blob();if(blob.size>8*1024*1024)throw new Error("Preview exceeds size limit");
    if(ctrl.signal.aborted)return;
    url=URL.createObjectURL(blob);setResult({page,url,pages});
   }catch(e){if(!ctrl.signal.aborted){if(e instanceof ApiError&&[401,403,404].includes(e.status))denied.current();setError(e instanceof Error?e.message:"Preview unavailable")}}
  }
  void load();return()=>{ctrl.abort();if(url)URL.revokeObjectURL(url)};
 },[path,page,attempt]);
 const current=result?.page===page?result:null;
 return <section className="pdf-page-preview"><p className="muted">Original PDF layout · rasterized page · exact document version</p>
 {error?<p role="alert" className="error">{error} <button className="secondary" onClick={()=>setAttempt(v=>v+1)}>Retry preview</button></p>:!current?<p role="status">Rendering page {page}…</p>:<><img src={current.url} alt={"PDF page "+page}/><small>Page {page} of {current.pages}{current.pages>500?" · Preview limited to first 500 pages":""}</small></>}
 <div className="actions"><button className="secondary" disabled={page===1} onClick={()=>setPage(p=>p-1)}>Previous page</button><button className="secondary" disabled={!current||page>=Math.min(500,current.pages)} onClick={()=>setPage(p=>p+1)}>Next page</button></div></section>
}
