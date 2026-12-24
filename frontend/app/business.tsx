"use client";
import {apiFetch} from "./ui/api";
import {useState} from "react";
import {ReportExports} from "./reports";

type Doc={id:string;filename:string;format:string;status:string;version:number};
type Column={name:string;original:string;missing:number;kinds:Record<string,number>};
type Source={workbook:string;sheet:string;locator:string;version:number;document_id:string;sha256:string};
type Input={column:string;cell:string;raw:string;value:string;period?:string};
type Point={label:string;value:string;inputs:Input[];denominator_inputs:Input[];numerator?:string;denominator?:string};
type Result={source:Source;calculation_id:string;formula:string;unit:string;currency:string|null;reporting_periods:string[];selected_rows:number;excluded_rows:number;results:Point[];shared_denominator_inputs:Input[];warnings:string[];limitations:string[];chart:{title:string;x_label:string;y_label:string;points:{label:string;value:string}[]}};
type Tool={name:string;arguments:Record<string,unknown>};
const operations=["sum","mean","median","min","max","count","supplier_expenditure","department_expenditure","cost_distribution","percentage_change","quarter_over_quarter","year_over_year","gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"];
const pair=["gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"];
const growth=["percentage_change","quarter_over_quarter","year_over_year"];
async function req(path:string,body?:unknown){
 const r=await apiFetch(""+path,{cache:"no-store",...(body!==undefined?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{})});
 const j=await r.json();if(!r.ok)throw new Error(typeof j.detail==="string"?j.detail:"Request failed");return j;
}
export function BusinessStudio({docs}:{docs:Doc[]}){
 const [doc,setDoc]=useState(""),[sheet,setSheet]=useState(""),[sheets,setSheets]=useState<{name:string;rows:number;columns:number}[]>([]);
 const [range,setRange]=useState([1,5,1,6]),[columns,setColumns]=useState<Column[]>([]),[duplicates,setDuplicates]=useState<number[]>([]);
 const [operation,setOperation]=useState("sum"),[unit,setUnit]=useState("money"),[value,setValue]=useState(""),[comparison,setComparison]=useState(""),[group,setGroup]=useState(""),[period,setPeriod]=useState(""),[current,setCurrent]=useState(""),[previous,setPrevious]=useState(""),[currencyColumn,setCurrencyColumn]=useState(""),[currency,setCurrency]=useState(""),[filterColumn,setFilterColumn]=useState(""),[filterValue,setFilterValue]=useState("");
 const [saveReport,setSaveReport]=useState(false),[reportId,setReportId]=useState(""),[reportError,setReportError]=useState("");
 const [result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const selected=docs.find(d=>d.id===doc);
 const rangeArgs=()=>({document_id:doc,sheet:selected?.format==="xlsx"?sheet:null,start_row:range[0],end_row:range[1],start_column:range[2],end_column:range[3]});
 const cells=()=>Math.max(0,range[1]-range[0]+1)*Math.max(0,range[3]-range[2]+1);
 async function act(fn:()=>Promise<void>){setBusy(true);setError("");try{await fn()}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}
 async function run(tool:Tool,requiresApproval:boolean){
  const report=tool.name==="financial_analysis"&&saveReport;
  const suffix=report?"?save_report=true":"";
  if(!requiresApproval){const r=await req("/agent/execute"+suffix,{route:"tool",tool});if(report){setReportId(r.report_id??"");setReportError(r.report_error??"")}return r.result}
  const job=await req("/agent/executions",{tool,require_approval:true});
  if(!window.confirm("Approve this read-only action?\n"+JSON.stringify(tool,null,2))){
   await req("/agent/executions/"+job.id+"/reject",tool);throw new Error("Action rejected.");
  }
  await req("/agent/executions/"+job.id+"/approve",tool);
  const response=await req("/agent/executions/"+job.id+"/resume"+suffix,tool);
  if(report){setReportId(response.result.report_id??"");setReportError(response.result.report_error??"")}
  return response.result.result;
 }
 function clearTable(){setColumns([]);setDuplicates([]);setResult(null);setValue("");setComparison("");setGroup("");setPeriod("");setCurrencyColumn("");setFilterColumn("")}
 function selectDoc(id:string){
  setDoc(id);setSheets([]);setSheet("");clearTable();if(!id)return;
  void act(async()=>{const inv=await run({name:"workbook_inventory",arguments:{document_id:id}},false);
    setSheets(inv.sheets);const first=inv.sheets[0];if(first){setSheet(first.name);setRange([1,Math.min(first.rows,10),1,Math.min(first.columns,10)])}
  })
 }
 function doInspect(){clearTable();void act(async()=>{const data=await run({name:"table_inspect",arguments:rangeArgs()},cells()>100);setColumns(data.columns);setDuplicates(data.duplicate_rows);setValue(data.columns[0]?.name??"")})}
 function calculate(){
  setReportId("");setReportError("");setResult(null);void act(async()=>{
   const arguments_={...rangeArgs(),operation,unit,value_column:value,comparison_column:pair.includes(operation)?comparison||null:null,group_by:growth.includes(operation)?null:group||null,period_column:period||null,current_period:growth.includes(operation)?current.trim():null,previous_period:growth.includes(operation)?previous.trim():null,currency_column:unit==="money"?currencyColumn||null:null,currency:unit==="money"?currency||null:null,filters:filterColumn?[{column:filterColumn,operator:"eq",values:[filterValue]}]:[]};
   setResult(await run({name:"financial_analysis",arguments:arguments_},cells()>100));
  })
 }
 function choose(label:string,val:string,change:(v:string)=>void,optional=true){return <label>{label}<select value={val} onChange={e=>{change(e.target.value);setResult(null)}} disabled={busy}>{optional&&<option value="">None</option>}{columns.map(c=><option key={c.name} value={c.name}>{c.original} ({c.name})</option>)}</select></label>}
 const points=result?.chart.points??[];const magnitudes=points.map(p=>Number(p.value));const maximum=Math.max(0,...magnitudes.map(Math.abs));const plot=Number.isFinite(maximum)&&maximum>0;
 return <section className="panel"><h1>Financial analysis</h1><p className="muted">Select an exact source table and calculation. Formulas are evaluated by deterministic code, not the LLM.</p>
 {error&&<p role="alert" className="error">{error}</p>}
 <label>Workbook or CSV<select value={doc} disabled={busy} onChange={e=>selectDoc(e.target.value)}><option value="">Select a document</option>{docs.filter(d=>d.status==="ready"&&["csv","xlsx"].includes(d.format)).map(d=><option key={d.id} value={d.id}>{d.filename} · v{d.version}</option>)}</select></label>
 {selected&&sheets.length>0&&<><label>Sheet<select disabled={busy} value={sheet} onChange={e=>{setSheet(e.target.value);clearTable();const s=sheets.find(x=>x.name===e.target.value);if(s)setRange([1,Math.min(s.rows,10),1,Math.min(s.columns,10)])}}>{sheets.map(s=><option key={s.name} value={s.name}>{s.name} ({s.rows} rows × {s.columns} columns)</option>)}</select></label>
 <div className="business-grid">{["Header row","Last row","First column (1=A)","Last column"].map((l,i)=><label key={l}>{l}<input disabled={busy} type="number" min={1} max={i<2?4000:150} value={range[i]} onChange={e=>{setRange(r=>r.map((v,j)=>i===j?Number(e.target.value):v));clearTable()}}/></label>)}</div>
 <button disabled={busy||cells()<2||cells()>500} onClick={doInspect}>Inspect table</button><p className="muted">{cells()} cells selected · 500 maximum · approval above 100 cells</p></>}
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
 </div><label><input type="checkbox" disabled={busy} checked={saveReport} onChange={e=>setSaveReport(e.target.checked)}/> Save a private business report (30 days)</label>{growth.includes(operation)&&(!period||!previous.trim()||!current.trim()||previous.trim()===current.trim())&&<p className="muted">Enter two different reporting periods and select the reporting period column.</p>}<button disabled={busy||!value||duplicates.length>0||(growth.includes(operation)&&(!period||!previous.trim()||!current.trim()||previous.trim()===current.trim()))} onClick={calculate}>Calculate</button></>}
 {result&&selected&&<section><h2>Calculated result</h2>{reportId&&<ReportExports id={reportId} numeric/>}{reportError&&<p role="alert">Calculation completed; report not saved: {reportError}</p>}<p>{result.formula}</p><p className="muted">{result.source.workbook} · v{result.source.version} · {result.source.locator} · {result.selected_rows} selected rows</p>
 <h3>{result.chart.title} ({result.chart.y_label})</h3><div aria-label={result.chart.title} className="business-chart">{points.map((p,i)=><div className="business-bar-row" key={p.label}><span>{p.label}</span><div className="business-bar-axis"><div className="business-bar" style={{left:plot&&magnitudes[i]<0?50-50*Math.abs(magnitudes[i])/maximum+"%":"50%",width:plot?50*Math.abs(magnitudes[i])/maximum+"%":"0%"}}/></div><strong>{p.value} {result.unit}</strong></div>)}</div><small className="muted">Bars share a zero baseline; labels retain exact decimal results.</small>
 {result.results.map(p=><details key={p.label}><summary>{p.label}: {p.value} {result.unit} · inspect inputs</summary><div className="business-table"><table><thead><tr><th>Field</th><th>Cell</th><th>Raw</th><th>Numeric</th><th>Period</th></tr></thead><tbody>{[...p.inputs,...p.denominator_inputs].map((x,i)=><tr key={i}><td>{x.column}</td><td>{x.cell}</td><td>{x.raw}</td><td>{x.value}</td><td>{x.period??"—"}</td></tr>)}</tbody></table></div></details>)}
 {result.shared_denominator_inputs.length>0&&<details><summary>Shared denominator cells</summary>{result.shared_denominator_inputs.map((x,i)=><p key={i}>{x.cell} · {x.value}</p>)}</details>}
 {[...result.warnings,...result.limitations].map((w,i)=><p className="muted" key={i}>{w}</p>)}<small>Calculation ID: {result.calculation_id}</small></section>}
 {busy&&<p role="status">Working…</p>}</section>
}
