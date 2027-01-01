const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const frontend=process.env.STRATUM_FRONTEND_DIR||path.resolve(__dirname,"../frontend");
const ts=require(path.join(frontend,"node_modules/typescript"));
const source=fs.readFileSync(path.join(frontend,"app/ui/demo-data.ts"),"utf8");
const e={};vm.runInNewContext(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,{exports:e});
const {demoSteps,architectureLayers}=e;
assert.equal(demoSteps.length,6);assert.equal(new Set(demoSteps.map(s=>s.id)).size,6);
assert.equal(demoSteps.reduce((n,s)=>n+s.minutes,0),9);
assert.equal(demoSteps.filter(s=>s.query).length,1);
const shell=fs.readFileSync(path.join(frontend,"app/ui/shell.tsx"),"utf8");
for(const step of demoSteps){assert.ok(shell.includes('["'+step.destination+'",'));assert.ok(step.instructions&&step.explain&&step.action);if(step.query){assert.equal(step.destination,"search");assert.ok(step.query.length<=1000)}}
assert.equal(architectureLayers.length,4);
for(const layer of architectureLayers){assert.ok(layer.files.length>1);for(const file of layer.files)assert.match(file,/^(backend\/app|frontend\/app|docs\/evaluation)\/[\w/.]+$/)}
console.log("PASS: guide destinations, bounded query-only handoff, time budget and repository map");
