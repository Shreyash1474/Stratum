from uuid import UUID,uuid5
from sqlalchemy import text
from app.db import Session

def queue_record(db,doc_id):
    return db.execute(text("""INSERT INTO document_entity_runs(document_id,status) VALUES(:id,'pending')
    ON CONFLICT(document_id) DO UPDATE SET generation=document_entity_runs.generation+1,
    status='pending',truncated=false,extracted_at=NULL RETURNING generation"""),{"id":doc_id}).scalar_one()

def fail(doc_id,g):
    with Session.begin() as db:
        db.execute(text("UPDATE document_entity_runs SET status='failed' WHERE document_id=:id AND generation=:g AND status='pending'"),{"id":doc_id,"g":g})

def extract_pending(doc_id,g):
    from app.entities import extract_sections
    params={"id":doc_id,"g":g}
    with Session() as db:
        version=db.execute(text("""SELECT d.version FROM documents d JOIN document_entity_runs r ON r.document_id=d.id
        WHERE d.id=:id AND d.status='ready' AND r.generation=:g AND r.status='pending'"""),params).scalar_one_or_none()
        if version is None:return
        source=[dict(r) for r in db.execute(text("SELECT position,locator,content FROM document_sections WHERE document_id=:id ORDER BY position"),params).mappings()]
    try:found,truncated=extract_sections(source)
    except Exception:
        fail(doc_id,g);return
    with Session.begin() as db:
        # Same lock order as parse/review/requeue; stale workers cannot publish.
        if not db.execute(text("SELECT id FROM documents WHERE id=:id AND status='ready' FOR UPDATE"),params).scalar_one_or_none():return
        current=db.execute(text("SELECT generation,status FROM document_entity_runs WHERE document_id=:id FOR UPDATE"),params).first()
        if not current or current.generation!=g or current.status!="pending":return
        records=[]
        for e in found:
            key=f"{version}:{e['section_position']}:{e['start_offset']}:{e['end_offset']}:{e['entity_type']}:{e['original_text']}"
            records.append(dict(e,eid=uuid5(UUID(str(doc_id)),key),id=doc_id,g=g,version=version))
        if records:
            db.execute(text("""INSERT INTO document_entities(id,document_id,document_version,generation,section_position,locator,entity_type,
              original_text,normalized_value,start_offset,end_offset,extraction_method,model_identifier)
              VALUES(:eid,:id,:version,:g,:section_position,:locator,:entity_type,:original_text,:normalized_value,:start_offset,:end_offset,:extraction_method,:model_identifier)
              ON CONFLICT(id) DO UPDATE SET generation=excluded.generation,normalized_value=excluded.normalized_value,
              extraction_method=excluded.extraction_method,model_identifier=excluded.model_identifier,extracted_at=now()"""),records)
        db.execute(text("DELETE FROM document_entities WHERE document_id=:id AND generation<>:g"),params)
        db.execute(text("UPDATE document_entity_runs SET status='ready',truncated=:truncated,extracted_at=now() WHERE document_id=:id AND generation=:g"),dict(params,truncated=truncated))
