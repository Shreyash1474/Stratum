"""Real PostgreSQL checkpoint, approvals, access revocation, recovery and optional hosted selection."""
import argparse
import json
import secrets
import tempfile
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready,operator
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--generation",action="store_true");args=parser.parse_args()
    a,b=account(),account();member=Client();email=f"durable-{uuid4().hex}@example.com"
    invite=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":invite},201)
    user=member.request("/auth/me");docs=[]
    def rpc(path,body=None,expected=200,c=member,method="POST"):
        return c.request("/agent/"+path,method,body,expected=expected,timeout=110)
    def create(call,approval=False,key=None):
        return rpc("executions",{"tool":call,"require_approval":approval,"request_key":str(key or uuid4())},201)
    def path(job):return "executions/"+str(job["id"])
    def add(name,content,visibility="organization"):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/name;f.write_text(content)
            doc=upload(a,f,visibility=visibility)["id"];docs.append(doc);ready(a,doc);return doc
    def mark(eid,sql):
        operator("""import sys
from sqlalchemy import text
from app.db import Session
with Session.begin() as db:db.execute(text(sys.argv[2]),{"id":sys.argv[1]})
""",str(eid),sql)
    try:
        doc=add("durable-costs.csv","Item,Cost\n"+"".join(f"Item {i},{i}\n" for i in range(1,102)))
        private=add("durable-private.txt","Fictional private contract annual compliance audits.","private")
        small={"name":"document_metadata","arguments":{"document_id":doc}}
        large={"name":"spreadsheet_aggregate","arguments":{"document_id":doc,"start_row":2,"end_row":102,"start_column":2,"end_column":2,"operation":"sum"}}
        changed={**large,"arguments":{**large["arguments"],"operation":"mean"}}
        rpc("execute",{"route":"tool","tool":large},409)
        key=uuid4();job=create(large,key=key);p=path(job)
        assert job["status"]=="awaiting_approval"
        assert create(large,key=key)["id"]==job["id"]
        rpc("executions",{"tool":changed,"request_key":str(key)},409)
        rpc(p,expected=404,c=a,method="GET")
        rpc(p,expected=404,c=b,method="GET")
        rpc(p+"/approve",large,404,c=b)
        rpc(p+"/resume",large,409)
        rpc(p+"/approve",changed,409)
        assert rpc(p+"/approve",large)["approval_state"]=="approved"
        rpc(p+"/resume",changed,409)
        ans=rpc(p+"/resume",large)
        assert ans["checkpoint"]["status"]=="completed" and ans["checkpoint"]["attempts"]==1,ans
        assert ans["result"]["result"]["value"]=="5151" and ans["result"]["result"]["numeric_count"]==101,ans
        assert ans["result"]["execution_id"]==job["id"]
        replay=rpc(p+"/resume",large)
        assert replay["replayed"] and replay["result"] is None and replay["checkpoint"]["attempts"]==1
        print("PASS: durable action-bound approval, cross-user/tenant denial, exact aggregation 5151 and idempotent completion",flush=True)
        j=create(small,True);assert rpc(path(j)+"/reject",small)["status"]=="rejected"
        rpc(path(j)+"/resume",small,409)
        j=create(small);assert rpc(path(j)+"/cancel")["status"]=="cancelled"
        rpc(path(j)+"/resume",small,409)
        j=create(small,True);mark(j["id"],"UPDATE agent_executions SET expires_at=now()-interval '1 second' WHERE id=CAST(:id AS uuid)")
        assert rpc(path(j),method="GET")["status"]=="expired"
        rpc(path(j)+"/approve",small,409)
        print("PASS: rejection, cancellation and expiry prevent tool execution",flush=True)
        # Simulate an interrupted worker after a real claim, not a fabricated completion.
        claim_code="""import sys,json
from app.agent_executions import claim
from app.tool_schemas import ToolCall
lease,_=claim(json.loads(sys.argv[1]),sys.argv[2],ToolCall.model_validate_json(sys.argv[3]))
print(str(lease))
"""
        j=create(small);lease=operator(claim_code,json.dumps(user),str(j["id"]),json.dumps(small))
        rpc(path(j)+"/resume",small,429)
        mark(j["id"],"UPDATE agent_executions SET lease_until=now()-interval '1 second' WHERE id=CAST(:id AS uuid)")
        recovered=rpc(path(j)+"/resume",small)
        assert recovered["checkpoint"]["attempts"]==2 and recovered["checkpoint"]["status"]=="completed"
        j=create(small);lease=operator(claim_code,json.dumps(user),str(j["id"]),json.dumps(small))
        rpc(path(j)+"/cancel")
        operator("""import sys,json
from app.agent_executions import LeaseCancellation,finish
from app.tool_registry import ToolError
u=json.loads(sys.argv[1]);eid=sys.argv[2];lease=sys.argv[3]
assert LeaseCancellation(u,eid,lease).is_set()
try:finish(u,eid,lease,"completed")
except ToolError as e:assert e.category=="cancelled"
else:raise AssertionError("Cancelled worker could commit")
""",json.dumps(user),str(j["id"]),lease)
        print("PASS: stale lease recovery, concurrent claim rejection and cancelled-worker fencing",flush=True)
        a.request("/documents/"+private+"/grants","POST",{"email":email},201)
        restricted={"name":"document_metadata","arguments":{"document_id":private}}
        j=create(restricted,True);rpc(path(j)+"/approve",restricted)
        a.request("/documents/"+private+"/grants/"+user["user_id"],"DELETE")
        rpc(path(j)+"/resume",restricted,404)
        rpc(path(j)+"/cancel")
        print("PASS: revoked access invalidates an approved action",flush=True)
        # Multi-query variant pool, same source scope and actual results.
        ret=member.request("/intelligence/retrieve","POST",{"query":"What are the costs and expenses?","workflow":"multi_query",
            "document_id":doc,"top_k":5},timeout=110)
        assert ret["advanced_trace"]["branch_count"]>1 and all(e["document_id"]==doc for e in ret["evidence"])
        assert any(e["document_id"]==doc for e in ret["evidence"])
        print("PASS: independent variant workers preserve authorized evidence scope",flush=True)
        if args.generation:
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            req={"query":"Sum the selected spreadsheet cost cells. Do not merely inspect metadata.","candidates":[small,large],"allow_external":True}
            rpc("plan",{**req,"allow_external":False},403)
            selected=rpc("plan",req)
            assert selected["selected_tool"]=="spreadsheet_aggregate",selected
            j=selected["checkpoint"];assert j["status"]=="awaiting_approval"
            rpc(path(j)+"/resume",large,409)
            rpc(path(j)+"/approve",large)
            result=rpc(path(j)+"/resume",large)
            assert result["result"]["result"]["value"]=="5151"
            print("PASS: real hosted model chose an allowlisted tool, approval required, deterministic source-backed result",flush=True)
        else:print("Hosted tool selection skipped.",flush=True)
        print("GROUP 3C2 DURABLE WORKFLOW ACCEPTANCE PASSED",flush=True)
    finally:
        if args.generation:a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for doc in reversed(docs):a.request("/documents/"+doc,"DELETE")
        for c in (a,b,member):c.request("/auth/logout","POST")
if __name__=="__main__":main()
