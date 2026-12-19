"""Generation-scoped vector publication and tenant-scoped embedding cache."""
import json,time
from uuid import UUID,uuid5
from sqlalchemy import text
from app.db import Session
from app.audit import event
from app.embedding import EmbeddingProvider,batch_size,model_key,ModelInputError
from app.vector_db import VectorDB

def point_id(chunk_id,collection,generation):
    return str(uuid5(UUID(str(chunk_id)),f"{collection}:{generation}"))

def still_active(doc,generation):
    with Session() as db:
        return bool(db.execute(text("""SELECT 1 FROM documents WHERE id=:id AND status='ready'
          AND chunk_status='ready' AND index_generation=:g AND index_status IN ('embedding','indexing')"""),
          {"id":doc,"g":generation}).scalar_one_or_none())

def embed_batch(org,rows,meta,provider):
    key=model_key(meta);cached={};missing=[]
    with Session() as db:
        for r in rows:
            h=r["content_hash"]
            if h in cached:continue
            value=db.execute(text("""SELECT vector,model_token_count FROM embedding_cache
                WHERE organization_id=:org AND content_hash=:h AND model_key=:k"""),
                {"org":org,"h":h,"k":key}).mappings().first()
            if value:cached[h]=(value["vector"],value["model_token_count"])
            elif not any(x["content_hash"]==h for x in missing):missing.append(r)
    if missing:
        result=provider.encode([r["content"] for r in missing])
        if model_key(result)!=key:raise ValueError("Model changed during indexing")
        with Session.begin() as db:
            for r,vector,count in zip(missing,result["vectors"],result["token_counts"]):
                cached[r["content_hash"]]=(vector,count)
                db.execute(text("""INSERT INTO embedding_cache(organization_id,content_hash,model_key,model_token_count,vector)
                    VALUES(:org,:h,:k,:n,CAST(:v AS jsonb)) ON CONFLICT DO NOTHING"""),
                    {"org":org,"h":r["content_hash"],"k":key,"n":count,"v":json.dumps(vector,allow_nan=False)})
    return [cached[r["content_hash"]] for r in rows],len(rows)-len(missing)

def index_document(doc,generation):
    with Session.begin() as db:
        row=db.execute(text("""UPDATE documents SET index_status='embedding',index_error=NULL,index_updated_at=now()
          WHERE id=:id AND status='ready' AND chunk_status='ready' AND index_generation=:g AND index_status='pending'
          RETURNING organization_id"""),{"id":doc,"g":generation}).mappings().first()
    if not row:return
    org=row["organization_id"]; q=VectorDB();collection=None
    start=time.perf_counter()
    try:
        provider=EmbeddingProvider();meta=provider.info();collection=q.ensure(meta)
        with Session.begin() as db:
            active=db.execute(text("""SELECT id FROM documents WHERE id=:id AND index_generation=:g AND index_status='embedding'
             FOR UPDATE"""),{"id":doc,"g":generation}).scalar_one_or_none()
            if not active:return
            db.execute(text("""INSERT INTO document_vector_collections(document_id,collection) VALUES(:id,:c)
              ON CONFLICT DO NOTHING"""),{"id":doc,"c":collection})
            rows=[dict(r) for r in db.execute(text("""SELECT id,content,content_hash FROM document_chunks
              WHERE document_id=:id AND kind='child' ORDER BY position"""),{"id":doc}).mappings()]
        if not rows:raise ValueError("No chunks")
        mappings=[];hits=0;size=batch_size()
        for offset in range(0,len(rows),size):
            if not still_active(doc,generation):
                q.delete(collection,q.doc_filter(org,doc,generation));return
            batch=rows[offset:offset+size]
            vectors,reused=embed_batch(org,batch,meta,provider);hits+=reused
            points=[]
            for r,(vec,count) in zip(batch,vectors):
                if count>meta["max_tokens"]:raise ModelInputError("Cached model token limit exceeded")
                identifier=point_id(r["id"],collection,generation)
                points.append({"id":identifier,"vector":vec,"payload":{"tenant_id":str(org),"document_id":str(doc),"chunk_id":str(r["id"]),"generation":generation}})
                mappings.append({"id":r["id"],"v":identifier,"n":count})
            with Session.begin() as db:
                db.execute(text("""UPDATE documents SET index_status='indexing',index_updated_at=now()
                    WHERE id=:id AND index_generation=:g AND index_status IN ('embedding','indexing')"""),{"id":doc,"g":generation})
            q.upsert(collection,points)
        if q.count(collection,q.doc_filter(org,doc,generation))!=len(rows):raise RuntimeError("Vector count mismatch")
        with Session.begin() as db:
            active=db.execute(text("""SELECT id FROM documents WHERE id=:id AND status='ready' AND chunk_status='ready'
              AND index_generation=:g AND index_status='indexing' FOR UPDATE"""),{"id":doc,"g":generation}).scalar_one_or_none()
            if not active:
                q.delete(collection,q.doc_filter(org,doc,generation));return
            db.execute(text("""UPDATE document_chunks SET vector_id=:v,model_token_count=:n,
                embedding_model=:m,embedding_revision=:r WHERE id=:id"""),
                [{**m,"m":meta["model"],"r":meta["revision"]} for m in mappings])
            db.execute(text("""UPDATE documents SET index_status='ready',index_count=:n,index_collection=:c,index_model=:m,
                index_revision=:r,index_error=NULL,index_updated_at=now() WHERE id=:id"""),
                {"id":doc,"n":len(rows),"c":collection,"m":meta["model"],"r":meta["revision"]})
            event(db,org,None,"document.indexed",doc)
            # Remove old generations from this collection, retaining separate model collections for experiments.
            stale=q.doc_filter(org,doc);stale["must_not"]=[{"key":"generation","match":{"value":generation}}]
            q.delete(collection,stale)
        print(f"index.complete model={meta['model']} chunks={len(rows)} cache_reuses={hits} elapsed_ms={(time.perf_counter()-start)*1000:.1f}",flush=True)
    except Exception as exc:
        if collection:
            try:q.delete(collection,q.doc_filter(org,doc,generation))
            except Exception:pass
        with Session.begin() as db:
            changed=db.execute(text("""UPDATE documents SET index_status='failed',index_count=0,index_error=:e,index_updated_at=now()
                WHERE id=:id AND index_generation=:g AND index_status IN ('embedding','indexing')"""),
                {"id":doc,"g":generation,"e":"Model token limit exceeded; rebuild with smaller chunks" if isinstance(exc,ModelInputError) else f"Indexing failed ({type(exc).__name__})"}).rowcount
            if changed:event(db,org,None,"document.index_failed",doc)
        print("index.failed category="+type(exc).__name__,flush=True)

def cleanup_deleted(doc=None):
    q=VectorDB()
    with Session() as db:
        rows=[dict(r) for r in db.execute(text("SELECT organization_id,document_id,collection FROM vector_deletions"+(" WHERE document_id=:doc" if doc else "")+" LIMIT 500"),{"doc":doc} if doc else {}).mappings()]
    for row in rows:
        q.delete(row["collection"],q.doc_filter(row["organization_id"],row["document_id"]))
        with Session.begin() as db:
            db.execute(text("DELETE FROM vector_deletions WHERE document_id=:doc AND collection=:c"),
                       {"doc":row["document_id"],"c":row["collection"]})
