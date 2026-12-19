"""Permission-scoped BM25 and dense retrieval with final evidence revalidation."""
import time
from sqlalchemy import text
from app.db import Session
from app.dense import scope,dense_search
from app.embedding import EmbeddingProvider,collection_name
from app.ranking import bm25,rrf

PROJECTION="""c.id AS chunk_id,c.vector_id,c.content,c.provenance,c.model_token_count,
    d.id AS document_id,d.filename AS title,d.department,d.format,d.version,d.visibility,
    d.family_id,d.created_at,c.content_hash,c.parent_id,c.position"""
JOIN=" FROM document_chunks c JOIN documents d ON d.id=c.document_id WHERE "

def current_rows(user,collection,ids,filters):
    if not ids:return []
    where,params=scope(user,collection,**filters)
    with Session() as db:
        return [dict(row) for row in db.execute(text("SELECT "+PROJECTION+JOIN+where+
              " AND c.vector_id=ANY(CAST(:ids AS uuid[]))"),{**params,"ids":list(map(str,ids))}).mappings()]

def lexical(user,collection,query,k,k1,b,filters):
    where,params=scope(user,collection,**filters)
    # Limit memory and latency; fail closed rather than silently score a sample.
    with Session() as db:
        n,size=db.execute(text("SELECT count(*),coalesce(sum(c.char_count),0)"+JOIN+where),params).one()
        if n>50000 or size>20000000:raise ValueError("Narrow lexical scope")
        rows=db.execute(text("SELECT c.vector_id,c.content,c.char_count"+JOIN+where+" LIMIT 50001"),params).yield_per(128)
        def corpus():
            chars=0
            for i,(identifier,content,length) in enumerate(rows,1):
                chars+=length
                if i>50000 or chars>20000000:raise ValueError("Narrow lexical scope")
                yield str(identifier),content
        ranked=bm25(query,corpus(),k1,b)[:k]
    return ranked

def retrieve(user,query,mode="hybrid",top_k=10,candidate_k=20,k1=1.5,b=.75,rrf_k=60,
             lexical_weight=1.,dense_weight=1.,threshold=None,collection=None,query_embedding_as_document=False,**filters):
    start=time.perf_counter()
    if mode not in ("lexical","dense","hybrid"):raise ValueError("Unsupported retrieval mode")
    if candidate_k<top_k:raise ValueError("candidate_k must cover top_k")
    meta=None
    if mode!="lexical":
        meta=EmbeddingProvider().info()
        active=collection_name(meta)
        if collection is not None and collection!=active:raise ValueError("Collection is not active")
        collection=active
    timings={"lexical":0.,"embedding":0.,"dense":0.,"fusion":0.}
    lex=[];den=[]
    if mode!="dense":
        t=time.perf_counter()
        lex=lexical(user,collection,query,candidate_k,k1,b,filters)
        timings["lexical"]=(time.perf_counter()-t)*1000
    if mode!="lexical":
        result=dense_search(user,query,candidate_k,threshold=threshold,meta=meta,query_embedding_as_document=query_embedding_as_document,**filters)
        den=[(str(row["vector_id"]),row["score"]) for row in result["results"]]
        timings.update({k:result["timings_ms"][k] for k in ("embedding","dense")})
    # Re-read by generation-specific vector IDs, not just chunk IDs: reject changed
    # index generations, stale documents and revoked grants before returning evidence.
    latest=current_rows(user,collection,set(dict(lex))|set(dict(den)),filters)
    by_vector={str(row["vector_id"]):row for row in latest}
    lex=[(key,score) for key,score in lex if key in by_vector]
    den=[(key,score) for key,score in den if key in by_vector]
    t=time.perf_counter()
    def enrich(items):
        return [{**by_vector[key],"score":score,"rank":rank} for rank,(key,score) in enumerate(items,1)]
    lexical_rows=enrich(lex);dense_rows=enrich(den)
    lmap={key:(i,s) for i,(key,s) in enumerate(lex,1)}
    dmap={key:(i,s) for i,(key,s) in enumerate(den,1)}
    if mode=="hybrid":
        # A vector identifies one current chunk; stable chunk IDs are the fusion identity.
        key_map={str(row["chunk_id"]):key for key,row in by_vector.items()}
        ranked=[(key_map[chunk],score) for chunk,score in rrf(
            [[str(by_vector[key]["chunk_id"]) for key,_ in source] for source in (lex,den)],
            rrf_k,[lexical_weight,dense_weight])]
    else:ranked=lex if mode=="lexical" else den
    output=[]
    for rank,(key,score) in enumerate(ranked[:top_k],1):
        lr,ls=lmap.get(key,(None,None));dr,ds=dmap.get(key,(None,None))
        output.append({**by_vector[key],"rank":rank,"score":score,"lexical_rank":lr,"lexical_score":ls,
                       "dense_rank":dr,"dense_score":ds,"rrf_score":score if mode=="hybrid" else None})
    timings["fusion"]=(time.perf_counter()-t)*1000
    timings["total"]=(time.perf_counter()-start)*1000
    return {"mode":mode,"model":meta,"collection":collection,"results":output,
            "lexical_results":lexical_rows,"dense_results":dense_rows,"timings_ms":timings,
            "parameters":{"top_k":top_k,"candidate_k":candidate_k,"k1":k1,"b":b,"rrf_k":rrf_k,
                          "lexical_weight":lexical_weight,"dense_weight":dense_weight}}
