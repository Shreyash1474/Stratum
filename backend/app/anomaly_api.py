"""Authorized, bounded anomaly investigation. No hosted inference, no source mutation."""
import hashlib
from threading import Lock
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import text
from app.db import Session
from app.audit import event
from app.tool_schemas import Strict
from app.tool_registry import authorized_document,ToolError
from app.anomaly_features import InputError,parse,MAX_ROWS
from app.anomaly_data import COLUMNS
from app.anomaly_model import metadata,active,evaluate_rows
from app.storage import read
from app.parsing import validate

LOCK=Lock()
class Request(Strict):
    document_id:UUID
    model:Literal["robust_statistics","isolation_forest"]|None=None
    review_level:Literal["more","default","fewer"]="default"

class Review(Request):
    source_row:int=Field(ge=2,le=MAX_ROWS+1)
    model_version:str=Field(min_length=1,max_length=160)
    status:Literal["pending_review","reviewed","expected_variation","requires_investigation","resolved"]

def authorize(user,document_id,db=None):
    try:return authorized_document(user,document_id,db)
    except ToolError:raise HTTPException(404,"Document not found") from None

def snapshot(user,body):
    d=authorize(user,body.document_id)
    if d["status"]!="ready" or d["format"]!="csv":raise HTTPException(422,"ready_transaction_csv_required")
    try:
        raw=read(d["storage_driver"],d["organization_id"],d["id"])
        if hashlib.sha256(raw).hexdigest()!=d["sha256"]:raise HTTPException(409,"scope_changed")
        validate(d["filename"],raw)
        rows=parse(raw)
    except InputError as e:raise HTTPException(422,str(e)) from None
    except HTTPException:raise
    except Exception:raise HTTPException(422,"transaction_source_unavailable") from None
    return d,rows

def compute(rows,body):
    if not LOCK.acquire(blocking=False):raise HTTPException(429,"anomaly_inference_busy")
    try:return evaluate_rows(rows,body.model,body.review_level)
    except Exception:raise HTTPException(503,"anomaly_model_unavailable") from None
    finally:LOCK.release()

def router(principal,owned):
    api=APIRouter(prefix="/api/v1/ml",tags=["machine learning"])

    @api.get("/models")
    def models(user=Depends(principal)):
        from app.classifier import metadata as classifier_metadata
        try:
            info=metadata()
            selected=active(info)
            entries={k:{**v,"status":"registered","active":k==selected} for k,v in info["models"].items()}
            return {"anomaly":{**info,"models":entries,"active_model":selected,"columns":COLUMNS,"maximum_rows":MAX_ROWS},
                    "classification":classifier_metadata()}
        except Exception:raise HTTPException(503,"model_registry_unavailable") from None

    def check(db,user,doc,d,write=False):
        locked=owned(db,doc,user,lock=True,write=write)
        fresh=authorize(user,doc,db)
        if fresh!=d or locked["status"]!="ready":raise HTTPException(409,"scope_changed")
        return locked

    @api.post("/anomalies")
    def analyze(body:Request,user=Depends(principal)):
        d,rows=snapshot(user,body)
        result=compute(rows,body)
        with Session.begin() as db:
            locked=check(db,user,body.document_id,d)
            reviews={r["source_row"]:r["status"] for r in db.execute(text("""SELECT source_row,status FROM anomaly_reviews
                 WHERE document_id=:d AND document_version=:v AND model_version=:m"""),
                {"d":body.document_id,"v":d["version"],"m":result["model_version"]}).mappings()}
            event(db,user["organization_id"],user["user_id"],"anomaly.analyze",body.document_id)
        result["source"]={"document_id":str(d["id"]),"title":d["filename"],"version":d["version"],"sha256":d["sha256"]}
        result["can_review"]=locked["owner_id"]==user["user_id"]
        for item in result["results"]:
            item["source_locator"]=f"CSV row {item['row']}"
            item["review_status"]=reviews.get(item["row"],"pending_review" if item["flagged"] else "not_flagged")
        return result

    @api.put("/anomalies/review")
    def review(body:Review,user=Depends(principal)):
        # Require current owner access before spending inference resources.
        with Session() as db:
            owned(db,body.document_id,user,write=True)
        d,rows=snapshot(user,body)
        result=compute(rows,body)
        if result["model_version"]!=body.model_version:raise HTTPException(409,"model_version_changed")
        if not any(r["row"]==body.source_row and r["flagged"] for r in result["results"]):
            raise HTTPException(422,"flagged_transaction_required")
        with Session.begin() as db:
            check(db,user,body.document_id,d,write=True)
            db.execute(text("""INSERT INTO anomaly_reviews(document_id,document_version,model_version,source_row,status,reviewed_by)
               VALUES(:d,:v,:m,:r,:s,:u) ON CONFLICT(document_id,document_version,model_version,source_row)
               DO UPDATE SET status=excluded.status,reviewed_by=excluded.reviewed_by,reviewed_at=now()"""),
               {"d":body.document_id,"v":d["version"],"m":body.model_version,"r":body.source_row,"s":body.status,"u":user["user_id"]})
            event(db,user["organization_id"],user["user_id"],"anomaly.review",body.document_id)
        return {"row":body.source_row,"status":body.status,"model_version":body.model_version}
    return api
