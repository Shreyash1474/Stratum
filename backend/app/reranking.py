"""Client for a genuine query/passage cross-encoder."""
import math,os
from app.embedding import json_request

class RerankerProvider:
    def __init__(self):self.base=os.getenv("INFERENCE_URL","http://inference:8080")
    def info(self):return json_request(self.base,"/reranker/model",timeout=900,retries=0)
    def score(self,query,rows):
        meta=None;scored=[]
        size=max(1,min(8,int(os.getenv("RERANK_BATCH_SIZE","4"))))
        for i in range(0,len(rows),size):
            batch=rows[i:i+size]
            r=json_request(self.base,"/rerank","POST",{"query":query,"passages":[x["content"] for x in batch]},timeout=180,retries=0)
            identity={k:r[k] for k in ("model","revision","artifact_file","license","max_tokens","device","score_type")}
            if meta is not None and meta!=identity:raise ValueError("Reranker changed during request")
            meta=identity
            if len(r["scores"])!=len(batch) or len(r["pairs"])!=len(batch) or not all(math.isfinite(s) for s in r["scores"]):
                raise ValueError("Invalid reranker response")
            scored.extend({**row,"retrieval_rank":row["rank"],"reranking_score":score,"reranking_input":pair}
                         for row,score,pair in zip(batch,r["scores"],r["pairs"]))
        scored.sort(key=lambda row:(-row["reranking_score"],row["retrieval_rank"],str(row["chunk_id"])))
        for rank,row in enumerate(scored,1):row["reranking_rank"]=rank
        return meta,scored
