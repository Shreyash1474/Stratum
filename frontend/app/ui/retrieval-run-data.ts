import type {Passage,Trace} from "./retrieval-canvas";

export type Tuning={candidateK:number;rerankK:number;budget:number;maxPerDocument:number;expandParents:boolean};
export type RunConfig={query:string;mode:string;department:string;format:string;topK:number;includeHistory:boolean;createdAfter:string;createdBefore:string;tuning:Tuning};
export const defaultTuning:Tuning={candidateK:20,rerankK:16,budget:2048,maxPerDocument:3,expandParents:true};
export const sameScope=(a:RunConfig,b:RunConfig)=>a.query===b.query&&a.department===b.department&&a.format===b.format&&a.includeHistory===b.includeHistory&&a.createdAfter===b.createdAfter&&a.createdBefore===b.createdBefore;
export function validateRun(c:RunConfig){
 const t=c.tuning,integer=(n:number,min:number,max:number)=>Number.isInteger(n)&&n>=min&&n<=max;
 if(!integer(c.topK,1,12)||!integer(t.candidateK,1,30)||!integer(t.rerankK,1,30)||!integer(t.budget,128,8192)||!integer(t.maxPerDocument,1,12))return "Retrieval settings exceed supported limits.";
 if(t.candidateK<c.topK||(c.mode==="hybrid_rerank"&&t.rerankK<c.topK))return "Candidate limits must cover Top K.";
 if(c.createdAfter&&c.createdBefore&&c.createdAfter>c.createdBefore)return "Uploaded from must not be later than uploaded through.";
 return "";
}
export function requestFor(c:RunConfig){
 if(validateRun(c))throw new Error(validateRun(c));
 return {query:c.query,mode:c.mode,top_k:c.topK,candidate_k:c.tuning.candidateK,rerank_k:c.tuning.rerankK,context_budget:c.tuning.budget,max_per_document:c.tuning.maxPerDocument,expand_parents:c.tuning.expandParents,include_history:c.includeHistory,allow_fallback:false,
 ...(c.department?{department:c.department}:{}),...(c.format?{document_type:c.format}:{}),...(c.createdAfter?{created_after:c.createdAfter}:{}),...(c.createdBefore?{created_before:c.createdBefore}:{})};
}
export function tuningChanges(a:RunConfig,b:RunConfig){
 const changes:string[]=[];
 if(a.topK!==b.topK)changes.push("Top K");
 const labels={candidateK:"Candidate pool",rerankK:"Rerank limit",budget:"Token budget",maxPerDocument:"Per-document cap",expandParents:"Parent expansion"} as const;
 for(const key of Object.keys(labels) as (keyof Tuning)[])if(a.tuning[key]!==b.tuning[key])changes.push(labels[key]);
 return changes;
}
export function budgetStats(t:Pick<Trace,"context_tokens"|"context_budget">){
 const used=t.context_tokens,budget=t.context_budget;
 return Number.isInteger(used)&&Number.isInteger(budget)&&used>=0&&budget>0&&used<=budget?{used,budget,remaining:budget-used,percent:100*used/budget}:null;
}
export function omissionLabel(reason?:string){
 const names:Record<string,string>={evidence_limit:"Evidence count limit",source_diversity_limit:"Per-document cap",token_budget:"Token budget",duplicate:"Duplicate passage",parent_expansion_skipped:"Parent expansion skipped"};
 return reason?reason.split("/").map(r=>names[r]??r.replaceAll("_"," ")).join(" / "):"Reason not reported";
}
export function omissionRows(t:Trace){
 const candidates=new Map<string,Map<string,Passage>>();
 for(const p of [...t.lexical_results,...t.dense_results,...t.results,...t.reranked_results,...t.evidence]){
  const identities=candidates.get(p.chunk_id)??new Map<string,Passage>();
  identities.set(JSON.stringify([p.document_id,p.version]),p);candidates.set(p.chunk_id,identities);
 }
 return t.context_omissions.map(o=>{
  const identities=o.chunk_id?candidates.get(o.chunk_id):undefined;
  return {...o,label:omissionLabel(o.reason),passage:identities?.size===1?Array.from(identities.values())[0]:undefined};
 });
}
