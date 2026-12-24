"use client";
import {apiFetch} from "./ui/api";
import {useEffect,useState} from "react";
type Doc={id:string;filename:string;version:number;status:string};
type Policy={rules:string;model:string;types:string[];custom_labels:string[];external_policy:string;maximum_characters:number};
type Representation={document_id:string;version:number;selected_types:string[];counts:Record<string,number>;sections:{position:number;content:string;detections:Record<string,number>}[];limitations:string};
const label=(s:string)=>s.replaceAll("_"," ");
async function request(path:string,init?:RequestInit){
 const r=await apiFetch("/privacy"+path,{cache:"no-store",...init});
 if(!r.ok){const j=await r.json().catch(()=>null);throw new Error(typeof j?.detail==="string"?j.detail:"Privacy request failed")}
 return r;
}
export function PrivacyStudio({docs}:{docs:Doc[]}){
 const [policy,setPolicy]=useState<Policy|null>(null),[id,setId]=useState(""),[types,setTypes]=useState<string[]>([]),[result,setResult]=useState<Representation|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const selected=docs.find(d=>d.id===id&&d.status==="ready");
 useEffect(()=>{let active=true;request("/policy").then(r=>r.json()).then((p:Policy)=>{if(active){setPolicy(p);setTypes(p.types)}}).catch((e:unknown)=>{if(active)setError(e instanceof Error?e.message:"Privacy unavailable")});return()=>{active=false}},[]);
 useEffect(()=>{setResult(null);setError("")},[id,selected?.id,types]);
 async function run(exportFile:boolean){
  setBusy(true);setError("");if(!exportFile)setResult(null);
  try{
   const r=await request("/"+id+(exportFile?"/export":"/preview"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({types})});
   if(exportFile){const url=URL.createObjectURL(await r.blob());const a=document.createElement("a");a.href=url;a.download="stratum-redacted-"+id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
   else setResult(await r.json());
  }catch(e){setError(e instanceof Error?e.message:"Privacy request failed")}finally{setBusy(false)}
 }
 return <section className="panel"><h1>Privacy and data protection</h1>
 <p className="muted">Local detection and masked copies of authorized parsed text. Original documents are unchanged.</p>
 {error&&<p className="error" role="alert">{error}</p>}
 {policy&&<><p>Hosted inference policy: block on detected sensitive data or scan failure.</p><p className="muted">{policy.model} · {policy.rules} · Maximum {policy.maximum_characters.toLocaleString()} characters per document</p></>}
 <label>Document<select disabled={busy} value={id} onChange={e=>setId(e.target.value)}><option value="">Select a ready document</option>{docs.filter(d=>d.status==="ready").map(d=><option key={d.id} value={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 <fieldset disabled={busy} style={{minWidth:0,border:"1px solid var(--border)"}}><legend>Detection types for this copy</legend><div className="actions" style={{flexWrap:"wrap"}}>{policy?.types.map(t=><label key={t} style={{display:"flex",alignItems:"center",gap:"8px"}}><input style={{width:"auto"}} type="checkbox" checked={types.includes(t)} onChange={e=>{const checked=e.target.checked;setTypes(old=>checked?[...old,t]:old.filter(x=>x!==t))}}/>{label(t)}</label>)}</div></fieldset>
 {policy&&<p className="muted">Configured custom labels: {policy.custom_labels.join(", ")||"None"}. These choices do not weaken the hosted inference policy.</p>}
 <div className="actions"><button disabled={busy||!selected||!types.length} onClick={()=>run(false)}>Generate masked preview</button><button className="secondary" disabled={busy||!selected||!types.length||!result} onClick={()=>run(true)}>Download redacted JSON</button></div>
 <p className="muted">Not anonymization: undetected or unselected data may remain. Review before sharing.</p>
 {selected&&result?.document_id===selected.id&&<><h2>Masked preview · v{result.version}</h2><p>{Object.values(result.counts).reduce((a,b)=>a+b,0)} detected occurrences across {result.sections.length} sections</p><div className="actions" style={{flexWrap:"wrap"}}>{Object.entries(result.counts).map(([k,n])=><span key={k}>{label(k)}: {n}</span>)}</div>{result.sections.map(s=><article key={s.position}><small>Parsed section {s.position+1}</small><p style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{s.content}</p></article>)}</>}
 </section>
}
