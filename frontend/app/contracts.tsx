"use client";
import {TechnicalDetails} from "./ui/technical-details";
import {apiFetch} from "./ui/api";
import {useState} from "react";
import {statusCounts} from "./ui/ml-inspection-data";
import {ReportExports} from "./reports";
type Doc={id:string;filename:string;format:string;status:string;version:number};
type Source={document_id:string;title:string;locator:string;version:number;sha256:string};
type Evidence={source:Source;quote:string;value:string;method:string;line:number};
type Cell={status:string;evidence:Evidence[]};
type Result={report_id?:string;report_error?:string;execution_id:string;generated_at:string;mode:string;documents:{source:Source;sections_scanned:number}[];comparison:{field:string;status:string;cells:Cell[]}[];model_status:string;model_usage:{provider:string;model:string;model_version:string}|null;limitations:string[]};
export function ContractStudio({docs,onOpenSource}:{docs:Doc[];onOpenSource?:(id:string)=>void}){
 const [saveReport,setSaveReport]=useState(false);
 const [mode,setMode]=useState("contract"),[ids,setIds]=useState(["",""]),[useModel,setUseModel]=useState(false),[consent,setConsent]=useState(false);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[result,setResult]=useState<Result|null>(null),[showMissing,setShowMissing]=useState(false),[assessment,setAssessment]=useState("");
 const available=docs.filter(d=>d.status==="ready"&&["txt","md","html","pdf","docx"].includes(d.format));
 const chosen=ids.filter(Boolean);
 const valid=chosen.length>=(mode==="policy"?2:1)&&new Set(chosen).size===chosen.length&&chosen.every(id=>available.some(d=>d.id===id));
 const stale=result?.documents.some(d=>!available.some(x=>x.id===d.source.document_id&&x.version===d.source.version));
 const label=(s:string)=>s.replaceAll("_"," ");
 async function analyze(){
  setBusy(true);setError("");setResult(null);setAssessment("");
  try{
   const r=await apiFetch("/business/clauses"+(saveReport?"?save_report=true":""),{method:"POST",headers:{"Content-Type":"application/json"},cache:"no-store",body:JSON.stringify({mode,document_ids:chosen,use_model:useModel,allow_external:useModel&&consent})});
   const j=await r.json();if(!r.ok)throw new Error(j.detail==="consent_required"?"Hosted analysis requires organization policy permission, explicit consent and organization-visible documents.":typeof j.detail==="string"?j.detail:"Analysis failed");
   setResult(j);
  }catch(e){setError(e instanceof Error?e.message:"Analysis failed")}finally{setBusy(false)}
 }
 return <section className="panel">
  <h1>Contract and policy intelligence</h1>
  <p className="muted">Compare explicitly selected document versions with source excerpts. This is not legal advice or a compliance certification.</p>
  <label>Workflow<select disabled={busy} value={mode} onChange={e=>{setMode(e.target.value);setIds(["",""]);setResult(null)}}><option value="contract">Contract extraction and comparison</option><option value="policy">Policy requirement comparison</option></select></label>
  {ids.map((id,i)=><label key={i}>{mode==="policy"?(i===0?"Policy":"Contract"):"Contract "+(i+1)}<select disabled={busy} value={id} onChange={e=>{setIds(old=>old.map((v,k)=>i===k?e.target.value:v));setResult(null)}}><option value="">Select document</option>{available.filter(d=>d.id===id||!ids.includes(d.id)).map(d=><option key={d.id} value={d.id}>{d.filename} · v{d.version}</option>)}</select></label>)}
  {mode==="contract"&&ids.length<4&&<button className="secondary" disabled={busy} onClick={()=>setIds(old=>[...old,""])}>Add comparison document</button>}
  <label><input type="checkbox" checked={useModel} disabled={busy} onChange={e=>{setUseModel(e.target.checked);setConsent(false);setResult(null)}}/> Optional model-assisted candidate classification</label>
  {useModel&&<label><input type="checkbox" checked={consent} disabled={busy} onChange={e=>setConsent(e.target.checked)}/> Permit hosted classification of selected organization-visible source excerpts (fictional demonstration documents only)</label>}
  <label><input type="checkbox" checked={saveReport} disabled={busy} onChange={e=>setSaveReport(e.target.checked)}/> Save a private business report (30 days)</label>
  <button disabled={busy||!valid} onClick={analyze}>Analyze documents</button>
  {busy&&<p role="status">Analyzing authorized sources…</p>}{error&&<p role="alert" className="error">{error}</p>}
  {stale&&<p role="alert">Source access or version changed. Run analysis again.</p>}
  {result&&!stale&&<section><h2>Evidence comparison</h2>{result.report_id&&<ReportExports id={result.report_id}/>} {result.report_error&&<p role="alert">Analysis completed; report not saved: {result.report_error}</p>}
   <p className="muted">{result.model_status.replaceAll("_"," ")} {result.model_usage&&" · "+result.model_usage.provider+" / "+result.model_usage.model}</p>
   <div className="inspection-counts">{statusCounts(result.comparison).map(x=><button key={x.status} className="secondary" aria-pressed={assessment===x.status} onClick={()=>{setAssessment(old=>old===x.status?"":x.status);setShowMissing(true)}}><small>{label(x.status)}</small><strong>{x.count}</strong></button>)}</div><label>Field assessment<select value={assessment} onChange={e=>{setAssessment(e.target.value);if(e.target.value)setShowMissing(true)}}><option value="">All assessments</option>{statusCounts(result.comparison).map(x=><option key={x.status} value={x.status}>{label(x.status)}</option>)}</select></label><label><input type="checkbox" checked={showMissing} onChange={e=>setShowMissing(e.target.checked)}/> Show fields without evidence</label>
   <div className="business-table"><table><thead><tr><th>Field</th><th>Assessment</th>{result.documents.map(d=><th key={d.source.document_id}>{d.source.title} · v{d.source.version}<small> · {d.sections_scanned} sections</small></th>)}</tr></thead><tbody>
   {result.comparison.filter(row=>(!assessment||row.status===assessment)&&(showMissing||row.cells.some(c=>c.evidence.length>0))).map(row=><tr key={row.field}><th>{label(row.field)}</th><td>{label(row.status)}</td>{row.cells.map((cell,i)=><td key={i}><small>{label(cell.status)}</small>{cell.evidence.map((e,j)=><details key={j}><summary>{e.value}</summary><p>{e.quote}</p><small>{e.source.title} · v{e.source.version} · {e.source.locator} · line {e.line} · {label(e.method)}</small>{onOpenSource&&available.some(d=>d.id===e.source.document_id&&d.version===e.source.version)&&<button className="secondary" onClick={()=>onOpenSource(e.source.document_id)}>Open source version</button>}</details>)}</td>)}</tr>)}
   </tbody></table></div>
   {result.limitations.map(l=><p key={l} className="muted">{l}</p>)}<TechnicalDetails title="Analysis reference" fields={[["Analysis ID",result.execution_id],["Model artifact",result.model_usage?.model_version]]}/>
  </section>}
 </section>
}
