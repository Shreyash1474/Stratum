"use client";
import {TechnicalDetails} from "./ui/technical-details";
import {apiFetch} from "./ui/api";
import {useEffect,useRef,useState} from "react";
import {checkpoint,actionSnapshot,type Tool,type Checkpoint} from "./ui/workflow-approval-data";
import {checkTableRange,ROW_LIMIT,COLUMN_LIMIT} from "./ui/business-range-data";
import {defaultValueColumn} from "./ui/ml-inspection-data";
import {ReportExports} from "./reports";

type Doc={id:string;filename:string;format:string;status:string;version:number};
type Column={name:string;original:string;missing:number;kinds:Record<string,number>};
type Source={workbook:string;sheet:string;locator:string;version:number;document_id:string;sha256:string};
type Input={column:string;cell:string;raw:string;value:string;period?:string};
type Point={label:string;value:string;inputs:Input[];denominator_inputs:Input[];numerator?:string;denominator?:string};
type Result={source:Source;calculation_id:string;formula:string;unit:string;currency:string|null;reporting_periods:string[];selected_rows:number;excluded_rows:number;results:Point[];shared_denominator_inputs:Input[];warnings:string[];limitations:string[];chart:{title:string;x_label:string;y_label:string;points:{label:string;value:string}[]}};
const operations=["sum","mean","median","min","max","count","supplier_expenditure","department_expenditure","cost_distribution","percentage_change","quarter_over_quarter","year_over_year","gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"];
const pair=["gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"];
const growth=["percentage_change","quarter_over_quarter","year_over_year"];
async function req(path:string,body?:unknown,signal?:AbortSignal){
 const r=await apiFetch(""+path,{cache:"no-store",signal,...(body!==undefined?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{})});
 const j=await r.json();if(!r.ok)throw new Error(typeof j.detail==="string"?j.detail:"Request failed");return j;
}
export function BusinessStudio({docs,onInspectExecution,onOpenSource}:{docs:Doc[];onOpenSource?:(id:string)=>void;onInspectExecution?:(id:string)=>void}){
 const [doc,setDoc]=useState(""),[sheet,setSheet]=useState(""),[sheets,setSheets]=useState<{name:string;rows:number;columns:number}[]>([]);
 const [range,setRange]=useState([1,5,1,6]),[columns,setColumns]=useState<Column[]>([]),[duplicates,setDuplicates]=useState<number[]>([]);
 const [operation,setOperation]=useState("sum"),[unit,setUnit]=useState("money"),[value,setValue]=useState(""),[comparison,setComparison]=useState(""),[group,setGroup]=useState(""),[period,setPeriod]=useState(""),[current,setCurrent]=useState(""),[previous,setPrevious]=useState(""),[currencyColumn,setCurrencyColumn]=useState(""),[currency,setCurrency]=useState(""),[filterColumn,setFilterColumn]=useState(""),[filterValue,setFilterValue]=useState("");
 const [saveReport,setSaveReport]=useState(false),[reportId,setReportId]=useState(""),[reportError,setReportError]=useState("");
 const [result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const [receipt,setReceipt]=useState<Checkpoint|null>(null),[review,setReview]=useState<{tool:Tool;report:boolean;source:string}|null>(null),[phase,setPhase]=useState("");
 const decision=useRef<((choice:boolean|null)=>void)|null>(null),life=useRef<AbortController|null>(null),actionBusy=useRef(false),reviewPanel=useRef<HTMLElement>(null);
 useEffect(()=>{const ctrl=new AbortController();life.current=ctrl;return()=>{ctrl.abort();decision.current?.(null);decision.current=null;life.current=null}},[]);
 useEffect(()=>{if(review)reviewPanel.current?.scrollIntoView({block:"start"})},[review]);
 function decide(choice:boolean){const resolve=decision.current;if(!resolve)return;decision.current=null;setReview(null);resolve(choice)}
 const selected=docs.find(d=>d.id===doc);
 const rangeArgs=()=>({document_id:doc,sheet:selected?.format==="xlsx"?sheet:null,start_row:range[0],end_row:range[1],start_column:range[2],end_column:range[3]});
 const selectedSheet=selected?sheets.find(s=>s.name===sheet):undefined;
 const rangeCheck=checkTableRange(range,selectedSheet);
 async function act(fn:()=>Promise<void>){if(actionBusy.current)return;actionBusy.current=true;setBusy(true);setError("");setReceipt(null);setPhase("");try{await fn()}catch(e){if(!life.current?.signal.aborted&&life.current)setError(e instanceof Error?e.message:"Request failed")}finally{actionBusy.current=false;setBusy(false)}}
 async function run(tool:Tool,requiresApproval:boolean){
  const signal=life.current?.signal;
  if(!signal||signal.aborted)throw new Error("Workflow closed");
  const report=tool.name==="financial_analysis"&&saveReport;
  const suffix=report?"?save_report=true":"";
  if(!requiresApproval){const r=await req("/agent/execute"+suffix,{route:"tool",tool},signal);if(report){setReportId(r.report_id??"");setReportError(r.report_error??"")}return r.result}
  const action=actionSnapshot(tool);
  setPhase("Creating checkpoint");
  const job=checkpoint(await req("/agent/executions",{tool:action,require_approval:true},signal),action.name,null,"awaiting_approval","awaiting_approval");
  if(signal.aborted)throw new Error("Workflow closed");
  setReceipt(job);setPhase("Awaiting your decision");
  const choice=await new Promise<boolean|null>(resolve=>{decision.current=resolve;setReview({tool:action,report,source:selected?selected.filename+" · v"+selected.version:job.tool_name})});
  if(choice===null||signal.aborted)throw new Error("Workflow closed; inspect the checkpoint in Agent workflows.");
  setPhase(choice?"Submitting approval":"Submitting rejection");
  try{
   const next=checkpoint(await req("/agent/executions/"+job.id+(choice?"/approve":"/reject"),action,signal),action.name,job.id,choice?"ready":"rejected",choice?"approved":"rejected");
   if(signal.aborted)throw new Error("Workflow closed");
   setReceipt(next);
   if(!choice){setPhase("Rejection recorded");return null}
   setPhase("Resume requested");
   const response=await req("/agent/executions/"+job.id+"/resume"+suffix,action,signal);
   if(signal.aborted)throw new Error("Workflow closed");
   const complete=checkpoint(response.checkpoint,action.name,job.id,"completed","approved");
   setReceipt(complete);setPhase("Completion recorded");
   if(response.replayed||!response.result)throw new Error("Execution already recorded; result body is not retained. Inspect its checkpoint.");
   if(report){setReportId(response.result.report_id??"");setReportError(response.result.report_error??"")}
   return response.result.result;
  }catch(e){if(!signal.aborted)setPhase("Last recorded checkpoint · refresh in Agent workflows");throw e}
 }
 function clearTable(){setColumns([]);setDuplicates([]);setResult(null);setValue("");setComparison("");setGroup("");setPeriod("");setCurrencyColumn("");setFilterColumn("")}
 function selectDoc(id:string){
  setDoc(id);setSheets([]);setSheet("");clearTable();if(!id)return;
  void act(async()=>{const inv=await run({name:"workbook_inventory",arguments:{document_id:id}},false);
    setSheets(inv.sheets);const first=inv.sheets[0];if(first){setSheet(first.name);setRange([1,Math.min(first.rows,10),1,Math.min(first.columns,10)])}
  })
 }
 function doInspect(){if(busy||rangeCheck.message)return;clearTable();void act(async()=>{const data=await run({name:"table_inspect",arguments:rangeArgs()},rangeCheck.requiresApproval);if(!data)return;setColumns(data.columns);setDuplicates(data.duplicate_rows);setValue(defaultValueColumn(data.columns))})}
 function calculate(){
  if(busy||rangeCheck.message||!columns.length)return;
  setReportId("");setReportError("");setResult(null);void act(async()=>{
   const arguments_={...rangeArgs(),operation,unit,value_column:value,comparison_column:pair.includes(operation)?comparison||null:null,group_by:growth.includes(operation)?null:group||null,period_column:period||null,current_period:growth.includes(operation)?current.trim():null,previous_period:growth.includes(operation)?previous.trim():null,currency_column:unit==="money"?currencyColumn||null:null,currency:unit==="money"?currency||null:null,filters:filterColumn?[{column:filterColumn,operator:"eq",values:[filterValue]}]:[]};
   setResult(await run({name:"financial_analysis",arguments:arguments_},rangeCheck.requiresApproval));
  })
 }
 function choose(label:string,val:string,change:(v:string)=>void,optional=true){return <label>{label}<select value={val} onChange={e=>{change(e.target.value);setResult(null)}} disabled={busy}>{optional&&<option value="">None</option>}{columns.map(c=><option key={c.name} value={c.name}>{c.original} ({c.name})</option>)}</select></label>}
 const points=result?.chart.points??[];const magnitudes=points.map(p=>Number(p.value));const maximum=Math.max(0,...magnitudes.map(Math.abs));const plot=Number.isFinite(maximum)&&maximum>0;
 return <section className="panel"><h1>Financial analysis</h1><p className="muted">Select an exact source table and calculation. Formulas are evaluated by deterministic code, not the LLM.</p>
 {error&&<p role="alert" className="error">{error}</p>}
 <label>Workbook or CSV<select value={doc} disabled={busy} onChange={e=>selectDoc(e.target.value)}><option value="">Select a document</option>{docs.filter(d=>d.status==="ready"&&["csv","xlsx"].includes(d.format)).map(d=><option key={d.id} value={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 {selected&&sheets.length>0&&<><label>Sheet<select disabled={busy} value={sheet} onChange={e=>{setSheet(e.target.value);clearTable();const s=sheets.find(x=>x.name===e.target.value);if(s)setRange([1,Math.min(s.rows,10),1,Math.min(s.columns,10)])}}>{sheets.map(s=><option key={s.name} value={s.name}>{s.name} ({s.rows} rows × {s.columns} columns)</option>)}</select></label>
 <div className="business-grid">{["Header row","Last row","First column (1=A)","Last column"].map((l,i)=><label key={l}>{l}<input disabled={busy} type="number" min={1} step={1} max={i<2?Math.min(ROW_LIMIT,selectedSheet?.rows??0):Math.min(COLUMN_LIMIT,selectedSheet?.columns??0)} value={range[i]} onChange={e=>{setRange(r=>r.map((v,j)=>i===j?Number(e.target.value):v));clearTable()}}/></label>)}</div>
 <button disabled={busy||!!rangeCheck.message} onClick={doInspect}>Inspect table</button>{rangeCheck.message?<p role="status" className="error">{rangeCheck.message}</p>:<p className="muted">{rangeCheck.cells} cells selected · 500 maximum · approval above 100 cells</p>}</>}
 {columns.length>0&&<><h2>Detected columns</h2><div className="business-table"><table><thead><tr><th>Column</th><th>Types</th><th>Missing</th></tr></thead><tbody>{columns.map(c=><tr key={c.name}><td>{c.original} ({c.name})</td><td>{Object.entries(c.kinds).map(([k,v])=>k+": "+v).join(", ")}</td><td>{c.missing}</td></tr>)}</tbody></table></div>
 {duplicates.length>0&&<p role="alert">Duplicate rows: {duplicates.join(", ")}. Correct the source before calculating.</p>}
 <h2>Calculation</h2><div className="business-grid">
 <label>Operation<select disabled={busy} value={operation} onChange={e=>{setOperation(e.target.value);setResult(null)}}>{operations.map(op=><option key={op}>{op}</option>)}</select></label>
 <label>Input unit<select disabled={busy} value={unit} onChange={e=>{setUnit(e.target.value);setResult(null)}}>{["money","number","percent"].map(u=><option key={u}>{u}</option>)}</select></label>
 {choose("Value column",value,setValue,false)}{pair.includes(operation)&&choose("Comparison column",comparison,setComparison)}
 {!growth.includes(operation)&&choose("Group by",group,setGroup)}
 {choose("Reporting period column",period,setPeriod)}
 {growth.includes(operation)&&<><label>Previous period<input disabled={busy} value={previous} onChange={e=>{setPrevious(e.target.value);setResult(null)}} placeholder="2026-Q2"/></label><label>Current period<input disabled={busy} value={current} onChange={e=>{setCurrent(e.target.value);setResult(null)}} placeholder="2026-Q3"/></label></>}
 {unit==="money"&&<>{choose("Currency column",currencyColumn,setCurrencyColumn)}<label>Declared ISO currency (if not in table)<input disabled={busy} maxLength={3} value={currency} onChange={e=>{setCurrency(e.target.value.toUpperCase());setResult(null)}} placeholder="INR"/></label></>}
 {choose("Optional exact filter column",filterColumn,setFilterColumn)}{filterColumn&&<label>Filter value<input disabled={busy} value={filterValue} onChange={e=>{setFilterValue(e.target.value);setResult(null)}}/></label>}
 </div><label><input type="checkbox" disabled={busy} checked={saveReport} onChange={e=>setSaveReport(e.target.checked)}/> Save a private business report (30 days)</label>{growth.includes(operation)&&(!period||!previous.trim()||!current.trim()||previous.trim()===current.trim())&&<p className="muted">Enter two different reporting periods and select the reporting period column.</p>}<button disabled={busy||!!rangeCheck.message||!value||duplicates.length>0||(growth.includes(operation)&&(!period||!previous.trim()||!current.trim()||previous.trim()===current.trim()))} onClick={calculate}>Calculate</button></>}
 {result&&selected?.status==="ready"&&result.source.document_id===selected.id&&result.source.version===selected.version&&<section><h2>Calculated result</h2>{reportId&&<ReportExports id={reportId} numeric/>}{reportError&&<p role="alert">Calculation completed; report not saved: {reportError}</p>}<p>{result.formula}</p><p className="muted">{result.source.workbook} · v{result.source.version} · {result.source.locator} · {result.selected_rows} selected rows</p><div className="actions">{onOpenSource&&<button className="secondary" onClick={()=>onOpenSource(result.source.document_id)}>Open source version</button>}<small>{result.excluded_rows} excluded rows</small></div>
 <h3>{result.chart.title} ({result.chart.y_label})</h3><div aria-label={result.chart.title} className="business-chart">{points.map((p,i)=><div className="business-bar-row" key={p.label}><span>{p.label}</span><div className="business-bar-axis"><div className="business-bar" style={{left:plot&&magnitudes[i]<0?50-50*Math.abs(magnitudes[i])/maximum+"%":"50%",width:plot?50*Math.abs(magnitudes[i])/maximum+"%":"0%"}}/></div><strong>{p.value} {result.unit}</strong></div>)}</div><small className="muted">Bars share a zero baseline; labels retain exact decimal results.</small>
 {result.results.map(p=><details key={p.label}><summary>{p.label}: {p.value} {result.unit} · inspect inputs</summary><div className="business-table"><table><thead><tr><th>Field</th><th>Cell</th><th>Raw</th><th>Numeric</th><th>Period</th></tr></thead><tbody>{[...p.inputs,...p.denominator_inputs].map((x,i)=><tr key={i}><td>{x.column}</td><td>{x.cell}</td><td>{x.raw}</td><td>{x.value}</td><td>{x.period??"—"}</td></tr>)}</tbody></table></div></details>)}
 {result.shared_denominator_inputs.length>0&&<details><summary>Shared denominator cells</summary>{result.shared_denominator_inputs.map((x,i)=><p key={i}>{x.cell} · {x.value}</p>)}</details>}
 {[...result.warnings,...result.limitations].map((w,i)=><p className="muted" key={i}>{w}</p>)}<TechnicalDetails title="Calculation reference" fields={[["Calculation ID",result.calculation_id]]}/></section>}
 {receipt&&<section ref={reviewPanel} aria-label="Action checkpoint" className="wo-trace action-checkpoint"><div className="wo-section-head"><div><h2>{review?"Review tool action":"Execution checkpoint"}</h2><p className="muted">{phase}</p></div><span className="wo-mono">{receipt.status.replaceAll("_"," ")}</span></div><div className="wo-checkpoint"><div><small>Tool</small><strong>{receipt.tool_name.replaceAll("_"," ")}</strong></div><div><small>Approval state</small><strong>{receipt.approval_state.replaceAll("_"," ")}</strong></div><div><small>Attempts</small><strong>{receipt.attempts}</strong></div></div><p className="muted">Execution ID: <code>{receipt.id}</code> · expires {new Date(receipt.expires_at).toLocaleString()}</p>
 {review?<><p><strong>{review.source}</strong> · Read-only tool{review.report?" · Save private report requested":""}</p><p className="muted">Review the exact structured action before approving. Approval and resume are bound to this action. Leaving this page discards the action; the server checkpoint may remain until cancelled or expired.</p><pre className="action-payload">{JSON.stringify(review.tool,null,2)}</pre><div className="actions"><button type="button" className="secondary" onClick={()=>decide(false)}>Reject action</button><button type="button" onClick={()=>decide(true)}>Approve and execute</button></div></>:<><p className="muted">This is the last server checkpoint received, not a live progress estimate.</p>{onInspectExecution&&<button type="button" className="secondary" disabled={busy} onClick={()=>onInspectExecution(receipt.id)}>Inspect execution</button>}</>}
 </section>}
 {busy&&!review&&<p role="status">{phase||"Working…"}</p>}</section>
}
