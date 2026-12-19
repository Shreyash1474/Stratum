"""Operator backfill and recovery; never logs source text."""
import time
from sqlalchemy import text
from app.db import Session
from app.embedding import EmbeddingProvider
from app.vector_db import VectorDB
from app.index_store import cleanup_deleted
from app.tasks import enqueue_index

def main():
    meta=EmbeddingProvider().info()
    q=VectorDB()
    for attempt in range(20):
        try:
            collection=q.ensure(meta)
            break
        except Exception:
            if attempt==19:raise
            time.sleep(2)
    print(f"Embedding: {meta['model']} | revision={meta['revision']} | dimension={meta['dimension']} | max_tokens={meta['max_tokens']} | collection={collection}",flush=True)
    cleanup_deleted()
    with Session.begin() as db:
        rows=list(db.execute(text("""UPDATE documents SET index_status='pending',index_generation=index_generation+1,
          index_count=0,index_error=NULL,index_updated_at=now()
          WHERE status='ready' AND chunk_status='ready'
          AND (index_status NOT IN ('embedding','indexing') OR index_updated_at<now()-interval '10 minutes')
          AND (index_status<>'ready' OR index_collection IS DISTINCT FROM :c)
          RETURNING id,index_generation"""),{"c":collection}).mappings())
    for row in rows:
        if not enqueue_index(row["id"],row["index_generation"]):
            raise SystemExit("Index queue unavailable")
    print(f"Queued {len(rows)} documents for vector backfill",flush=True)
    for _ in range(450):
        with Session() as db:
            counts=dict(db.execute(text("""SELECT index_status,count(*) FROM documents
              WHERE status='ready' AND chunk_status='ready' GROUP BY index_status""")).all())
            mismatched=db.execute(text("""SELECT count(*) FROM documents WHERE status='ready' AND chunk_status='ready'
              AND index_status='ready' AND index_collection IS DISTINCT FROM :c"""),{"c":collection}).scalar_one()
        if not any(counts.get(k) for k in ("pending","embedding","indexing")):
            print("Vector backfill:",counts,flush=True)
            if counts.get("failed") or mismatched:raise SystemExit("Vector backfill incomplete; inspect document index status")
            return
        time.sleep(2)
    raise SystemExit("Index backfill timed out")

if __name__=="__main__":main()
