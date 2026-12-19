"""Tenant/user-private conversation storage and current-source checks."""
import json
from uuid import uuid4
from sqlalchemy import text
from app.db import Session
from app.retrieval import current_rows
from app.context import parent_rows
from app.grounding import normalized
from app.llm import ProviderError,check_cancel

class NotFound(ValueError):pass
class ScopeChanged(ValueError):pass

def identity(user):return {"org":user["organization_id"],"uid":user["user_id"]}
def conversation(db,user,cid,lock=False):
    r=db.execute(text("""SELECT id,title,created_at,updated_at FROM conversations
      WHERE id=:id AND organization_id=:org AND user_id=:uid AND EXISTS(
        SELECT 1 FROM memberships WHERE organization_id=:org AND user_id=:uid)"""+(" FOR UPDATE" if lock else "")),
      {**identity(user),"id":cid}).mappings().first()
    if not r:raise NotFound()
    return dict(r)

def create(user,title):
    cid=uuid4()
    with Session.begin() as db:
        db.execute(text("INSERT INTO conversations(id,organization_id,user_id,title) VALUES(:id,:org,:uid,:title)"),
                   {**identity(user),"id":cid,"title":title})
    return {"id":cid,"title":title}

def list_conversations(user):
    with Session() as db:
        return [dict(r) for r in db.execute(text("""SELECT id,title,created_at,updated_at FROM conversations
          WHERE organization_id=:org AND user_id=:uid ORDER BY updated_at DESC,id LIMIT 100"""),identity(user)).mappings()]

def rename(user,cid,title):
    with Session.begin() as db:
        conversation(db,user,cid,True)
        db.execute(text("UPDATE conversations SET title=:title,updated_at=now() WHERE id=:id"),{"id":cid,"title":title})
    return {"id":cid,"title":title}

def remove(user,cid):
    with Session.begin() as db:
        conversation(db,user,cid,True)
        db.execute(text("DELETE FROM conversations WHERE id=:id"),{"id":cid})
    return {"status":"deleted"}

def external_allowed(user):
    with Session() as db:
        return bool(db.execute(text("""SELECT o.external_generation_allowed FROM organizations o JOIN memberships m
              ON m.organization_id=o.id WHERE o.id=:org AND m.user_id=:uid"""),identity(user)).scalar_one_or_none())

def reserve(cfg):
    with Session.begin() as db:
        row=db.execute(text("""INSERT INTO llm_provider_daily_usage(day,provider,requests)
          VALUES((now() AT TIME ZONE 'UTC')::date,:provider,1)
          ON CONFLICT(day,provider) DO UPDATE SET requests=llm_provider_daily_usage.requests+1
          WHERE llm_provider_daily_usage.requests<:limit
          RETURNING requests"""),{"limit":cfg.daily_limit,"provider":cfg.provider}).scalar_one_or_none()
        if row is None:raise ProviderError("daily_limit")

def used_requests(cfg):
    with Session() as db:
        return db.execute(text("""SELECT requests FROM llm_provider_daily_usage
          WHERE day=(now() AT TIME ZONE 'UTC')::date AND provider=:provider"""),
          {"provider":cfg.provider}).scalar_one_or_none() or 0

def valid_sources(user,ids):
    return set(map(str,ids))=={str(r["vector_id"]) for r in current_rows(user,None,ids,{"include_history":True})}

def revalidate(user,evidence,external=False,filters=None):
    ids=[str(e["vector_id"]) for e in evidence]
    filters=filters if filters is not None else {"include_history":True}
    rows=current_rows(user,None,ids,filters)
    by_id={str(r["vector_id"]):r for r in rows}
    if set(ids)!=set(by_id):raise ScopeChanged()
    parents=parent_rows(user,None,rows,filters)
    for e in evidence:
        r=by_id[str(e["vector_id"])]
        source=parents.get(str(e["vector_id"])) if e.get("expanded") else r
        if r["version"]!=e["version"] or str(r["document_id"])!=str(e["document_id"]) or not source or source["content"]!=e["content"] or source["provenance"]!=e["provenance"]:
            raise ScopeChanged()
        if external and r["visibility"]!="organization":raise ScopeChanged()
    if external and not external_allowed(user):raise ScopeChanged()

def history(user,cid,limit=30):
    with Session() as db:
        meta=conversation(db,user,cid)
        rows=[dict(r) for r in db.execute(text("""SELECT id,question,response,source_ids,created_at FROM conversation_turns
          WHERE conversation_id=:id ORDER BY created_at DESC,id DESC LIMIT :limit"""),{"id":cid,"limit":limit}).mappings()]
    turns=[]
    for r in reversed(rows):
        if not valid_sources(user,r.pop("source_ids")):
            r={"id":r["id"],"created_at":r["created_at"],"redacted":True}
        turns.append(r)
    return {**meta,"turns":turns}

def save(user,cid,question,response,evidence,cancel,extra_source_ids=()):
    check_cancel(cancel)
    ids=list(dict.fromkeys([str(e["vector_id"]) for e in evidence]+list(map(str,extra_source_ids))))
    if not valid_sources(user,ids):raise ScopeChanged()
    tid=uuid4()
    with Session.begin() as db:
        conversation(db,user,cid,True)
        check_cancel(cancel)
        db.execute(text("""INSERT INTO conversation_turns(id,conversation_id,question,response,source_ids)
          VALUES(:id,:cid,:question,CAST(:r AS jsonb),CAST(:s AS jsonb))"""),
          {"id":tid,"cid":cid,"question":question,"r":json.dumps(response,default=str),"s":json.dumps(ids)})
        for c in response["citations"]:
            db.execute(text("INSERT INTO chat_citations(id,turn_id,citation) VALUES(:id,:tid,CAST(:c AS jsonb))"),
                       {"id":c["citation_id"],"tid":tid,"c":json.dumps(c,default=str)})
        db.execute(text("UPDATE conversations SET updated_at=now() WHERE id=:id"),{"id":cid})
    return {"conversation_id":cid,"turn_id":tid,**response}

def preview(user,cid):
    with Session() as db:
        row=db.execute(text("""SELECT cc.citation,t.source_ids FROM chat_citations cc
          JOIN conversation_turns t ON t.id=cc.turn_id JOIN conversations c ON c.id=t.conversation_id
          WHERE cc.id=:id AND c.organization_id=:org AND c.user_id=:uid"""),
          {**identity(user),"id":cid}).mappings().first()
    if not row or not valid_sources(user,row["source_ids"]):raise NotFound()
    c=row["citation"]
    rows=current_rows(user,None,[c["vector_id"]],{"include_history":True})
    if len(rows)!=1:raise NotFound()
    r=rows[0]
    source=parent_rows(user,None,rows,{"include_history":True}).get(c["vector_id"]) if c["parent_id"] else r
    if not source or (c["parent_id"] and str(source["parent_id"])!=c["parent_id"]) or str(r["document_id"])!=c["document_id"] or r["version"]!=c["version"] or source["provenance"]!=c["provenance"] or normalized(c["source_excerpt"]) not in normalized(source["content"]):
        raise NotFound()
    return {**c,"content":source["content"]}
