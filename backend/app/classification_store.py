"""Persist classifications without changing document ownership or permissions."""
from sqlalchemy import text
from app.db import Session

def queue_record(db, doc_id):
    return db.execute(text("""INSERT INTO document_classifications(document_id,status)
        VALUES(:id,'pending') ON CONFLICT(document_id) DO UPDATE SET
        generation=document_classifications.generation+1,status='pending',
        predicted_category=NULL,candidate_category=NULL,margin=NULL,model_version=NULL,
        predicted_at=NULL,truncated=false RETURNING generation"""),{"id":doc_id}).scalar_one()

def fail(doc_id,generation):
    with Session.begin() as db:
        db.execute(text("""UPDATE document_classifications SET status='failed'
            WHERE document_id=:id AND generation=:g AND status='pending'"""),{"id":doc_id,"g":generation})

def classify_pending(doc_id,generation):
    from app.classifier import classify, MAX_CHARS
    with Session() as db:
        valid=db.execute(text("""SELECT 1 FROM document_classifications c JOIN documents d ON d.id=c.document_id
            WHERE c.document_id=:id AND c.generation=:g AND c.status='pending' AND d.status='ready'"""),
            {"id":doc_id,"g":generation}).scalar_one_or_none()
        if not valid:
            return
        # Read only the prefix required by the model, not raw binary or file metadata.
        source=db.execute(text("""SELECT left(string_agg(content, ' ' ORDER BY position), :limit)
            FROM document_sections WHERE document_id=:id"""),{"id":doc_id,"limit":MAX_CHARS+1}).scalar_one()
    try:
        if not source:
            raise ValueError("No extracted text")
        result=classify(source,truncated=len(source)>MAX_CHARS)
    except Exception:
        fail(doc_id,generation)
        return
    with Session.begin() as db:
        db.execute(text("""UPDATE document_classifications SET status=:status,
          predicted_category=:predicted_category,candidate_category=:candidate_category,margin=:margin,
          model_version=:model_version,predicted_at=now(),truncated=:truncated
          WHERE document_id=:id AND generation=:g AND status='pending'"""),dict(result,id=doc_id,g=generation))
