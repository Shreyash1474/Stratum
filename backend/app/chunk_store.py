"""Transactional chunk lifecycle; authorization lives at API/retrieval boundaries."""
import json
from sqlalchemy import text
from app.chunking import Section,Config,build_chunks
from app.db import Session
from app.audit import event

def generate_chunks(doc_id: str, generation: int):
    with Session.begin() as db:
        document=db.execute(text("""UPDATE documents SET chunk_status='chunking',chunk_error=NULL,chunk_updated_at=now()
          WHERE id=:id AND status='ready' AND chunk_generation=:generation AND chunk_status='pending'
          RETURNING organization_id,chunk_strategy,chunk_max_tokens,chunk_overlap"""),
          {"id":doc_id,"generation":generation}).mappings().first()
        if not document:return False
        source=[Section(**dict(r)) for r in db.execute(text("""SELECT position,locator,content FROM document_sections
            WHERE document_id=:id ORDER BY position"""),{"id":doc_id}).mappings()]
    try:
        config=Config(document["chunk_strategy"],document["chunk_max_tokens"],document["chunk_overlap"])
        result=build_chunks(doc_id,source,config)
        with Session.begin() as db:
            active=db.execute(text("""SELECT status,chunk_status,chunk_generation FROM documents WHERE id=:id FOR UPDATE"""),
                                {"id":doc_id}).mappings().first()
            if not active or active["status"]!="ready" or active["chunk_status"]!="chunking" or active["chunk_generation"]!=generation:
                return False
            db.execute(text("DELETE FROM document_chunks WHERE document_id=:id"),{"id":doc_id})
            statement=text("""INSERT INTO document_chunks(id,document_id,parent_id,kind,position,strategy,content,content_hash,token_count,char_count,token_count_method,provenance)
                   VALUES(:id,:doc,:parent_id,:kind,:position,:strategy,:content,:content_hash,:token_count,:char_count,:token_count_method,CAST(:provenance AS jsonb))""")
            for kind in ("parent","child"):
                rows=[{**r,"doc":doc_id,"provenance":json.dumps(r["provenance"])} for r in result if r["kind"]==kind]
                if rows:
                    db.execute(statement,rows)
            count=sum(c["kind"]=="child" for c in result)
            db.execute(text("""UPDATE documents SET chunk_status='ready',chunk_count=:n,chunk_error=NULL,chunk_updated_at=now()
                  WHERE id=:id"""),{"id":doc_id,"n":count})
            event(db,document["organization_id"],None,"document.chunked",doc_id)
        return True
    except Exception as exc:
        # Error messages never include source text. Detailed error class is useful for triage.
        with Session.begin() as db:
            changed=db.execute(text("""UPDATE documents SET chunk_status='failed',chunk_count=0,chunk_error=:error,chunk_updated_at=now()
                WHERE id=:id AND chunk_generation=:generation AND chunk_status='chunking'"""),
                {"id":doc_id,"generation":generation,"error":f"Chunking failed ({type(exc).__name__})"}).rowcount
            if changed:event(db,document["organization_id"],None,"document.chunk_failed",doc_id)
        return False
