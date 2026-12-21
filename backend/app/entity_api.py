from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import text
from app.db import Session
from app.audit import event
from app.tool_schemas import Strict
from app.entities import TYPES,MODEL,RULES
from app.entity_store import queue_record

class Review(Strict):
    status:Literal["confirmed","rejected","unreviewed"]

def router(principal,owned,acl):
    api=APIRouter(prefix="/api/v1/entities",tags=["entities"])
    @api.get("/model")
    def model(user=Depends(principal)):
        return {"model":MODEL,"rules":RULES,"types":TYPES,"offsets":"zero-based, end-exclusive Unicode characters in parsed section"}
    @api.get("/{doc_id}")
    def list_entities(doc_id:UUID,entity_type:str|None=None,q:str=Query("",max_length=100),
                      limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0,le=3000),user=Depends(principal)):
        if entity_type and entity_type not in TYPES:raise HTTPException(422,"Unknown entity type")
        with Session() as db:
            owned(db,doc_id,user)
            params={"id":doc_id,"org":user["organization_id"],"uid":user["user_id"],"type":entity_type or "",
                    "q":q.casefold(),"limit":limit,"offset":offset}
            # ACL repeated in the entity query to avoid stale grant checks between statements.
            run=db.execute(text("SELECT r.* FROM document_entity_runs r JOIN documents d ON d.id=r.document_id WHERE d.id=:id AND "+acl()),params).mappings().first()
            if not run:return {"status":"not_extracted","items":[],"total":0}
            if run["status"]!="ready":return {**dict(run),"items":[],"total":0}
            condition=""" FROM document_entities e JOIN documents d ON d.id=e.document_id
              JOIN document_entity_runs r ON r.document_id=d.id AND r.generation=e.generation AND r.status='ready'
              WHERE d.id=:id AND """+acl()+""" AND (CAST(:type AS text)='' OR e.entity_type=CAST(:type AS text))
              AND (CAST(:q AS text)='' OR strpos(lower(e.normalized_value),CAST(:q AS text))>0 OR strpos(lower(e.original_text),CAST(:q AS text))>0)"""
            total=db.execute(text("SELECT count(*)"+condition),params).scalar_one()
            items=[dict(r) for r in db.execute(text("SELECT e.*"+condition+" ORDER BY e.section_position,e.start_offset,e.id LIMIT :limit OFFSET :offset"),params).mappings()]
            return {**dict(run),"items":items,"total":total}
    @api.post("/{doc_id}/extract",status_code=202)
    def reextract(doc_id:UUID,user=Depends(principal)):
        from app.tasks import enqueue_entities
        with Session.begin() as db:
            d=owned(db,doc_id,user,lock=True,write=True)
            if d["status"]!="ready":raise HTTPException(409,"Document is not ready")
            g=queue_record(db,doc_id)
            event(db,user["organization_id"],user["user_id"],"entities.requested",doc_id)
        if not enqueue_entities(doc_id,g):raise HTTPException(503,"Entity queue unavailable")
        return {"status":"pending","generation":g}
    @api.put("/{doc_id}/{entity_id}/review")
    def review(doc_id:UUID,entity_id:UUID,body:Review,user=Depends(principal)):
        with Session.begin() as db:
            owned(db,doc_id,user,lock=True,write=True)
            changed=db.execute(text("""UPDATE document_entities e SET review_status=:status,reviewed_by=:uid,reviewed_at=now()
               FROM document_entity_runs r WHERE e.id=:eid AND e.document_id=:id AND r.document_id=e.document_id
               AND r.generation=e.generation AND r.status='ready'"""),
                {"status":body.status,"uid":user["user_id"],"eid":entity_id,"id":doc_id}).rowcount
            if not changed:raise HTTPException(404,"Entity not found")
            event(db,user["organization_id"],user["user_id"],"entities.reviewed",doc_id)
        return {"status":body.status}
    return api
