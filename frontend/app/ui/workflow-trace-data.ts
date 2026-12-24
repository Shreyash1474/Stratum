// Only persisted node-entry timing; never infer missing nodes or execution durations.
export type Trace={route:string;nodes:{node:string;elapsed_ms:number}[];graph_steps:number;tool_calls:number;budgets:Record<string,number>};
export const NAMES:Record<string,string>={authorize:"Authorize membership",validate_tool:"Validate tool action",execute_tool:"Execute tool",finalize:"Finalize execution"};
const LIMITS=["max_steps","max_tool_calls","max_seconds","concurrent_requests_per_process"];
export function recorded(trace:unknown):trace is Trace{
 if(!trace||typeof trace!=="object")return false;
 const t=trace as Trace;
 return t.route==="tool"&&Array.isArray(t.nodes)&&t.nodes.length===4&&t.nodes.every((n,i)=>n&&n.node===Object.keys(NAMES)[i]&&Number.isFinite(n.elapsed_ms)&&n.elapsed_ms>=0&&(!i||n.elapsed_ms>=t.nodes[i-1].elapsed_ms))&&t.graph_steps===4&&t.tool_calls===1&&!!t.budgets&&typeof t.budgets==="object"&&LIMITS.every(k=>Number.isFinite(t.budgets[k])&&t.budgets[k]>0);
}
export function entryGap(trace:Trace,index:number):number|null{
 return index>0&&index<trace.nodes.length?trace.nodes[index].elapsed_ms-trace.nodes[index-1].elapsed_ms:null;
}
export function entryPercent(trace:Trace,index:number):number{
 const end=trace.nodes[trace.nodes.length-1].elapsed_ms;
 return end>0&&index>=0&&index<trace.nodes.length?trace.nodes[index].elapsed_ms/end*100:0;
}
export function limits(trace:Trace){return LIMITS.map(k=>[k,trace.budgets[k]] as const)}
