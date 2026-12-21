"""Agent router; identity is injected by the existing authenticated cookie principal."""
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import Field
from app.agent_graph import AgentRequest,run
from app.tool_registry import REGISTRY,ToolError
from app.llm import Cancelled,ProviderError
from app.chat_store import NotFound,ScopeChanged
from app.tool_schemas import Strict,ToolCall
from app.agent_planner import PlanRequest,plan
from app import agent_executions as jobs

class CreateExecution(Strict):
    tool:ToolCall
    request_key:UUID=Field(default_factory=uuid4)
    require_approval:bool=False

def guarded(fn,*args,**kwargs):
    try:return fn(*args,**kwargs)
    except ToolError as exc:
        code={"unknown_tool":422,"invalid_arguments":422,"invalid_data":422,"not_found":404,
              "scope_changed":409,"timeout":504,"budget_exhausted":504,"cancelled":409,"busy":429,
              "approval_required":409,"invalid_state":409,"action_mismatch":409,
              "consent_required":403,"invalid_model_selection":502}.get(exc.category,503)
        raise HTTPException(code,exc.category+(": "+exc.reason if exc.reason else "")) from None
    except NotFound:raise HTTPException(404,"not_found") from None
    except ScopeChanged:raise HTTPException(409,"scope_changed") from None
    except Cancelled:raise HTTPException(504,"execution_cancelled_or_deadline") from None
    except ProviderError as exc:
        if str(exc)=="privacy_sensitive_data_detected":raise HTTPException(403,"privacy_sensitive_data_detected") from None
        if str(exc) in {"privacy_scope_exceeds_limit","privacy_busy","privacy_detector_unavailable","privacy_configuration_invalid"}:
            raise HTTPException(503,str(exc)) from None
        raise HTTPException(503,"provider_unavailable") from None
    except Exception:raise HTTPException(503,"agent_unavailable") from None

def router(principal):
    api=APIRouter(prefix="/api/v1/agent",tags=["agent"])
    @api.get("/tools")
    def tools(user=Depends(principal)):
        return [spec.public() for spec in REGISTRY.values()]
    def attach_report(user,call,result,save_report):
        if save_report and call and call.name=="financial_analysis":
            from app.business_reports import from_finance
            try:result["report_id"]=from_finance(user,call.arguments,result)
            except ToolError as exc:result["report_error"]=exc.reason or exc.category
            except Exception:result["report_error"]="report_unavailable"
        return result
    @api.post("/execute")
    def execute(body:AgentRequest,save_report:bool=False,user=Depends(principal)):
        result=guarded(run,user,body)
        return attach_report(user,body.tool,result,save_report)
    @api.post("/executions",status_code=201)
    def create(body:CreateExecution,user=Depends(principal)):
        return guarded(jobs.create,user,body.tool,body.request_key,body.require_approval)
    @api.get("/executions")
    def list_executions(limit:int=Query(25,ge=1,le=100),offset:int=Query(0,ge=0,le=10000),user=Depends(principal)):
        return guarded(jobs.listing,user,limit,offset)
    @api.get("/executions/{eid}/inspect")
    def inspect_execution(eid:UUID,user=Depends(principal)):
        return guarded(jobs.inspect,user,eid)
    @api.get("/executions/{eid}")
    def status(eid:UUID,user=Depends(principal)):
        return guarded(jobs.status,user,eid)
    @api.post("/executions/{eid}/approve")
    def approve(eid:UUID,body:ToolCall,user=Depends(principal)):
        return guarded(jobs.decide,user,eid,body,"approve")
    @api.post("/executions/{eid}/reject")
    def reject(eid:UUID,body:ToolCall,user=Depends(principal)):
        return guarded(jobs.decide,user,eid,body,"reject")
    @api.post("/executions/{eid}/cancel")
    def cancel(eid:UUID,user=Depends(principal)):
        return guarded(jobs.cancel,user,eid)
    @api.post("/executions/{eid}/resume")
    def resume(eid:UUID,body:ToolCall,save_report:bool=False,user=Depends(principal)):
        result=guarded(jobs.resume,user,eid,body)
        if not result["replayed"] and result["result"]:
            attach_report(user,body,result["result"],save_report)
        return result
    @api.post("/plan")
    def select(body:PlanRequest,user=Depends(principal)):
        return guarded(plan,user,body)
    return api
