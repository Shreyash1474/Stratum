"use client";
import {Metadata,TechnicalDetails,modelLabel} from "./ui/technical-details";
import {apiFetch} from "./ui/api";
import {scoreHistogram,reviewCounts} from "./ui/ml-inspection-data";
import {useEffect,useState} from "react";
type Doc={id:string;filename:string;version:number;status:string;format:string};
type Metrics={precision:number;recall:number;f1:number;average_precision:number;roc_auc:number;false_positive_rate:number;score_ms_per_transaction:number;transactions_per_second:number};
type Model={version:string;algorithm:string;artifact:string;artifact_bytes:number;sha256:string;thresholds:Record<string,number>;validation:Metrics;test:Metrics};
type Registry={anomaly:{active_model:string;selected:string;dataset_version:string;feature_version:string;registered_at:string;models:Record<string,Model>;splits:Record<string,{rows:number;positives:number;first:string;last:string}>;columns:string[];maximum_rows:number;limitations:string[]};classification:{model_version:string;selected:string;dataset_version:string;models:Record<string,{test:{accuracy:number;macro_f1:number}}>}};
type Transaction={row:number;transaction:Record<string,string>;score:number;flagged:boolean;features:Record<string,number>;baseline:Record<string,number|string>;rules:string[];source_locator:string;review_status:string};
type Result={model_id:string;model_version:string;threshold:number;review_level:string;total:number;warmup:number;scored:number;flagged:number;results:Transaction[];limitations:string[];can_review:boolean;source:{document_id:string;title:string;version:number;sha256:string}};
const statuses=["pending_review","reviewed","expected_variation","requires_investigation","resolved"];
const label=(s:string)=>s.replaceAll("_"," ");
const fixed=(n:number)=>n.toFixed(4);
async function req(path:string,body?:unknown,method="POST"){
 const r=await apiFetch("/ml"+path,{cache:"no-store",...(body!==undefined?{method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{})});
 const j=await r.json();if(!r.ok)throw new Error(typeof j.detail==="string"?j.detail:"Request failed");return j;
}
export function AnomalyStudio({docs,onOpenSource}:{docs:Doc[];onOpenSource?:(id:string)=>void}){
 const [registry,setRegistry]=useState<Registry|null>(null),[id,setId]=useState(""),[model,setModel]=useState(""),[level,setLevel]=useState("default"),[result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const [dept,setDept]=useState(""),[supplier,setSupplier]=useState(""),[onlyFlagged,setOnlyFlagged]=useState(true),[page,setPage]=useState(0),[reviewFilter,setReviewFilter]=useState("");
 const doc=docs.find(d=>d.id===id&&d.status==="ready");
 useEffect(()=>{let active=true;req("/models").then((r:Registry)=>{if(active){setRegistry(r);setModel(r.anomaly.active_model)}}).catch((e:unknown)=>{if(active)setError(e instanceof Error?e.message:"Registry unavailable")});return()=>{active=false}},[]);
 useEffect(()=>{setResult(null);setDept("");setSupplier("");setReviewFilter("");setPage(0)},[id,model,level,doc?.id]);
 async function execute(){
  setBusy(true);setError("");setResult(null);
  try{setResult(await req("/anomalies",{document_id:id,model,review_level:level}))}catch(e){setError(e instanceof Error?e.message:"Analysis failed")}finally{setBusy(false)}
 }
 async function review(row:Transaction,status:string){
  if(!result)return;
  setBusy(true);setError("");
  try{const r=await req("/anomalies/review",{document_id:id,model:result.model_id,review_level:result.review_level,model_version:result.model_version,source_row:row.row,status},"PUT");
   setResult(old=>old?{...old,results:old.results.map(x=>x.row===r.row?{...x,review_status:r.status}:x)}:old)
  }catch(e){setError(e instanceof Error?e.message:"Review failed")}finally{setBusy(false)}
 }
 const visible=doc&&result?.source.document_id===doc.id&&result.source.version===doc.version?result:null;
 const sorted=(visible?.results??[]).filter(r=>(!onlyFlagged||r.flagged)&&(!reviewFilter||(r.flagged&&r.review_status===reviewFilter))&&(!dept||r.transaction.department===dept)&&(!supplier||r.transaction.supplier===supplier)).sort((a,b)=>b.score-a.score||a.row-b.row);
 const categories=(key:string)=>Array.from(new Set((visible?.results??[]).map(r=>r.transaction[key]))).sort();
 const bins=scoreHistogram(visible?.results.map(r=>r.score)??[]);
 const reviewSummary=reviewCounts(visible?.results??[]);
 const currentPage=Math.min(page,Math.max(0,Math.ceil(sorted.length/15)-1));
 return <section className="panel"><h1>Financial anomaly investigation</h1>
 <p className="muted">Flags identify transactions for review, not fraud. Scores are not probabilities. Models were trained and evaluated on synthetic data.</p>
 {error&&<p role="alert" className="error">{error}</p>}
 {registry&&<><label>Authorized transaction CSV<select disabled={busy} value={id} onChange={e=>setId(e.target.value)}><option value="">Select a ready CSV</option>{docs.filter(d=>d.status==="ready"&&d.format==="csv").map(d=><option value={d.id} key={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 <details><summary>Required CSV schema and scope</summary><p style={{overflowWrap:"anywhere"}}>{registry.anomaly.columns.join(", ")}</p><p>31–{registry.anomaly.maximum_rows} chronological INR transactions; first 30 are history. Explicit positive per-transaction budget. No label column.</p></details>
 <div className="business-grid"><label>Model<select disabled={busy} value={model} onChange={e=>setModel(e.target.value)}>{Object.keys(registry.anomaly.models).map(n=><option key={n} value={n}>{modelLabel(n)}{n===registry.anomaly.active_model?" (active)":""}</option>)}</select></label>
 <label>Review threshold<select value={level} disabled={busy} onChange={e=>setLevel(e.target.value)}>{["more","default","fewer"].map(l=><option key={l}>{l}</option>)}</select></label></div>
 <button disabled={busy||!doc||!model} onClick={execute}>Analyze transactions</button>
 {busy&&<p role="status">Working locally…</p>}
 <details><summary>Model registry and held-out evaluation</summary><p>{registry.anomaly.dataset_version} · {registry.anomaly.feature_version} · Synthetic only</p><p>Registered {registry.anomaly.registered_at} · selected by validation: {label(registry.anomaly.selected)}</p>
 <div className="business-table"><table><thead><tr><th>Model</th><th>Validation F1</th><th>Test precision</th><th>Recall</th><th>F1</th><th>AP</th><th>ROC-AUC</th><th>FPR</th></tr></thead><tbody>{Object.entries(registry.anomaly.models).map(([k,m])=><tr key={k}><td>{modelLabel(k)}</td>{[m.validation.f1,m.test.precision,m.test.recall,m.test.f1,m.test.average_precision,m.test.roc_auc,m.test.false_positive_rate].map((v,i)=><td key={i}>{fixed(v)}</td>)}</tr>)}</tbody></table></div>
 {Object.entries(registry.anomaly.models).map(([n,m])=><details key={n}><summary>{modelLabel(n)} · artifact and score latency</summary><p style={{overflowWrap:"anywhere"}}>{m.version} · {m.artifact_bytes} bytes · SHA-256 {m.sha256}</p><p>Batch scoring: {fixed(m.test.score_ms_per_transaction)} ms/transaction</p></details>)}
 <TechnicalDetails title="Related classifier metadata" fields={[["Classifier",modelLabel(registry.classification.selected)],["Model artifact",registry.classification.model_version],["Dataset",registry.classification.dataset_version]]}/></details></>}
 {visible&&<><h2>Analysis result</h2><div className="stats"><div className="panel"><small>Transactions</small><strong>{visible.total}</strong></div><div className="panel"><small>Scored</small><strong>{visible.scored}</strong></div><div className="panel"><small>Flagged</small><strong>{visible.flagged}</strong></div><div className="panel"><small>History only</small><strong>{visible.warmup}</strong></div></div>
 <Metadata fields={[["Source",<>{visible.source.title} · v{visible.source.version}</>],["Detection model",modelLabel(visible.model_id)],["Score threshold",fixed(visible.threshold)]]}/>
 <TechnicalDetails title="Analysis technical details" fields={[["Model artifact",visible.model_version]]}/>
 {onOpenSource&&<button className="secondary" disabled={busy} onClick={()=>onOpenSource(visible.source.document_id)}>Open source version</button>}<h3>Review queue · returned flagged rows</h3><div className="inspection-counts">{reviewSummary.map(x=><button key={x.status} className="secondary" aria-pressed={reviewFilter===x.status} onClick={()=>{setReviewFilter(old=>old===x.status?"":x.status);setPage(0)}}><small>{label(x.status)}</small><strong>{x.count}</strong></button>)}</div>{!reviewSummary.length&&<p>No flagged rows returned.</p>}<h3>Score distribution (returned scored transactions)</h3>{!bins.length&&<p>No finite score distribution available.</p>}<div className="business-chart">{bins.map((b,i)=><div className="business-bar-row" key={i}><span>{fixed(b.start)}{b.start!==b.end&&"–"+fixed(b.end)}</span><div style={{height:12,background:"var(--accent,var(--chart))",width:(100*b.count/Math.max(1,...bins.map(x=>x.count)))+"%"}}/><strong>{b.count}</strong></div>)}</div>
 <div className="business-grid"><label>Department<select value={dept} onChange={e=>{setDept(e.target.value);setPage(0)}}><option value="">All</option>{categories("department").map(v=><option key={v}>{v}</option>)}</select></label><label>Supplier<select value={supplier} onChange={e=>{setSupplier(e.target.value);setPage(0)}}><option value="">All</option>{categories("supplier").map(v=><option key={v}>{v}</option>)}</select></label></div>
 <label>Review status<select value={reviewFilter} onChange={e=>{setReviewFilter(e.target.value);setPage(0)}}><option value="">All review statuses</option>{reviewSummary.map(x=><option key={x.status} value={x.status}>{label(x.status)}</option>)}{reviewFilter&&!reviewSummary.some(x=>x.status===reviewFilter)&&<option value={reviewFilter}>{label(reviewFilter)} (0)</option>}</select></label><label><input style={{width:"auto"}} type="checkbox" checked={onlyFlagged} onChange={e=>{setOnlyFlagged(e.target.checked);setPage(0)}}/> Flagged only</label><p>{sorted.length} matching transactions</p>
 {sorted.slice(currentPage*15,currentPage*15+15).map(r=><details key={r.row}><summary>{r.transaction.transaction_id} · {r.transaction.department} · INR {r.transaction.amount} · score {fixed(r.score)} · {label(r.review_status)}</summary>
 <p>{r.transaction.transaction_date} · {r.transaction.supplier} · {r.source_locator}</p>
 <p>Recorded flag: {r.flagged?"Flagged":"Not flagged"} · score minus threshold: {fixed(r.score-visible.threshold)} (score units, not probability).</p><p>Supplier reference: INR {Number(r.baseline.supplier_median).toFixed(2)} ({r.baseline.supplier_reference}; {r.baseline.supplier_history_count} prior supplier transactions). Department reference: INR {Number(r.baseline.department_median).toFixed(2)} ({r.baseline.department_reference}).</p>
 <p>Rules: {r.rules.length?r.rules.map(label).join("; "):"None; statistical/model score may still flag this row."}</p>
 <details><summary>Original values and computed features</summary><div className="business-table"><table><tbody>{Object.entries(r.transaction).map(([k,v])=><tr key={k}><td>{label(k)}</td><td>{v}</td></tr>)}{Object.entries(r.features).map(([k,v])=><tr key={k}><td>{label(k)}</td><td>{fixed(v)}</td></tr>)}</tbody></table></div></details>
 {visible.can_review&&r.flagged&&<label>Review status<select disabled={busy} value={r.review_status} onChange={e=>review(r,e.target.value)}>{statuses.map(s=><option key={s} value={s}>{label(s)}</option>)}</select></label>}</details>)}
 <div className="actions"><button disabled={currentPage===0} onClick={()=>setPage(currentPage-1)}>Previous</button><button disabled={(currentPage+1)*15>=sorted.length} onClick={()=>setPage(currentPage+1)}>Next</button></div>
 {visible.limitations.length>0&&<TechnicalDetails title="Methodology and limitations"><ul>{visible.limitations.map((l,i)=><li key={i}>{l}</li>)}</ul></TechnicalDetails>}</>}
 </section>
}
