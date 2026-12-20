"""Bounded supervisor with explicit worker delegation. Existing RAG stays authoritative."""
import os
import time
import threading
from typing import Literal, TypedDict
from uuid import UUID,uuid4
from pydantic import Field,model_validator
from app.tool_schemas import Strict,ToolCall
from app.tool_registry import ToolError,validate_call,execute,require_membership
from app.agent_policy import requires_approval

class AgentRequest(Strict):
    route:Literal["knowledge","tool"]
    query:str|None=Field(default=None,min_length=1,max_length=1000)
    conversation_id:UUID|None=None
    allow_external:bool=False
    use_history:bool=False
    tool:ToolCall|None=None

    @model_validator(mode="after")
    def valid_route(self):
        if self.route=="tool":
            if self.tool is None or self.query is not None or self.conversation_id is not None or self.allow_external or self.use_history:
                raise ValueError("tool_route_requires_only_structured_tool")
        elif self.tool is not None or self.query is None or not self.query.strip():
            raise ValueError("knowledge_route_requires_query")
        return self

class State(TypedDict,total=False):
    request_id:str
    correlation_id:str
    route:Literal["knowledge","tool"]
    query:str
    tool_request:dict
    query_analysis:dict
    evidence_references:list[str]
    citation_mappings:list[dict]
    status:str
    result:dict
    error:str
    steps:int
    tool_calls:int
    trace:list[dict]
    budgets:dict

class Budget:
    """Cooperative deadline and cancellation, checked by existing RAG/provider code."""
    def __init__(self,seconds,cancel=None):
        self.deadline=time.monotonic()+seconds
        self.event=cancel or threading.Event()
    def is_set(self):
        return self.event.is_set() or time.monotonic()>=self.deadline
    def wait(self,seconds):
        remaining=max(0.,self.deadline-time.monotonic())
        self.event.wait(min(seconds,remaining))
        return self.is_set()
    def check(self):
        if self.is_set():raise ToolError("cancelled" if self.event.is_set() else "budget_exhausted")

# Process-wide guard for this API; no additional inference model or service.
SLOTS=threading.BoundedSemaphore(2)

def run(user,body:AgentRequest,cancel=None,knowledge_worker=None,*,approved=False,execution_id=None):
    from langgraph.graph import StateGraph,START,END
    # Immutable server-side principal; never included in tool parameters or model prompts.
    principal={k:user[k] for k in ("user_id","organization_id","role")}
    seconds=max(5,min(90,int(os.getenv("AGENT_MAX_SECONDS","90"))))
    step_limit=max(8,min(20,int(os.getenv("AGENT_MAX_STEPS","20"))))
    budget=Budget(seconds,cancel)
    trace=[];started=time.monotonic()
    execution_id=str(execution_id or uuid4())
    def stage(name,data=None):
        budget.check()
        # No user text, source content, provider credentials or raw model decisions in trace.
        if len(trace)<100:
            trace.append({"node":name,"elapsed_ms":round((time.monotonic()-started)*1000,2)})
    def node(name,fn):
        def inner(state):
            stage(name)
            steps=state.get("steps",0)+1
            if steps>step_limit:raise ToolError("budget_exhausted")
            return {"steps":steps,**fn(state)}
        return inner
    def authorize(state):
        require_membership(principal)
        return {"status":"running"}
    def route(state):
        if state["route"] not in {"tool","knowledge"}:raise ToolError("invalid_arguments")
        return state["route"]
    def validate(state):
        spec,args=validate_call(body.tool)
        if requires_approval(args) and not approved:raise ToolError("approval_required")
        return {"tool_request":body.tool.model_dump(mode="json")}
    def invoke_tool(state):
        if state.get("tool_calls",0)>=1:raise ToolError("budget_exhausted")
        return {"tool_calls":1,"result":execute(principal,body.tool,budget)}
    def knowledge(state):
        worker=knowledge_worker
        if worker is None:
            from app.chat import run_chat
            worker=run_chat
        result=worker(principal,body.query,conversation_id=body.conversation_id,
            allow_external=body.allow_external,use_history=body.use_history,advanced_query=True,
            cancel=budget,emit=lambda name,data:stage(name),top_k=5)
        # Chat's own persistence and citation validator remain authoritative.
        return {"result":result,"query_analysis":result.get("query_analysis",{}),
                "citation_mappings":result.get("citations",[]),
                "evidence_references":[str(e["document_id"]) for e in result.get("evidence_supplied",[])],
                "status":result["status"]}
    def finalize(state):
        require_membership(principal)
        return {"status":"completed" if state["route"]=="tool" else state["status"]}
    g=StateGraph(State)
    g.add_node("authorize",node("authorize",authorize))
    g.add_node("validate_tool",node("validate_tool",validate))
    g.add_node("execute_tool",node("execute_tool",invoke_tool))
    g.add_node("knowledge_worker",node("knowledge_worker",knowledge))
    g.add_node("finalize",node("finalize",finalize))
    g.add_edge(START,"authorize")
    g.add_conditional_edges("authorize",route,{"tool":"validate_tool","knowledge":"knowledge_worker"})
    g.add_edge("validate_tool","execute_tool")
    g.add_edge("execute_tool","finalize")
    g.add_edge("knowledge_worker","finalize")
    g.add_edge("finalize",END)
    if not SLOTS.acquire(blocking=False):raise ToolError("busy")
    try:
        final=g.compile().invoke({"request_id":execution_id,"correlation_id":execution_id,"route":body.route,
            "query":body.query or "","steps":0,"tool_calls":0,"budgets":{"max_steps":step_limit,"max_tool_calls":1,
            "max_seconds":seconds,"concurrent_requests_per_process":2}},{"recursion_limit":step_limit})
        # Never return internal state indiscriminately.
        return {"execution_id":execution_id,"route":body.route,"status":final["status"],"result":final["result"],
                "graph_steps":final["steps"],"tool_calls":final.get("tool_calls",0),"trace":trace,"budgets":final["budgets"]}
    finally:SLOTS.release()
