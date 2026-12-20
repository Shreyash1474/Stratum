from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from app.db import Session
from app.audit import event
from app.tool_schemas import Strict
from app.classifier import LABELS, metadata
from app.classification_store import queue_record

class Review(Strict):
    category: Literal["hr_policy","financial_report","invoice","procurement","supplier_agreement",
        "legal_contract","cybersecurity_policy","incident_report","compliance_document",
        "operational_report","meeting_minutes","other_unknown"]

def router(principal,owned):
    api=APIRouter(prefix="/api/v1/classification",tags=["classification"])
    @api.get("/model")
    def model_info(user=Depends(principal)):
        return metadata()
    @api.get("/{doc_id}")
    def get(doc_id:UUID,user=Depends(principal)):
        with Session() as db:
            owned(db,doc_id,user)
            row=db.execute(text("SELECT * FROM document_classifications WHERE document_id=:id"),{"id":doc_id}).mappings().first()
            result=dict(row) if row else {"status":"not_classified","document_id":doc_id}
            result["effective_category"]=result.get("manual_category") or result.get("predicted_category")
            result["review_status"]="reviewed" if result.get("manual_category") else "unreviewed"
            return result
    @api.post("/{doc_id}/classify",status_code=202)
    def reclassify(doc_id:UUID,user=Depends(principal)):
        from app.tasks import enqueue_classification
        with Session.begin() as db:
            d=owned(db,doc_id,user,lock=True,write=True)
            if d["status"]!="ready":
                raise HTTPException(409,"Document is not ready")
            g=queue_record(db,doc_id)
            event(db,user["organization_id"],user["user_id"],"classification.requested",doc_id)
        if not enqueue_classification(doc_id,g):
            raise HTTPException(503,"Classification queue unavailable")
        return {"status":"pending","generation":g}
    @api.put("/{doc_id}/review")
    def review(doc_id:UUID,body:Review,user=Depends(principal)):
        with Session.begin() as db:
            d=owned(db,doc_id,user,lock=True,write=True)
            if d["status"]!="ready":
                raise HTTPException(409,"Document is not ready")
            changed=db.execute(text("""UPDATE document_classifications SET manual_category=:category,
                reviewed_by=:uid,reviewed_at=now() WHERE document_id=:id"""),
                {"category":body.category,"uid":user["user_id"],"id":doc_id}).rowcount
            if not changed:
                raise HTTPException(409,"Queue classification first")
            event(db,user["organization_id"],user["user_id"],"classification.reviewed",doc_id)
        return {"review_status":"reviewed","effective_category":body.category}
    return api
