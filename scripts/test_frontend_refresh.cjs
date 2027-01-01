const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const frontend=process.env.STRATUM_FRONTEND_DIR||path.resolve(__dirname,"../frontend");
const ts=require(path.join(frontend,"node_modules/typescript"));
function load(file,globals){const e={};vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.join(frontend,"app/ui",file),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,{exports:e,...globals});return e}
const win=new EventTarget(),doc=new EventTarget();
let timer,interval,cleared=false,count=0;
win.setInterval=(fn,ms)=>{timer=fn;interval=ms;return 1};
win.clearInterval=id=>{assert.equal(id,1);cleared=true};
doc.visibilityState="visible";
const {retainEqualSnapshot,observeVisibleRefresh}=load("refresh-data.ts",{window:win,document:doc});
const previous=[{id:"a",version:1,can_manage:true,chunk_status:"ready",nested:{x:1}}];
const clone=JSON.parse(JSON.stringify(previous));
assert.equal(retainEqualSnapshot(previous,clone),previous);
for(const next of [[],[{...clone[0],can_manage:false}],[{...clone[0],version:2}],[{...clone[0],chunk_status:"failed"}],[{...clone[0],nested:{x:2}}]])assert.equal(retainEqualSnapshot(previous,next),next);
assert.equal(retainEqualSnapshot(null,clone),clone);
const stop=observeVisibleRefresh(()=>count++);
assert.equal(interval,5000);timer();assert.equal(count,1);
doc.visibilityState="hidden";timer();win.dispatchEvent(new Event("focus"));doc.dispatchEvent(new Event("visibilitychange"));assert.equal(count,1);
doc.visibilityState="visible";doc.dispatchEvent(new Event("visibilitychange"));assert.equal(count,2);
stop();assert.ok(cleared);win.dispatchEvent(new Event("focus"));doc.dispatchEvent(new Event("visibilitychange"));assert.equal(count,2);
async function session(){
 let release,bodyStarted,markStarted;
 bodyStarted=new Promise(resolve=>markStarted=resolve);
 const e=load("api.ts",{AbortController,AbortSignal,DOMException,Event,window:win,fetch:async()=>({ok:true,status:200,json:()=>{markStarted();return new Promise(resolve=>release=resolve)}})});
 e.resetApiSession(true);
 const pending=e.api("/documents");await bodyStarted;e.resetApiSession(false);release([{id:"old-session"}]);
 await assert.rejects(pending,{name:"AbortError"});
}
session().then(()=>console.log("PASS: unchanged snapshot identity, permission/version changes, visible refresh cleanup, stale session body rejection")).catch(e=>{console.error(e);process.exitCode=1});
