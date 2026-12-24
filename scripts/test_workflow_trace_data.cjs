// Run in Node using the frontend's installed TypeScript compiler; no API or browser.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const frontend=process.env.STRATUM_FRONTEND_DIR||path.resolve(__dirname,"../frontend");
const ts=require(path.join(frontend,"node_modules/typescript"));
const source=fs.readFileSync(path.join(frontend,"app/ui/workflow-trace-data.ts"),"utf8");
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const moduleExports={};
vm.runInNewContext(compiled,{exports:moduleExports});
const {recorded,entryGap,entryPercent,limits}=moduleExports;
const trace={route:"tool",nodes:["authorize","validate_tool","execute_tool","finalize"].map((node,i)=>({node,elapsed_ms:[1,4,14,100][i]})),graph_steps:4,tool_calls:1,budgets:{max_steps:20,max_tool_calls:1,max_seconds:90,concurrent_requests_per_process:2,unexpected:999}};
assert.equal(recorded(trace),true);
assert.equal(entryGap(trace,0),null);
assert.equal(entryGap(trace,2),10);
assert.equal(entryPercent(trace,3),100);
assert.ok(Math.abs(entryPercent(trace,2)-14)<1e-9);
assert.equal(limits(trace).length,4);
assert.equal(recorded(null),false);
assert.equal(recorded({...trace,route:"knowledge"}),false);
assert.equal(recorded({...trace,graph_steps:5}),false);
assert.equal(recorded({...trace,tool_calls:2}),false);
assert.equal(recorded({...trace,budgets:{}}),false);
assert.equal(recorded({...trace,nodes:[...trace.nodes].reverse()}),false);
assert.equal(recorded({...trace,nodes:trace.nodes.slice(0,3)}),false);
for(const invalid of [NaN,Infinity,-1,0]){
 const x=structuredClone(trace);x.nodes[2].elapsed_ms=invalid;assert.equal(recorded(x),false);
}
const zero={...trace,nodes:trace.nodes.map(n=>({...n,elapsed_ms:0}))};
assert.equal(recorded(zero),true);
assert.equal(entryPercent(zero,2),0);
assert.equal(entryGap(zero,2),0);
console.log("PASS: exact durable trace schema, monotonic timestamps, node-entry gaps, zero timing, allowlisted limits");
