"""Server-owned, user-private report snapshots; no client supplied results."""
import json
from uuid import UUID, uuid4
from datetime import datetime, timezone
from sqlalchemy import text
from app.db import Session
from app.chat_store import identity, conversation, valid_sources, preview
from app.tool_registry import authorized_document, ToolError, require_membership
from app.analytics_schemas import FinanceResult
from app.audit import event
from app.report_format import markdown,numerical_csv

OWNER="organization_id=:org AND user_id=:uid"
def fail():raise ToolError("not_found")

def check_refs(user, refs, db):
    if not refs:fail()
    for ref in refs:
        row=authorized_document(user,UUID(str(ref["document_id"])),db)
        if row["status"]!="ready" or row["version"]!=ref["version"] or row["sha256"]!=ref["sha256"]:
            fail()

def metadata(report):
    return {k:report[k] for k in ("report_id","report_type","title","analysis_execution_id","generated_at")}

def base(kind,execution_id,title,request,summary,findings,citations,limitations,review,models,calc=None,details=None):
    return {"report_id":str(uuid4()),"report_type":kind,"title":title,"analysis_execution_id":str(execution_id),
            "generated_at":datetime.now(timezone.utc).isoformat(),"request_description":request,
            "executive_summary":summary,"findings":findings,"citations":citations,
            "supporting_evidence":details if details is not None else citations,
            "numerical_calculations":calc,"limitations":limitations,"items_requiring_review":review,
            "model_identifiers":models}

def persist(user, report, refs, vectors=()):
    refs=list({str(r["document_id"]):r for r in refs}.values())
    if not refs or len(refs)>40 or len(vectors)>100:raise ToolError("invalid_data","report_source_limit")
    payload=json.dumps(report,ensure_ascii=False,allow_nan=False)
    if len(payload.encode())>1_000_000:raise ToolError("invalid_data","report_size_limit")
    if vectors and not valid_sources(user,vectors):fail()
    with Session.begin() as db:
        if not db.execute(text("SELECT 1 FROM memberships WHERE organization_id=:org AND user_id=:uid FOR UPDATE"),identity(user)).scalar_one_or_none():fail()
        check_refs(user,refs,db)
        db.execute(text("DELETE FROM business_reports WHERE "+OWNER+" AND expires_at<=now()"),identity(user))
        existing=db.execute(text("SELECT id FROM business_reports WHERE "+OWNER+" AND report_type=:kind AND execution_id=:execution"),
            {**identity(user),"kind":report["report_type"],"execution":UUID(report["analysis_execution_id"])}).scalar_one_or_none()
        if existing:return str(existing)
        if db.execute(text("SELECT count(*) FROM business_reports WHERE "+OWNER),identity(user)).scalar_one()>=50:
            raise ToolError("invalid_data","report_limit_delete_old_reports")
        rid=UUID(report["report_id"])
        db.execute(text("""INSERT INTO business_reports(id,organization_id,user_id,report_type,execution_id,payload,vector_ids)
          VALUES(:id,:org,:uid,:kind,:execution,CAST(:payload AS jsonb),CAST(:vectors AS jsonb))"""),
          {**identity(user),"id":rid,"kind":report["report_type"],"execution":UUID(report["analysis_execution_id"]),
           "payload":payload,"vectors":json.dumps(list(map(str,vectors)))})
        for ref in refs:
            db.execute(text("""INSERT INTO business_report_sources(report_id,document_id,version,sha256)
             VALUES(:id,:doc,:version,:sha)"""),{"id":rid,"doc":UUID(str(ref["document_id"])),"version":ref["version"],"sha":ref["sha256"]})
        event(db,user["organization_id"],user["user_id"],"report.create")
    return str(rid)

def from_finance(user,args,execution):
    calc=FinanceResult.model_validate(execution["result"]).model_dump(mode="json")
    src=calc["source"]; find=[f'{p["label"]}: {p["value"]} {calc["unit"]}' for p in calc["results"]]
    report=base("financial_analysis",execution["execution_id"],"Financial analysis — "+calc["operation"].replace("_"," "),
        json.dumps(args,ensure_ascii=False),f'{calc["selected_rows"]} selected rows; {len(find)} returned result groups.',
        find,[src],calc["limitations"]+calc["warnings"],calc["warnings"],[],calc=calc,details=calc["results"])
    return persist(user,report,[src])

def from_clauses(user,body,result):
    refs=[d["source"] for d in result["documents"]]
    findings=[];review=[];citations=[]
    for row in result["comparison"]:
        if not any(c["evidence"] for c in row["cells"]):continue
        entry=row["field"]+": "+row["status"]
        findings.append(entry)
        if row["status"] not in {"matching_wording","evidence_supports_requirement","evidence_found","metadata_only"}:review.append(entry)
        for c in row["cells"]:
            for e in c["evidence"]:
                citations.append({**e["source"],"quote":e["quote"],"field":row["field"],"method":e["method"]})
    kind="policy_comparison" if body.mode=="policy" else "contract_comparison"
    models=[result["model_usage"]] if result["model_usage"] else []
    report=base(kind,result["execution_id"],kind.replace("_"," ").title(),
        "Compare selected authorized versions: "+", ".join(d["title"] for d in refs),
        f'{len(refs)} selected documents; {len(findings)} fields with evidence; {len(review)} review items.',
        findings,citations or refs,result["limitations"],review,models,details=result["comparison"])
    return persist(user,report,refs)

def from_turn(user,cid,tid,kind):
    from app.retrieval import current_rows
    with Session() as db:
        conversation(db,user,cid)
        row=db.execute(text("SELECT question,response,source_ids FROM conversation_turns WHERE id=:id AND conversation_id=:cid"),
                       {"id":tid,"cid":cid}).mappings().first()
        if not row:fail()
    r=row["response"];vectors=row["source_ids"]
    if r["status"] not in {"answered","partially_answered"} or not r["citations"] or not vectors:
        raise ToolError("invalid_data","cited_answer_required")
    if not valid_sources(user,vectors):fail()
    current=current_rows(user,None,vectors,{"include_history":True})
    if {str(x["vector_id"]) for x in current}!=set(map(str,vectors)):fail()
    refs=[]
    with Session() as db:
        for did in set(str(x["document_id"]) for x in current):
            src=authorized_document(user,UUID(did),db)
            refs.append({"document_id":did,"version":src["version"],"sha256":src["sha256"],"title":src["filename"],"locator":"Retrieved evidence"})
    if kind=="document_intelligence" and len(refs)!=1:raise ToolError("invalid_data","single_document_answer_required")
    if kind=="cross_document_research" and len({c["document_id"] for c in r["citations"]})<2:raise ToolError("invalid_data","multiple_document_answer_required")
    for c in r["citations"]:preview(user,UUID(c["citation_id"]))
    citations=[{**c,"locator":"; ".join(s["locator"] for s in c["provenance"]["sources"]),"quote":c["source_excerpt"]} for c in r["citations"]]
    report=base(kind,tid,kind.replace("_"," ").title(),row["question"],r["answer"],[r["answer"]],
        citations,r["limitations"],["Review partial answer"] if r["status"]=="partially_answered" else [],
        [{"provider":r["provider"],"model":r["model"],"usage":r.get("usage",{}),"prompt_version":r.get("prompt_version")}],
        details=r["evidence_supplied"])
    return persist(user,report,refs,vectors)

def read(user,rid):
    with Session() as db:
        row=db.execute(text("SELECT payload,vector_ids FROM business_reports WHERE "+OWNER+" AND id=:id AND expires_at>now()"),
                       {**identity(user),"id":rid}).mappings().first()
        if not row:fail()
        refs=list(db.execute(text("SELECT document_id,version,sha256 FROM business_report_sources WHERE report_id=:id"),{"id":rid}).mappings())
        check_refs(user,refs,db)
        if row["vector_ids"] and not valid_sources(user,row["vector_ids"]):fail()
        return row["payload"]

def listing(user):
    require_membership(user)
    with Session() as db:
        ids=list(db.execute(text("SELECT id FROM business_reports WHERE "+OWNER+" AND expires_at>now() ORDER BY created_at DESC LIMIT 50"),identity(user)).scalars())
    out=[]
    for rid in ids:
        try:out.append(metadata(read(user,rid)))
        except ToolError as e:
            if e.category!="not_found":raise
    return out

def remove(user,rid):
    require_membership(user)
    with Session.begin() as db:
        if not db.execute(text("DELETE FROM business_reports WHERE "+OWNER+" AND id=:id"),{**identity(user),"id":rid}).rowcount:fail()
        event(db,user["organization_id"],user["user_id"],"report.delete")
    return {"status":"deleted"}

def export(user,rid,fmt):
    report=read(user,rid)
    if fmt=="json":body=json.dumps(report,ensure_ascii=False,indent=2);media="application/json"
    elif fmt=="md":body=markdown(report);media="text/markdown"
    else:
        try:body=numerical_csv(report)
        except ValueError as e:raise ToolError("invalid_data",str(e)) from None
        media="text/csv"
    # Recheck after rendering, immediately before sending export bytes.
    read(user,rid)
    with Session.begin() as db:event(db,user["organization_id"],user["user_id"],"report.export")
    return body,media
