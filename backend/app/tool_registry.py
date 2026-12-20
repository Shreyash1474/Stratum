"""Application-owned allowlist, typed outputs and current tenant/document authorization."""
from dataclasses import dataclass
from typing import Callable
import hashlib
import json
import time
from pydantic import BaseModel,ValidationError
from app.tool_schemas import (DocumentArgs,SectionArgs,SearchArgs,RangeArgs,AggregateArgs,
    DocumentResult,SectionsResult,Section,SearchResult,SearchHit,RangeResult,AggregateResult,Source,ToolCall)

from app.analytics_schemas import AnalyticsSource,FinanceArgs,FinanceResult,TableResult,WorkbookResult

class ToolError(ValueError):
    def __init__(self,category,reason=None):
        self.category=category
        self.reason=reason
        super().__init__(category)

@dataclass(frozen=True)
class ToolSpec:
    name:str
    description:str
    input_type:type[BaseModel]
    output_type:type[BaseModel]
    handler:Callable
    worker:str
    timeout_seconds:int=30
    max_input_bytes:int=4096
    permission:str="document:read"
    operation:str="read"
    side_effect:str="none"
    approval:str="not_required"
    def public(self):
        return {"name":self.name,"description":self.description,"worker":self.worker,
            "input_schema":self.input_type.model_json_schema(),"output_schema":self.output_type.model_json_schema(),
            "permission":self.permission,"operation":self.operation,"side_effect":self.side_effect,
            "approval":self.approval,"timeout_seconds":self.timeout_seconds,"max_input_bytes":self.max_input_bytes,
            "errors":["invalid_arguments","not_found","scope_changed","invalid_data","timeout","unavailable"]}

def authorized_document(user,doc_id,db=None):
    from sqlalchemy import text
    from app.db import Session
    if db is None:
        with Session() as session:return authorized_document(user,doc_id,session)
    row=db.execute(text("""SELECT d.id,d.filename,d.department,d.format,d.status,d.version,d.sha256,
        d.storage_driver,d.organization_id
        FROM documents d WHERE d.id=:id AND d.organization_id=:org
        AND EXISTS(SELECT 1 FROM memberships m WHERE m.organization_id=d.organization_id AND m.user_id=:uid)
        AND (d.visibility='organization' OR d.owner_id=:uid OR EXISTS(
        SELECT 1 FROM document_access_rules a WHERE a.document_id=d.id AND a.user_id=:uid))"""),
        {"id":doc_id,"org":user["organization_id"],"uid":user["user_id"]}).mappings().first()
    if not row:raise ToolError("not_found")
    return dict(row)

def require_membership(user):
    from sqlalchemy import text
    from app.db import Session
    with Session() as db:
        if not db.execute(text("SELECT 1 FROM memberships WHERE organization_id=:org AND user_id=:uid"),
            {"org":user["organization_id"],"uid":user["user_id"]}).scalar_one_or_none():
            raise ToolError("not_found")

def source(row,locator):
    return Source(document_id=row["id"],version=row["version"],title=row["filename"],locator=locator,sha256=row["sha256"])

def metadata(user,args):
    row=authorized_document(user,args.document_id)
    return DocumentResult(source=source(row,"Document metadata"),department=row["department"],format=row["format"],status=row["status"])

def sections(user,args):
    from sqlalchemy import text
    from app.db import Session
    with Session() as db:
        row=authorized_document(user,args.document_id,db)
        if row["status"]!="ready":raise ToolError("invalid_data")
        rows=list(db.execute(text("""SELECT locator,content FROM document_sections WHERE document_id=:id
        ORDER BY position OFFSET :offset LIMIT :limit"""),{"id":args.document_id,"offset":args.offset,"limit":args.limit+1}).mappings())
    # Do not silently truncate evidence. Ask for a smaller range.
    if sum(len(r["content"]) for r in rows[:args.limit])>40000:raise ToolError("invalid_data")
    return SectionsResult(sections=[Section(source=source(row,r["locator"]),content=r["content"]) for r in rows[:args.limit]],
        has_more=len(rows)>args.limit)

def search(user,args):
    from app.retrieval import retrieve,current_rows
    if args.document_id:authorized_document(user,args.document_id)
    result=retrieve(user,args.query,mode="hybrid",top_k=args.top_k,candidate_k=max(10,args.top_k),
                    document_id=args.document_id)
    rows=result["results"]
    current=current_rows(user,result["collection"],[str(r["vector_id"]) for r in rows],{"document_id":args.document_id})
    by_id={str(r["vector_id"]):r for r in current}
    hits=[]
    for row in rows:
        fresh=by_id.get(str(row["vector_id"]))
        if not fresh or fresh["content"]!=row["content"]:raise ToolError("scope_changed")
        locators=list(dict.fromkeys(s["locator"] for s in fresh["provenance"]["sources"]))
        hits.append(SearchHit(source=Source(document_id=fresh["document_id"],version=fresh["version"],
            title=fresh["title"],locator="; ".join(locators)),vector_id=fresh["vector_id"],score=row["score"],content=fresh["content"]))
    return SearchResult(hits=hits)

def spreadsheet(user,args):
    from app.storage import read
    from app.parsing import validate
    from app.spreadsheet_tools import read_cells,aggregate,InvalidCells
    from openpyxl.utils import get_column_letter
    row=authorized_document(user,args.document_id)
    if row["status"]!="ready" or row["format"] not in {"csv","xlsx"}:raise ToolError("invalid_data")
    data=read(row["storage_driver"],row["organization_id"],row["id"])
    if hashlib.sha256(data).hexdigest()!=row["sha256"]:raise ToolError("scope_changed")
    validate(row["filename"],data)
    try:
        cells=read_cells(data,row["format"],args)
        loc=f"{args.sheet or 'CSV'}!{get_column_letter(args.start_column)}{args.start_row}:{get_column_letter(args.end_column)}{args.end_row}"
        src=source(row,loc)
        if isinstance(args,AggregateArgs):return AggregateResult(source=src,**aggregate(cells,args.operation))
        return RangeResult(source=src,cells=cells,cell_count=len(cells))
    except InvalidCells as exc:raise ToolError("invalid_data") from exc

def analytics(user,args):
    from app.storage import read
    from app.parsing import validate
    from app.spreadsheet_tools import InvalidCells
    from app.business_analytics import sheets,read_table,inspect,compute
    from openpyxl.utils import get_column_letter
    row=authorized_document(user,args.document_id)
    if row["status"]!="ready" or row["format"] not in {"csv","xlsx"}:raise ToolError("invalid_data")
    data=read(row["storage_driver"],row["organization_id"],row["id"])
    if hashlib.sha256(data).hexdigest()!=row["sha256"]:raise ToolError("scope_changed")
    validate(row["filename"],data)
    try:
        sheet=getattr(args,"sheet",None) if row["format"]=="xlsx" else "CSV"
        locator="Workbook inventory"
        if isinstance(args,RangeArgs):
            locator=f"{sheet}!{get_column_letter(args.start_column)}{args.start_row}:{get_column_letter(args.end_column)}{args.end_row}"
        src=AnalyticsSource(**source(row,locator).model_dump(),organization_id=row["organization_id"],workbook=row["filename"],sheet=sheet)
        if not isinstance(args,RangeArgs):return WorkbookResult(source=src,sheets=sheets(data,row["format"]))
        matrix=read_table(data,row["format"],args)
        if isinstance(args,FinanceArgs):return compute(args,matrix,src)
        return inspect(matrix,args,src)
    except InvalidCells as exc:raise ToolError("invalid_data",str(exc)) from exc

REGISTRY={s.name:s for s in [
    ToolSpec("workbook_inventory","Discover authorized workbook sheets and dimensions, without cell contents.",DocumentArgs,WorkbookResult,analytics,"financial"),
    ToolSpec("table_inspect","Inspect explicit table header, cell types, duplicate and missing rows.",RangeArgs,TableResult,analytics,"financial",approval="required_if_range_above_100_cells"),
    ToolSpec("financial_analysis","Compute source-backed financial formulas, grouped aggregation and period comparisons.",FinanceArgs,FinanceResult,analytics,"financial",approval="required_if_range_above_100_cells"),
    ToolSpec("document_search","Hybrid search over authorized current indexed documents.",SearchArgs,SearchResult,search,"knowledge",approval="required_if_top_k_above_5"),
    ToolSpec("document_metadata","Read metadata of an explicitly identified authorized version.",DocumentArgs,DocumentResult,metadata,"document"),
    ToolSpec("document_sections","Retrieve original parsed sections of an authorized version.",SectionArgs,SectionsResult,sections,"document",approval="required_if_limit_above_5"),
    ToolSpec("spreadsheet_range","Read the exact rectangular cells of an authorized CSV or XLSX.",RangeArgs,RangeResult,spreadsheet,"financial",approval="required_if_range_above_100_cells"),
    ToolSpec("spreadsheet_aggregate","Aggregate explicitly selected numeric cells; reject text and formulas.",AggregateArgs,AggregateResult,spreadsheet,"financial",approval="required_if_range_above_100_cells"),
]}

def validate_call(call:ToolCall):
    spec=REGISTRY.get(call.name)
    if spec is None:raise ToolError("unknown_tool")
    try:
        if len(json.dumps(call.arguments,ensure_ascii=False,allow_nan=False).encode())>spec.max_input_bytes:
            raise ToolError("invalid_arguments")
        args=spec.input_type.model_validate(call.arguments)
    except (ValidationError,ValueError,TypeError) as exc:raise ToolError("invalid_arguments") from exc
    return spec,args

def validate_result(user,spec,result):
    out=spec.output_type.model_validate(result)
    refs=[]
    if isinstance(out,SearchResult):
        from app.retrieval import current_rows
        rows=current_rows(user,None,[h.vector_id for h in out.hits],{})
        if {str(h.vector_id) for h in out.hits}!={str(r["vector_id"]) for r in rows}:raise ToolError("scope_changed")
        by_id={str(r["vector_id"]):r for r in rows}
        for hit in out.hits:
            row=by_id[str(hit.vector_id)]
            if hit.content!=row["content"] or str(hit.source.document_id)!=str(row["document_id"]) or hit.source.version!=row["version"]:
                raise ToolError("scope_changed")
        refs=[h.source for h in out.hits]
    elif isinstance(out,SectionsResult):refs=[s.source for s in out.sections]
    else:refs=[out.source]
    for ref in {r.document_id:r for r in refs}.values():
        row=authorized_document(user,ref.document_id)
        if isinstance(ref,AnalyticsSource) and str(ref.organization_id)!=str(row["organization_id"]):raise ToolError("scope_changed")
        if row["version"]!=ref.version or (ref.sha256 and row["sha256"]!=ref.sha256):raise ToolError("scope_changed")
    require_membership(user)
    return out

def execute(user,call,cancel=None):
    from app.llm import check_cancel
    spec,args=validate_call(call)
    check_cancel(cancel);require_membership(user)
    start=time.monotonic()
    out=spec.handler(user,args)
    check_cancel(cancel)
    if time.monotonic()-start>spec.timeout_seconds:raise ToolError("timeout")
    out=validate_result(user,spec,out)
    if getattr(args,"document_id",None):authorized_document(user,args.document_id)
    check_cancel(cancel)
    if time.monotonic()-start>spec.timeout_seconds:raise ToolError("timeout")
    return out.model_dump(mode="json")
