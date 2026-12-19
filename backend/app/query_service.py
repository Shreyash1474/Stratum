"""Authorized query analysis; bounded model call with existing consent and daily quota."""
import json,os,time
from datetime import datetime,timezone,timedelta
from sqlalchemy import text
from pydantic import ValidationError
from app.db import Session
from app.retrieval import current_rows
from app import chat_store
from app.llm import Config,Gateway,ProviderError,check_cancel
from app.query_intelligence import normalize,detect,needs_model,explicit_linked_query,make_plan,validate_proposal,Intent,SYSTEM,PROPOSAL_SCHEMA

def history_guard(user,cid,refs,external=False):
    if not refs:return
    with Session() as db:chat_store.conversation(db,user,cid)
    rows=current_rows(user,None,refs,{"include_history":False})
    if set(refs)!={str(row["vector_id"]) for row in rows}:raise chat_store.ScopeChanged()
    if external and (not chat_store.external_allowed(user) or any(row["visibility"]!="organization" for row in rows)):
        raise chat_store.ScopeChanged()

def context_for(user,cid,external):
    if not cid:return [],[]
    with Session() as db:
        chat_store.conversation(db,user,cid)
        rows=list(db.execute(text("""SELECT question,source_ids,created_at FROM conversation_turns
           WHERE conversation_id=:cid ORDER BY created_at DESC,id DESC LIMIT 2"""),{"cid":cid}).mappings())
    prior=[];refs=[]
    cutoff=datetime.now(timezone.utc)-timedelta(minutes=60)
    for r in rows:
        # Do not skip a redacted/expired/latest unsupported turn to reach unrelated old history.
        ids=list(map(str,r["source_ids"]))
        if not ids or r["created_at"]<cutoff:break
        try:history_guard(user,cid,ids,external)
        except chat_store.ScopeChanged:break
        q=normalize(r["question"])
        if len(q)>400:break
        prior.append(q);refs.extend(ids)
    return list(reversed(prior)),list(dict.fromkeys(refs))

def analyze(user,question,conversation_id=None,use_history=False,allow_external=False,use_model=True,cancel=None):
    start=time.perf_counter();check_cancel(cancel)
    max_sub=max(2,min(4,int(os.getenv("QUERY_MAX_SUBQUESTIONS","4"))))
    q=normalize(question)
    if not q or len(question)>1000:raise ValueError("invalid query")
    if conversation_id:
        with Session() as db:chat_store.conversation(db,user,conversation_id)
    intent=detect(q);prior=[];refs=[];proposal=None;usage={};model=None;status="not_needed"
    if needs_model(intent) and not explicit_linked_query(q):
        status="disabled"
        if use_model:
            cfg=Config()
            if not cfg.status()["configured"]:status="not_configured"
            elif cfg.external and (not allow_external or not chat_store.external_allowed(user)):status="consent_required"
            else:
                if intent==Intent.follow_up and use_history:
                    prior,refs=context_for(user,conversation_id,cfg.external)
                if intent==Intent.follow_up and not prior:status="history_unavailable"
                else:
                    def before(active):
                        check_cancel(cancel)
                        if cfg.external and (not allow_external or not chat_store.external_allowed(user)):raise chat_store.ScopeChanged()
                        history_guard(user,conversation_id,refs,cfg.external)
                        chat_store.reserve(active)
                    prompt=json.dumps({"query":q,"prior_user_questions":prior,"maximum_subquestions":max_sub},ensure_ascii=False)
                    try:
                        gateway=Gateway(cfg)
                        raw,usage=gateway.generate(SYSTEM,prompt,PROPOSAL_SCHEMA,cancel,before)
                        proposal=validate_proposal(raw,q,prior,max_sub)
                        history_guard(user,conversation_id,refs,cfg.external)
                        model=gateway.current.model;status="validated"
                    except chat_store.ScopeChanged:raise
                    except (ValidationError,ValueError,TypeError,KeyError):
                        history_guard(user,conversation_id,refs,cfg.external)
                        status="invalid_proposal";proposal=None
                    except ProviderError as exc:status=str(exc);proposal=None
    plan=make_plan(question,proposal,max_sub,status,len(prior))
    plan.model=model;plan.usage=usage;plan.elapsed_ms=(time.perf_counter()-start)*1000
    return plan,refs if plan.history_used else []
