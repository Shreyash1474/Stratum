"use client";
import {TechnicalDetails,modelLabel} from "./ui/technical-details";
import {apiFetch} from "./ui/api";
import {useEffect,useState} from "react";
type Doc={id:string;filename:string;status:string;version:number;can_manage:boolean};
type Result={status:string;predicted_category?:string;candidate_category?:string;effective_category?:string;manual_category?:string;review_status?:string;model_version?:string;predicted_at?:string;margin?:number;truncated?:boolean};
type Metrics={accuracy:number;macro_f1:number;macro_precision:number;macro_recall:number;weighted_f1:number;confusion_matrix:number[][]};
type Model={labels:string[];selected:string;model_version:string;threshold:number;split_counts:Record<string,number>;selective_test_coverage:number;selective_test_accuracy:number|null;models:Record<string,{validation:Metrics;test:Metrics;training_seconds:number;artifact_bytes:number;inference_ms_p50:number;inference_ms_p95:number}>};
async function request(path:string,init?:RequestInit){
 const r=await apiFetch("/classification"+path,{cache:"no-store",...init});
 if(!r.ok){const j=await r.json().catch(()=>null);throw new Error(typeof j?.detail==="string"?j.detail:"Classification unavailable")}
 return r.json();
}
const label=(s:string)=>s.replaceAll("_"," ");
export function ClassificationStudio({docs,onOpenSource}:{docs:Doc[];onOpenSource?:(id:string)=>void}){
 const [id,setId]=useState(""),[meta,setMeta]=useState<Model|null>(null),[result,setResult]=useState<Result|null>(null),[category,setCategory]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const doc=docs.find(d=>d.id===id&&d.status==="ready");
 useEffect(()=>{let active=true;request("/model").then(m=>{if(active)setMeta(m)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[]);
 useEffect(()=>{let active=true;setResult(null);setCategory("");setError("");if(!doc)return;
  const refresh=()=>request("/"+id).then(r=>{if(active){setResult(r);setCategory(c=>c||r.manual_category||r.predicted_category||"")}}).catch(e=>{if(active){setResult(null);setError(e.message)}});
  refresh();const timer=setInterval(refresh,2500);return()=>{active=false;clearInterval(timer)};
 },[id,doc?.id]);
 async function act(review:boolean){
  setBusy(true);setError("");try{await request("/"+id+(review?"/review":"/classify"),review?{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({category})}:{method:"POST"});setResult(await request("/"+id))}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}
 }
 return <section className="panel"><h1>Document classification</h1><p className="muted">Local supervised learning from extracted text. Categories are suggestions, never access permissions.</p>
 {error&&<p className="error" role="alert">{error}</p>}
 <label>Document<select value={id} disabled={busy} onChange={e=>setId(e.target.value)}><option value="">Select a ready document</option>{docs.filter(d=>d.status==="ready").map(d=><option key={d.id} value={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 {doc&&result&&<article><h2>Prediction</h2>{onOpenSource&&<button className="secondary" disabled={busy} onClick={()=>onOpenSource(doc.id)}>Open source version</button>}<p>Status: {label(result.status)} · {result.review_status}</p><p>Predicted: {label(result.predicted_category||"not available")} · Effective: <strong>{label(result.effective_category||"not available")}</strong></p>{result.candidate_category&&<p>Candidate: {label(result.candidate_category)} · decision margin {result.margin?.toFixed(3)} (not probability)</p>}{result.truncated&&<p>Input exceeded the text budget; review required.</p>}{(result.model_version||result.predicted_at)&&<TechnicalDetails title="Prediction technical details" fields={[["Model artifact",result.model_version],["Prediction recorded",result.predicted_at]]}/>}
 {doc.can_manage&&<><button className="secondary" disabled={busy||result.status==="pending"} onClick={()=>act(false)}>Run classification</button><label>Manual category<select value={category} onChange={e=>setCategory(e.target.value)}><option value="">Select category</option>{meta?.labels.map(v=><option key={v} value={v}>{label(v)}</option>)}</select></label><button disabled={busy||!category||result.status==="not_classified"} onClick={()=>act(true)}>Save review</button></>}</article>}
 {meta&&<><h2>Model evaluation</h2><p>Selected model: <strong>{modelLabel(meta.selected)}</strong></p><TechnicalDetails title="Classifier artifact" fields={[["Model artifact",meta.model_version],["Validation margin threshold",meta.threshold]]}/><p>Synthetic grouped holdout only: {meta.split_counts.train} training, {meta.split_counts.validation} validation, {meta.split_counts.test} test documents. Not a measure of real-world accuracy.</p><div style={{overflowX:"auto"}}><table><thead><tr><th>Model</th><th>Validation macro F1</th><th>Test accuracy</th><th>Test macro F1</th><th>Test p95 ms</th><th>Artifact bytes</th></tr></thead><tbody>{Object.entries(meta.models).map(([n,m])=><tr key={n}><td>{modelLabel(n)} {n===meta.selected?"(selected)":""}</td><td>{m.validation.macro_f1.toFixed(3)}</td><td>{m.test.accuracy.toFixed(3)}</td><td>{m.test.macro_f1.toFixed(3)}</td><td>{m.inference_ms_p95.toFixed(2)}</td><td>{m.artifact_bytes}</td></tr>)}</tbody></table></div><p>Accepted holdout coverage: {(100*meta.selective_test_coverage).toFixed(1)}%; accepted accuracy: {meta.selective_test_accuracy===null?"none":(100*meta.selective_test_accuracy).toFixed(1)+"%"}. Margin threshold chosen on validation.</p><details><summary>Selected model confusion matrix (actual rows, predicted columns)</summary><div style={{overflowX:"auto"}}><table><thead><tr><th>Actual / predicted</th>{meta.labels.map(v=><th key={v}>{label(v)}</th>)}</tr></thead><tbody>{meta.models[meta.selected].test.confusion_matrix.map((r,i)=><tr key={i}><th>{label(meta.labels[i])}</th>{r.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div></details></>}
 </section>
}
