"""Authorized masked section preview and full parsed-text JSON export."""
from typing import Literal
from uuid import UUID
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from sqlalchemy import text
from app.db import Session
from app.audit import event
from app.tool_schemas import Strict
from app.privacy import TYPES, VERSION, MODEL, MAX_CHARS, MAX_TEXT_CHARS, PrivacyError, detect_many, redact, custom_labels

Kind = Literal["email","phone","person","government_id","bank_account","payment_card","custom_id"]

class Selection(Strict):
    types:list[Kind]=Field(default_factory=lambda:list(TYPES),min_length=1,max_length=len(TYPES))

def router(principal,owned):
    api=APIRouter(prefix="/api/v1/privacy",tags=["privacy"])

    @api.get("/policy")
    def policy(user=Depends(principal)):
        try:labels=custom_labels()
        except PrivacyError:raise HTTPException(503,"privacy_configuration_invalid") from None
        return {"rules":VERSION,"model":MODEL,"types":TYPES,"custom_labels":labels,
                "external_policy":"block_on_detection_or_scan_failure","maximum_characters":MAX_CHARS,"maximum_section_characters":MAX_TEXT_CHARS,
                "limitations":"Best effort, English name model and supported identifier patterns only."}

    def snapshot(user,doc_id):
        with Session() as db:
            if not db.execute(text("SELECT 1 FROM memberships WHERE user_id=:uid AND organization_id=:org"),
                              {"uid":user["user_id"],"org":user["organization_id"]}).scalar_one_or_none():
                raise HTTPException(404,"Document not found")
            d=owned(db,doc_id,user)
            if d["status"]!="ready":raise HTTPException(409,"document_not_ready")
            rows=[dict(r) for r in db.execute(text("""SELECT position,left(content,120001) AS content
                FROM document_sections WHERE document_id=:id ORDER BY position LIMIT 241"""),{"id":doc_id}).mappings()]
            if not rows or len(rows)>240 or sum(len(r["content"]) for r in rows)>MAX_CHARS:
                raise HTTPException(422,"privacy_scope_exceeds_limit")
            return d["version"],rows

    def representation(doc_id,body,user,export):
        version,rows=snapshot(user,doc_id)
        try:
            kinds=tuple(dict.fromkeys(body.types))
            hits=detect_many([r["content"] for r in rows],kinds)
        except PrivacyError as exc:
            raise HTTPException(422 if str(exc)=="privacy_scope_exceeds_limit" else 503,str(exc)) from None
        counts=Counter(h.kind for group in hits for h in group)
        sections=[{"position":r["position"],"content":redact(r["content"],group),
                   "detections":dict(Counter(h.kind for h in group))} for r,group in zip(rows,hits)]
        # No raw filenames, sheet names, underlying bytes or original span values in response.
        if snapshot(user,doc_id)!=(version,rows):raise HTTPException(409,"scope_changed")
        with Session.begin() as db:
            owned(db,doc_id,user,lock=True)
            # A fresh statement after any lock wait observes committed revocation.
            owned(db,doc_id,user)
            if not db.execute(text("SELECT 1 FROM memberships WHERE user_id=:uid AND organization_id=:org"),
                              {"uid":user["user_id"],"org":user["organization_id"]}).scalar_one_or_none():
                raise HTTPException(404,"Document not found")
            event(db,user["organization_id"],user["user_id"],"privacy.export" if export else "privacy.preview",doc_id)
        return {"document_id":str(doc_id),"version":version,"rules":VERSION,"model":MODEL,
                "selected_types":kinds,"counts":dict(counts),"sections":sections,
                "scope":"all parsed sections within limits; original file unchanged",
                "limitations":"Not anonymization. Undetected or unselected sensitive data may remain."}

    @api.post("/{doc_id}/preview")
    def preview(doc_id:UUID,body:Selection,user=Depends(principal)):
        return representation(doc_id,body,user,False)

    @api.post("/{doc_id}/export")
    def export(doc_id:UUID,body:Selection,user=Depends(principal)):
        import json
        result=representation(doc_id,body,user,True)
        return Response(json.dumps(result,ensure_ascii=False,indent=2),media_type="application/json",
                        headers={"Content-Disposition":f'attachment; filename="stratum-redacted-{doc_id}.json"',
                                 "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    return api
