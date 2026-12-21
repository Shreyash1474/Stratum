"""Explicit allowlist for content-free persisted operational metadata."""
import math

NODES=("authorize","validate_tool","execute_tool","finalize")
def summary(result):
    trace=result["trace"]
    if tuple(x["node"] for x in trace)!=NODES:
        raise ValueError("unexpected durable tool graph")
    events=[]
    for item in trace:
        elapsed=float(item["elapsed_ms"])
        if not math.isfinite(elapsed) or elapsed<0 or (events and elapsed<events[-1]["elapsed_ms"]):
            raise ValueError("invalid graph timing")
        events.append({"node":item["node"],"elapsed_ms":elapsed})
    return {"route":"tool","nodes":events,
            "graph_steps":result["graph_steps"],"tool_calls":result["tool_calls"],
            "budgets":{k:result["budgets"][k] for k in ("max_steps","max_tool_calls","max_seconds","concurrent_requests_per_process")}}
