import os
from pathlib import Path
from uuid import UUID
from celery import Celery
from sqlalchemy import text
from app.db import Session
from app.parsing import parse
from app.storage import read,root
from app.audit import event
from app.chunk_store import generate_chunks
from app.index_store import index_document,cleanup_deleted
import hashlib
from app.entity_store import queue_record as queue_entity_record, extract_pending, fail as entity_failed
from app.classification_store import queue_record, classify_pending, fail as classification_failed

celery = Celery("stratum", broker=os.environ["REDIS_URL"])
celery.conf.update(task_ignore_result=True, task_acks_late=True, task_reject_on_worker_lost=True,
                   broker_connection_retry_on_startup=True, worker_prefetch_multiplier=1,
                   broker_transport_options={"visibility_timeout": 600})


@celery.task(name="stratum.chunk_document")
def chunk_document(document_id: str,generation: int):
    index_generation=generate_chunks(str(UUID(document_id)),generation)
    if index_generation is not None:
        enqueue_index(document_id,index_generation)

@celery.task(name="stratum.index_document")
def index_job(document_id:str,generation:int):
    index_document(str(UUID(document_id)),generation)

@celery.task(name="stratum.cleanup_vectors",autoretry_for=(Exception,),retry_backoff=True,max_retries=3)
def cleanup_vectors(document_id:str):
    cleanup_deleted(str(UUID(document_id)))

def enqueue_index(document_id,generation):
    try:
        index_job.delay(str(document_id),generation)
        return True
    except Exception:
        with Session.begin() as db:
            db.execute(text("""UPDATE documents SET index_status='failed',index_error='Index queue unavailable',index_updated_at=now()
              WHERE id=:id AND index_generation=:g AND index_status='pending'"""),{"id":document_id,"g":generation})
        return False

def enqueue_chunks(document_id,generation):
    try:
        chunk_document.delay(str(document_id),generation)
        return True
    except Exception:
        with Session.begin() as db:
            db.execute(text("""UPDATE documents SET chunk_status='failed',chunk_error='Chunk queue unavailable',chunk_updated_at=now()
              WHERE id=:id AND chunk_generation=:generation AND chunk_status='pending'"""),
              {"id":document_id,"generation":generation})
        return False

@celery.task(name="stratum.classify_document",autoretry_for=(Exception,),retry_backoff=True,max_retries=3)
def classify_document(document_id:str,generation:int):
    classify_pending(str(UUID(document_id)),generation)

def enqueue_classification(document_id,generation):
    try:
        classify_document.delay(str(document_id),generation)
        return True
    except Exception:
        classification_failed(document_id,generation)
        return False

@celery.task(name="stratum.extract_entities",autoretry_for=(Exception,),retry_backoff=True,max_retries=3)
def extract_entities(document_id:str,generation:int):
    extract_pending(str(UUID(document_id)),generation)

def enqueue_entities(document_id,generation):
    try:
        extract_entities.delay(str(document_id),generation)
        return True
    except Exception:
        entity_failed(document_id,generation)
        return False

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
            generation=db.execute(text("""UPDATE documents SET status='ready',error=NULL,updated_at=now(),
               chunk_status='pending',chunk_generation=chunk_generation+1,chunk_count=0,chunk_error=NULL,chunk_updated_at=now(),
               index_status='pending',index_generation=index_generation+1,index_count=0,index_error=NULL,index_updated_at=now()
               WHERE id=:id RETURNING chunk_generation"""),{"id":doc_id}).scalar_one()
            class_generation=queue_record(db,doc_id)
            entity_generation=queue_entity_record(db,doc_id)
            event(db,row["organization_id"],None,"document.ready",doc_id)
    except Exception:
        with Session.begin() as db:
            changed=db.execute(text("""UPDATE documents SET status='failed',error='Parsing failed or unsupported content',updated_at=now()
              WHERE id=:id AND attempts=:attempt AND status='processing'"""), {"id":doc_id,"attempt":row["attempts"]}).rowcount
            if changed:
                event(db,row["organization_id"],None,"document.failed",doc_id)
    else:
        enqueue_classification(doc_id,class_generation)
        enqueue_chunks(doc_id,generation)
        enqueue_entities(doc_id,entity_generation)
