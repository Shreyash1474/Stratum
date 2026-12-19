import os
from pathlib import Path
from uuid import UUID
from celery import Celery
from sqlalchemy import text
from app.db import Session
from app.parsing import parse
from app.storage import read,root
from app.audit import event
import hashlib

celery = Celery("stratum", broker=os.environ["REDIS_URL"])
celery.conf.update(task_ignore_result=True, task_acks_late=True, task_reject_on_worker_lost=True,
                   broker_connection_retry_on_startup=True, worker_prefetch_multiplier=1,
                   broker_transport_options={"visibility_timeout": 600})


@celery.task(name="stratum.parse_document")
def parse_document(document_id: str):
    doc_id = str(UUID(document_id))
    # A redelivered task may reclaim an abandoned processing state after 10 minutes.
    with Session.begin() as db:
        row = db.execute(text("""UPDATE documents SET status='processing', attempts=attempts+1, updated_at=now()
            WHERE id=:id AND (status='queued' OR (status='processing' AND updated_at < now()-interval '10 minutes'))
            RETURNING filename, organization_id, attempts, storage_driver, sha256, owner_id"""), {"id":doc_id}).mappings().first()
    if not row:
        return
    try:
        payload = read(row["storage_driver"],row["organization_id"],doc_id)
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("Stored content integrity mismatch")
        sections = parse(row["filename"], payload)
        with Session.begin() as db:
            # Only the current attempt may publish results.
            locked = db.execute(text("SELECT attempts,status FROM documents WHERE id=:id FOR UPDATE"),{"id":doc_id}).mappings().first()
            if not locked or locked["attempts"] != row["attempts"] or locked["status"] != "processing":
                return
            db.execute(text("DELETE FROM document_sections WHERE document_id=:id"), {"id":doc_id})
            db.execute(text("INSERT INTO document_sections(document_id,position,locator,content) VALUES(:id,:pos,:loc,:content)"),
                       [{"id":doc_id,"pos":i,"loc":loc,"content":content} for i,(loc,content) in enumerate(sections)])
            db.execute(text("UPDATE documents SET status='ready', error=NULL, updated_at=now() WHERE id=:id"), {"id":doc_id})
            event(db,row["organization_id"],None,"document.ready",doc_id)
    except Exception:
        with Session.begin() as db:
            changed=db.execute(text("""UPDATE documents SET status='failed',error='Parsing failed or unsupported content',updated_at=now()
              WHERE id=:id AND attempts=:attempt AND status='processing'"""), {"id":doc_id,"attempt":row["attempts"]}).rowcount
            if changed:
                event(db,row["organization_id"],None,"document.failed",doc_id)
