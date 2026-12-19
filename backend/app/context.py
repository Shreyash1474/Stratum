"""Construct bounded, source-preserving evidence from freshly authorized candidates."""
import json,time
from sqlalchemy import text
from app.db import Session
from app.dense import scope
from app.embedding import EmbeddingProvider,ServiceUnavailable,ModelInputError
from app.reranking import RerankerProvider
from app.retrieval import retrieve,current_rows
from app.context_selection import select_evidence

FILTERS=("department","document_type","document_id","include_history","version","created_after","created_before")

def render_evidence(item):
    """Canonical untrusted evidence block; passed intact to generation in 2E."""
    return json.dumps({"evidence_id":item["evidence_id"],"document_id":str(item["document_id"]),
                       "title":item["title"],"version":item["version"],"provenance":item["provenance"],
                       "content":item["content"]},ensure_ascii=False,separators=(",",":"),default=str)

def parent_rows(user,collection,rows,filters):
    ids=[str(r["vector_id"]) for r in rows if r["parent_id"]]
    if not ids:return {}
    where,params=scope(user,collection,**filters)
    with Session() as db:
        parents=db.execute(text("""SELECT c.vector_id,p.id AS parent_id,p.content,p.provenance
          FROM document_chunks c JOIN documents d ON d.id=c.document_id
          JOIN document_chunks p ON p.id=c.parent_id AND p.document_id=c.document_id AND p.kind='parent'
          WHERE """+where+" AND c.vector_id=ANY(CAST(:ids AS uuid[]))"),{**params,"ids":ids}).mappings()
        return {str(p["vector_id"]):dict(p) for p in parents}

def evidence(row,method,parent=None):
    return {"evidence_id":"E-"+str(row["chunk_id"]),"chunk_id":row["chunk_id"],"vector_id":row["vector_id"],
            "document_id":row["document_id"],"family_id":row["family_id"],"title":row["title"],
            "department":row["department"],"format":row["format"],"version":row["version"],
            "visibility":row["visibility"],"content":parent["content"] if parent else row["content"],
            "provenance":parent["provenance"] if parent else row["provenance"],
            "parent_id":parent["parent_id"] if parent else None,"expanded":parent is not None,
            "retrieval_method":method,"retrieval_rank":row.get("retrieval_rank",row["rank"]),
            "retrieval_score":row["score"],"lexical_rank":row["lexical_rank"],"lexical_score":row["lexical_score"],
            "dense_rank":row["dense_rank"],"dense_score":row["dense_score"],"rrf_score":row["rrf_score"],
            "reranking_rank":row.get("reranking_rank"),"reranking_score":row.get("reranking_score")}

def build_context(user,query,mode="hybrid_rerank",top_k=6,candidate_k=20,rerank_k=16,
                  context_budget=2048,max_per_document=3,expand_parents=True,allow_fallback=False,on_stage=lambda *a:None,initial_result=None,order_candidates=None,**kwargs):
    start=time.perf_counter()
    if mode=="hybrid_rerank" and rerank_k<top_k:raise ValueError("rerank_k must cover top_k")
    pool=min(candidate_k,rerank_k) if mode=="hybrid_rerank" else candidate_k
    result=initial_result if initial_result is not None else retrieve(user,query,mode="hybrid" if mode=="hybrid_rerank" else mode,
                    top_k=pool,candidate_k=candidate_k,**kwargs)
    on_stage("retrieval_completed",{"timings_ms":result["timings_ms"].copy()})
    filters={k:kwargs[k] for k in FILTERS if k in kwargs}
    collection=result["collection"]
    # Revalidate every branch before any passage enters the model.
    traces=result["results"]+result["lexical_results"]+result["dense_results"]
    ids={str(row["vector_id"]) for row in traces}
    def validate():
        fresh=current_rows(user,collection,ids,filters)
        if {str(r["vector_id"]) for r in fresh}!=ids:raise ValueError("Evidence scope changed; retry")
        return {str(r["vector_id"]):r for r in fresh}
    current=validate()
    ranked=[{**row,**current[str(row["vector_id"])]} for row in result["results"]]
    rerank_meta=None;fallback_reason=None
    t=time.perf_counter()
    if mode=="hybrid_rerank" and ranked:
        on_stage("reranking_started",{"candidates":len(ranked)})
        try:rerank_meta,ranked=RerankerProvider().score(query,ranked)
        except ModelInputError:raise
        except (ServiceUnavailable,OSError,ValueError,KeyError,TypeError) as exc:
            if not allow_fallback:raise ServiceUnavailable("Reranker unavailable") from None
            fallback_reason=type(exc).__name__
    result["timings_ms"]["reranking"]=(time.perf_counter()-t)*1000
    if mode=="hybrid_rerank" and ranked:on_stage("reranking_completed",{"elapsed_ms":result["timings_ms"]["reranking"]})
    # No text ranked by the model is returned if authorization changed during scoring.
    validate()
    t=time.perf_counter()
    method="hybrid" if fallback_reason else mode
    prioritized=order_candidates(ranked) if order_candidates else ranked
    parents=parent_rows(user,collection,prioritized,filters) if expand_parents else {}
    options=[];items=[]
    for row in prioritized:
        child=evidence(row,method)
        parent=parents.get(str(row["vector_id"]))
        preferred=evidence(row,method,parent) if parent else child
        for item in (preferred,child) if parent else (child,):
            if "query_groups" in row:item["query_groups"]=row["query_groups"]
            item["authorization_scope"]={"organization_id":user["organization_id"],"user_id":user["user_id"]}
            items.append(item)
        options.append((preferred,child if parent else None))
    tokenizer=None
    provider=EmbeddingProvider()
    for off in range(0,len(items),2):
        batch=items[off:off+2]
        # Oversized blocks are skipped intact rather than cutting headers/values.
        texts=[render_evidence(x) for x in batch]
        bounded=[(x,s) for x,s in zip(batch,texts) if len(s)<=25000 and len(json.dumps(s))<=100000]
        for x,s in zip(batch,texts):
            if len(s)>25000 or len(json.dumps(s))>100000:x["context_tokens"]=context_budget+1
        if bounded:
            counted=provider.counts([s for _,s in bounded])
            tokenizer={"model":counted["model"],"revision":counted["revision"],"method":"sum of model-token counts per serialized evidence block"}
            for (item,_),count in zip(bounded,counted["token_counts"]):item["context_tokens"]=count
    selected,used,skipped=select_evidence(options,context_budget,top_k,max_per_document)
    validate()
    result["timings_ms"]["context"]=(time.perf_counter()-t)*1000
    result["timings_ms"]["total"]=(time.perf_counter()-start)*1000
    result.update({"mode":mode,"effective_mode":method,"reranker":rerank_meta,"fallback_reason":fallback_reason,
                   "reranked_results":ranked,"evidence":selected,"context_tokens":used,"context_budget":context_budget,
                   "context_tokenizer":tokenizer,"context_omissions":skipped,"untrusted_document_content":True})
    return result
