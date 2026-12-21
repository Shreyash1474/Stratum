"""Durable action-bound checkpoints. Read-only replay is fenced; no result bodies stored."""
import time
import json
import hmac
from uuid import uuid4,UUID
from sqlalchemy import text
from app.db import Session
from app.chat_store import identity
from app.agent_policy import verify_action,requires_approval,action_digest
from app.tool_registry import ToolError
from app.agent_graph import AgentRequest,run
from app.llm import Cancelled,ProviderError
from app.workflow_trace import summary

ACTIVE=("ready","awaiting_approval","running")
OWNER="organization_id=:org AND user_id=:uid"
FIELDS="id,tool_name,status,approval_state,attempts,created_at,updated_at,expires_at,error_code,approved_at"

def public(row):
    return {k:row[k] for k in FIELDS.split(",")}

def expire(db,user):
    # Narrow to this authenticated user's checkpoints, including abandoned leases.
    db.execute(text("""UPDATE agent_executions SET status='expired',
        approval_state=CASE WHEN approval_state IN ('awaiting_approval','approved') THEN 'expired' ELSE approval_state END,
        lease_token=NULL,lease_until=NULL,updated_at=now()
        WHERE """+OWNER+""" AND expires_at<=now() AND status IN ('ready','awaiting_approval','running')"""),identity(user))
    db.execute(text("""UPDATE agent_executions SET status='failed',error_code='retry_exhausted',
        lease_token=NULL,lease_until=NULL,updated_at=now() WHERE """+OWNER+
        """ AND status='running' AND attempts>=3 AND lease_until<=now()"""),identity(user))

def row_for(db,user,eid,lock=False):
    row=db.execute(text("SELECT * FROM agent_executions WHERE "+OWNER+" AND id=:id"+(" FOR UPDATE" if lock else "")),
        {**identity(user),"id":eid}).mappings().first()
    if not row:raise ToolError("not_found")
    return dict(row)

def same_action(row,call):
    if not hmac.compare_digest(row["action_digest"],action_digest(row["id"],call)):
        raise ToolError("action_mismatch")

def create(user,call,key,force_approval=False):
    spec,args=verify_action(user,call)
    approval=force_approval or requires_approval(args)
    with Session.begin() as db:
        # Serialize per-user creation, not tool/network execution.
        if not db.execute(text("SELECT 1 FROM memberships WHERE organization_id=:org AND user_id=:uid FOR UPDATE"),
                          identity(user)).scalar_one_or_none():raise ToolError("not_found")
        expire(db,user)
        db.execute(text("DELETE FROM agent_executions WHERE "+OWNER+" AND expires_at<now()-interval '7 days'"),identity(user))
        existing=db.execute(text("SELECT * FROM agent_executions WHERE "+OWNER+" AND request_key=:key"),
            {**identity(user),"key":key}).mappings().first()
        if existing:
            same_action(existing,call)
            if approval and existing["approval_state"]=="not_required":raise ToolError("action_mismatch")
            return public(existing)
        count=db.execute(text("SELECT count(*) FROM agent_executions WHERE "+OWNER+
            " AND status IN ('ready','awaiting_approval','running')"),identity(user)).scalar_one()
        if count>=20:raise ToolError("busy")
        eid=uuid4()
        row=db.execute(text("""INSERT INTO agent_executions(id,organization_id,user_id,request_key,tool_name,action_digest,status,approval_state)
            VALUES(:id,:org,:uid,:key,:name,:digest,:status,:approval) RETURNING """+FIELDS),
            {**identity(user),"id":eid,"key":key,"name":spec.name,"digest":action_digest(eid,call),
             "status":"awaiting_approval" if approval else "ready","approval":"awaiting_approval" if approval else "not_required"}).mappings().one()
        return public(row)

def status(user,eid):
    with Session.begin() as db:
        expire(db,user)
        return public(row_for(db,user,eid))

def inspect(user,eid):
    with Session.begin() as db:
        expire(db,user)
        row=row_for(db,user,eid)
        return {**public(row),"trace":row["execution_trace"]}

def listing(user,limit,offset):
    with Session.begin() as db:
        expire(db,user)
        rows=db.execute(text("SELECT "+FIELDS+" FROM agent_executions WHERE "+OWNER+
            " ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset"),
            {**identity(user),"limit":limit+1,"offset":offset}).mappings().all()
        return {"items":[public(r) for r in rows[:limit]],"has_more":len(rows)>limit}

def decide(user,eid,call,decision):
    # Verify ownership before checking source IDs, to prevent cross-tenant probes.
    status(user,eid)
    if decision=="approve":verify_action(user,call)
    with Session.begin() as db:
        row=row_for(db,user,eid,True);same_action(row,call)
        if row["status"]!="awaiting_approval":raise ToolError("invalid_state")
        state="approved" if decision=="approve" else "rejected"
        updated=db.execute(text("""UPDATE agent_executions SET status=:status,approval_state=:approval,updated_at=now(),
            approved_at=CASE WHEN CAST(:is_approved AS boolean) THEN now() ELSE NULL END
            WHERE id=:id AND expires_at>now() RETURNING """+FIELDS),
            {"id":eid,"status":"ready" if decision=="approve" else "rejected","approval":state,"is_approved":decision=="approve"}).mappings().first()
        if not updated:raise ToolError("invalid_state")
        return public(updated)

def cancel(user,eid):
    status(user,eid)
    with Session.begin() as db:
        row=row_for(db,user,eid,True)
        if row["status"]=="cancelled":return public(row)
        if row["status"] not in ACTIVE:raise ToolError("invalid_state")
        updated=db.execute(text("""UPDATE agent_executions SET status='cancelled',
            approval_state=CASE WHEN approval_state IN ('awaiting_approval','approved') THEN 'cancelled' ELSE approval_state END,
            lease_token=NULL,lease_until=NULL,updated_at=now() WHERE id=:id RETURNING """+FIELDS),
            {"id":eid}).mappings().one()
        return public(updated)

def claim(user,eid,call):
    # Current source permissions must be checked again, even after approval.
    status(user,eid);_,args=verify_action(user,call)
    with Session.begin() as db:
        row=row_for(db,user,eid,True);same_action(row,call)
        if row["status"]=="completed":return None,public(row)
        if row["status"]=="awaiting_approval":raise ToolError("approval_required")
        if row["status"] not in ("ready","running") or row["attempts"]>=3:raise ToolError("invalid_state")
        if requires_approval(args) and row["approval_state"]!="approved":raise ToolError("approval_required")
        if row["approval_state"] not in ("not_required","approved"):raise ToolError("invalid_state")
        lease=uuid4()
        updated=db.execute(text("""UPDATE agent_executions SET status='running',lease_token=:lease,
            lease_until=now()+interval '180 seconds',attempts=attempts+1,updated_at=now()
            WHERE id=:id AND expires_at>now() AND (status='ready' OR lease_until<=now())
            RETURNING """+FIELDS),{"id":eid,"lease":lease}).mappings().first()
        if not updated:raise ToolError("busy")
        return lease,public(updated)

class LeaseCancellation:
    """DB-backed fencing for cancellation or expired ownership, even across processes."""
    def __init__(self,user,eid,lease):
        self.user=user;self.eid=eid;self.lease=lease
    def is_set(self):
        with Session() as db:
            return not bool(db.execute(text("""SELECT 1 FROM agent_executions WHERE """+OWNER+
                """ AND id=:id AND status='running' AND lease_token=:lease AND lease_until>now() AND expires_at>now()
                AND EXISTS (SELECT 1 FROM memberships WHERE organization_id=:org AND user_id=:uid)"""),
                {**identity(self.user),"id":self.eid,"lease":self.lease}).scalar_one_or_none())
    def wait(self,seconds):
        end=time.monotonic()+seconds
        while not self.is_set():
            remaining=end-time.monotonic()
            if remaining<=0:return False
            time.sleep(min(.25,remaining))
        return True

def finish(user,eid,lease,state,error=None,trace=None):
    with Session.begin() as db:
        row=db.execute(text("""UPDATE agent_executions SET status=:status,error_code=:error,execution_trace=CAST(:trace AS jsonb),lease_token=NULL,
            lease_until=NULL,updated_at=now() WHERE """+OWNER+
            """ AND id=:id AND status='running' AND lease_token=:lease AND lease_until>now() AND expires_at>now()
            RETURNING """+FIELDS),{**identity(user),"id":eid,"lease":lease,"status":state,"error":error,"trace":json.dumps(trace) if trace is not None else None}).mappings().first()
        if not row:raise ToolError("cancelled")
        return public(row)

def resume(user,eid,call):
    lease,checkpoint=claim(user,eid,call)
    if lease is None:return {"checkpoint":checkpoint,"replayed":True,"result":None}
    cancellation=LeaseCancellation(user,eid,lease)
    try:
        result=run(user,AgentRequest(route="tool",tool=call),cancel=cancellation,
                   approved=checkpoint["approval_state"]=="approved",execution_id=eid)
        # Check exact output/current access again at checkpoint commit boundary.
        spec,_=verify_action(user,call)
        from app.tool_registry import validate_result
        validate_result(user,spec,result["result"])
        if cancellation.is_set():raise ToolError("cancelled")
        checkpoint=finish(user,eid,lease,"completed",trace=summary(result))
        return {"checkpoint":checkpoint,"replayed":False,"result":result}
    except Exception as exc:
        error=exc.category if isinstance(exc,ToolError) else "cancelled" if isinstance(exc,Cancelled) else "provider_unavailable" if isinstance(exc,ProviderError) else "unavailable"
        # A busy supervisor has not run the action; bounded retry is allowed.
        try:finish(user,eid,lease,"ready" if error=="busy" else "failed",error)
        except ToolError:raise ToolError("cancelled") from None
        if isinstance(exc,ToolError):raise
        raise ToolError(error) from None
