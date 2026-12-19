"""Operator-only backfill for already parsed documents; does not expose source text."""
import time
from sqlalchemy import text
from app.db import Session
from app.tasks import enqueue_chunks

def main():
    with Session.begin() as db:
        rows=list(db.execute(text("""UPDATE documents SET chunk_generation=chunk_generation+1,
             chunk_status='pending',chunk_count=0,chunk_error=NULL,chunk_updated_at=now()
             WHERE status='ready' AND chunk_status='pending' RETURNING id,chunk_generation""")).mappings())
    for row in rows:
        if not enqueue_chunks(row["id"],row["chunk_generation"]):
            raise SystemExit("Chunk queue unavailable")
    print(f"Queued {len(rows)} existing documents for backfill")
    for _ in range(120):
        with Session() as db:
            result=dict(db.execute(text("""SELECT chunk_status,count(*) FROM documents
              WHERE status='ready' GROUP BY chunk_status""")).all())
        if not result.get("pending") and not result.get("chunking"):
            print("Backfill state:",result)
            if result.get("failed"):raise SystemExit("One or more documents failed chunking")
            return
        time.sleep(2)
    raise SystemExit("Backfill wait timed out")

if __name__=="__main__":main()
