"""One approval policy shared by immediate API, MCP and resumable graph paths."""
import hashlib
import json
from app.tool_registry import validate_call,authorized_document,require_membership,ToolError
from app.tool_schemas import ToolCall,RangeArgs,SectionArgs,SearchArgs

def verify_action(user,call):
    spec,args=validate_call(call)
    require_membership(user)
    if getattr(args,"document_id",None):authorized_document(user,args.document_id)
    return spec,args

def requires_approval(args):
    if isinstance(args,RangeArgs):
        return (args.end_row-args.start_row+1)*(args.end_column-args.start_column+1)>100
    if isinstance(args,SectionArgs):return args.limit>5
    if isinstance(args,SearchArgs):return args.top_k>5
    return False

def canonical(call):
    spec,args=validate_call(call)
    return json.dumps({"name":spec.name,"arguments":args.model_dump(mode="json")},sort_keys=True,separators=(",",":"),ensure_ascii=False)

def action_digest(execution_id,call):
    # Per-execution binding. Arguments and raw prompts are not retained.
    return hashlib.sha256((str(execution_id)+"\n"+canonical(call)).encode()).hexdigest()

def parse_choice(raw,names):
    try:obj=json.loads(raw)
    except (ValueError,TypeError):raise ToolError("invalid_model_selection") from None
    if not isinstance(obj,dict) or set(obj)!={"tool"} or not isinstance(obj["tool"],str) or obj["tool"] not in names:
        raise ToolError("invalid_model_selection")
    return obj["tool"]
