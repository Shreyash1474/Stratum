"use client";
import {apiFetch} from "./ui/api";
import {useEffect,useState} from "react";
type ReportRow={report_id:string;report_type:string;title:string;analysis_execution_id:string;generated_at:string};
type Report=ReportRow&{executive_summary:string;request_description:string;findings:string[];limitations:string[];items_requiring_review:string[];citations:{document_id?:string;title?:string;document_title?:string;locator:string;version:number;quote?:string}[];numerical_calculations:unknown};
async function request(path:string,init?:RequestInit){
 const r=await apiFetch("/reports"+path,{cache:"no-store",...init});
 if(!r.ok){const j=await r.json().catch(()=>null);throw new Error(typeof j?.detail==="string"?j.detail:"Report unavailable")}
 return r.json();
}
export function ReportExports({id,numeric=false}:{id:string;numeric?:boolean}){
 const [error,setError]=useState(""),[busy,setBusy]=useState(false);
 async function download(fmt:string){
  setError("");setBusy(true);try{
   const r=await apiFetch("/reports/"+encodeURIComponent(id)+"/export/"+fmt,{cache:"no-store"});
   if(!r.ok)throw new Error("Export unavailable. Check current source permissions or report expiry.");
   const url=URL.createObjectURL(await r.blob());const a=document.createElement("a");a.href=url;a.download="stratum-report-"+id+"."+fmt;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(e){setError(e instanceof Error?e.message:"Export failed")}finally{setBusy(false)}
 }
 return <div><div className="actions">{["json","md",...(numeric?["csv"]:[])].map(fmt=><button key={fmt} type="button" className="secondary" disabled={busy} onClick={()=>download(fmt)}>Download {fmt.toUpperCase()}</button>)}</div>{error&&<p role="alert" className="error">{error}</p>}</div>
}
export function ReportsStudio({onOpenSource}:{onOpenSource?:(id:string)=>void}){
 const [rows,setRows]=useState<ReportRow[]>([]),[selected,setSelected]=useState<Report|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function refresh(){setRows(await request(""))}
 useEffect(()=>{let active=true;request("").then(r=>{if(active)setRows(r)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[]);
 async function act(fn:()=>Promise<void>){setBusy(true);setError("");try{await fn()}catch(e){setSelected(null);setError(e instanceof Error?e.message:"Report unavailable")}finally{setBusy(false)}}
 return <section className="panel"><h1>Business reports</h1><p className="muted">Saved server-generated reports are private to your account and expire after 30 days. Export rechecks every source.</p><button className="secondary" disabled={busy} onClick={()=>act(async()=>{setSelected(null);await refresh()})}>Refresh reports</button>
 {error&&<p role="alert" className="error">{error}</p>}
 {!rows.length&&<p>No accessible saved reports. Save a financial calculation, contract comparison or cited assistant answer first.</p>}
 {rows.map(r=><div className="actions" key={r.report_id}><button className="secondary" disabled={busy} onClick={()=>act(async()=>{setSelected(await request("/"+r.report_id))})}>{r.title} · {new Date(r.generated_at).toLocaleString()}</button><button className="secondary" disabled={busy} onClick={()=>{if(window.confirm("Delete this saved report?"))void act(async()=>{await request("/"+r.report_id,{method:"DELETE"});setSelected(null);await refresh()})}}>Delete</button></div>)}
 {selected&&<section><h2>{selected.title}</h2><ReportExports key={selected.report_id} id={selected.report_id} numeric={!!selected.numerical_calculations}/><h3>Executive summary</h3><p>{selected.executive_summary}</p><h3>Findings</h3><ul>{selected.findings.map((f,i)=><li key={i}>{f}</li>)}</ul><h3>Evidence</h3>{selected.citations.map((c,i)=><details key={i}><summary>{c.title??c.document_title} · v{c.version} · {c.locator}</summary><p>{c.quote??"Original source reference; exact calculation inputs are in the structured export."}</p>{onOpenSource&&c.document_id&&Number.isInteger(c.version)&&c.version>0&&<button className="secondary" onClick={()=>onOpenSource(c.document_id!)}>Open source version</button>}</details>)}<h3>Review and limitations</h3>{[...selected.items_requiring_review,...selected.limitations].map((l,i)=><p className="muted" key={i}>{l}</p>)}<small>Analysis ID: {selected.analysis_execution_id}</small></section>}
 </section>
}
