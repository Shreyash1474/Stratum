"""Authorized dense retrieval. SQL scope is applied before and after Qdrant."""
import time
from sqlalchemy import text
from app.db import Session
from app.embedding import EmbeddingProvider,collection_name
from app.vector_db import VectorDB

def scope(user,collection,department=None,document_type=None,document_id=None,include_history=False):
    conditions=["d.organization_id=:org","d.status='ready'","d.chunk_status='ready'","d.index_status='ready'",
                "d.index_collection=:collection","c.kind='child'","c.vector_id IS NOT NULL",
                "(d.visibility='organization' OR d.owner_id=:uid OR EXISTS(SELECT 1 FROM document_access_rules a WHERE a.document_id=d.id AND a.user_id=:uid))",
                "EXISTS(SELECT 1 FROM memberships m WHERE m.organization_id=d.organization_id AND m.user_id=:uid)"]
    params={"org":user["organization_id"],"uid":user["user_id"],"collection":collection}
    if not include_history:conditions.append("NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.organization_id=d.organization_id AND newer.family_id=d.family_id AND newer.version>d.version)")
    for key,value,column in (("dept",department,"department"),("format",document_type,"format"),("doc",document_id,"id")):
        if value is not None:conditions.append(f"d.{column}=:{key}");params[key]=value
    return " AND ".join(conditions),params

def dense_search(user,query,k=10,department=None,document_type=None,document_id=None,include_history=False,threshold=None):
    total=time.perf_counter();provider=EmbeddingProvider();meta=provider.info();collection=collection_name(meta)
    where,params=scope(user,collection,department,document_type,document_id,include_history)
    with Session() as db:
        ids=list(db.execute(text("SELECT c.vector_id FROM document_chunks c JOIN documents d ON d.id=c.document_id WHERE "+where+" LIMIT 50001"),params).scalars())
    if len(ids)>50000:raise ValueError("Narrow authorized scope")
    t=time.perf_counter()
    if not ids:return {"model":meta,"collection":collection,"results":[],"timings_ms":{"total":(time.perf_counter()-total)*1000,"embedding":0,"dense":0}}
    result=provider.encode([query],query=True)
    elapsed=(time.perf_counter()-t)*1000
    if collection_name(result)!=collection:raise ValueError("Model changed")
    t=time.perf_counter()
    hits=VectorDB().search(collection,result["vectors"][0],user["organization_id"],ids,k,threshold)
    dense=(time.perf_counter()-t)*1000
    if not hits:return {"model":meta,"collection":collection,"results":[],"timings_ms":{"total":(time.perf_counter()-total)*1000,"embedding":elapsed,"dense":dense}}
    allowed=set(map(str,ids)); scores={str(h["id"]):h["score"] for h in hits if str(h["id"]) in allowed}
    # Current DB authorization and index-generation mapping must still hold.
    with Session() as db:
        rows=[dict(r) for r in db.execute(text("""SELECT c.id AS chunk_id,c.vector_id,c.content,c.provenance,c.model_token_count,
               d.id AS document_id,d.filename AS title,d.department,d.format,d.version FROM document_chunks c
               JOIN documents d ON d.id=c.document_id WHERE """+where+" AND c.vector_id=ANY(CAST(:ids AS uuid[]))"),
               {**params,"ids":list(scores)}).mappings()]
    rows.sort(key=lambda r:(-scores[str(r["vector_id"])],str(r["chunk_id"])))
    for i,r in enumerate(rows,1):r["score"]=scores[str(r["vector_id"])];r["rank"]=i
    return {"model":meta,"collection":collection,"results":rows,
            "timings_ms":{"total":(time.perf_counter()-total)*1000,"embedding":elapsed,"dense":dense}}
