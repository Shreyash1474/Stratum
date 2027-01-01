import type {View} from "./shell";

type DemoStep = {
  id:string; title:string; minutes:number; destination:View; action:string;
  instructions:string; explain:string; query?:string;
};

// These are instructions, not recorded results or an executable workflow.
export const demoSteps:readonly DemoStep[]=[
  {id:"sources",title:"Start with the source",minutes:1,destination:"documents",action:"Open document library",
   instructions:"Choose a ready fictional supplier agreement. Inspect its source sections, version and chunks.",
   explain:"The document version and source locator are the provenance for retrieved evidence."},
  {id:"retrieval",title:"Investigate retrieval",minutes:2,destination:"search",action:"Prepare investigation",
   query:"Which supplier contracts require security audits?",
   instructions:"Run the prepared question manually. Inspect BM25, semantic search, fusion, reranking and evidence allocation. Pin a baseline, change the strategy and compare using the same question and filters.",
   explain:"Hybrid retrieval collects candidates; reranking orders them; context selection applies a token budget. Retrieval is not answer generation."},
  {id:"approval",title:"Inspect a bounded tool execution",minutes:2,destination:"business",action:"Open financial intelligence",
   instructions:"With a ready fictional CSV containing at least 40 rows and 3 columns, inspect rows 1–40, columns 1–3. Review the exact action before deciding whether to approve. Open its execution record after completion.",
   explain:"A 120-cell inspection crosses the 100-cell approval boundary. Approval is bound to the action; completed traces show node-entry times."},
  {id:"ml",title:"Inspect machine-learning results",minutes:1,destination:"models",action:"Open model registry",
   instructions:"Choose a classifier and its test split, switch the confusion matrix between counts and actual-row percentages, and inspect per-class recall.",
   explain:"Aggregate accuracy can hide poor class-level recall; these results are from synthetic holdouts."},
  {id:"evaluation",title:"Show measured evidence and limitations",minutes:2,destination:"evaluation",action:"Open evaluation evidence",
   instructions:"Compare Recall, MRR and nDCG at K = 10. Inspect the partial RAGAS table and dataset lineage.",
   explain:"Ranking metrics measure retrieval, not answer correctness. Pending evaluations are not zero and synthetic datasets limit generalization."},
  {id:"privacy",title:"Explain privacy and operational boundaries",minutes:1,destination:"operations",action:"Open operational diagnostics",
   instructions:"Inspect generation configuration and privacy policy without initiating inference. Review authorized document-processing counts.",
   explain:"Configuration is not provider connectivity, and scoped counts are not global health or throughput."},
];
export const architectureLayers=[
 {title:"Ingest and authorize",detail:"FastAPI, document storage, PostgreSQL, Redis/Celery",files:["backend/app/main.py","backend/app/tasks.py","backend/app/parsing.py","backend/app/chunking.py"]},
 {title:"Retrieve and select",detail:"BM25, BGE embeddings, Qdrant, RRF, cross-encoder and token budget",files:["backend/app/retrieval.py","backend/app/reranking.py","backend/app/context_selection.py"]},
 {title:"Ground and govern",detail:"Generation, privacy gating, citation grounding and tool policy",files:["backend/app/chat.py","backend/app/privacy.py","backend/app/grounding.py","backend/app/agent_policy.py","backend/app/agent_graph.py"]},
 {title:"Measure and inspect",detail:"Classifier, anomaly scoring, evaluation and frontend diagnostics",files:["backend/app/classifier.py","backend/app/anomaly_model.py","frontend/app/assurance.tsx","docs/evaluation/BATCH2_RESULTS.md"]},
] as const;
