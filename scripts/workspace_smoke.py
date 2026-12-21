"""Focused integration of existing checkpoint engine, registry and new inspector."""
import json,secrets,tempfile
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from anomaly_smoke import account,upload,ready
smoke.BASE="http://127.0.0.1:37880/api/v1"

def main():
    a,b=account(),account()
    member=Client();email=f"workflow-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"token":token,"password":secrets.token_urlsafe(24)},201)
    base="/agent/executions";doc=None
    try:
        registry=a.request("/ml/models")
        assert set(registry["anomaly"]["models"])=={"robust_statistics","isolation_forest"}
        c=registry["classification"];assert c["selected"] in c["models"]
        assert all(len(m["test"]["confusion_matrix"])==len(c["labels"]) for m in c["models"].values())
        Client().request("/ml/models",expected=401)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"workspace-check.csv";p.write_text("Item,Amount\nA,60\nB,40\n")
            doc=upload(a,p)["id"];ready(a,doc)
        call={"name":"spreadsheet_aggregate","arguments":{"document_id":doc,"start_row":2,"end_row":3,"start_column":2,"end_column":2,"operation":"sum"}}
        j=a.request(base,"POST",{"tool":call},201)
        path=base+"/"+j["id"]
        assert a.request(path+"/inspect")["trace"] is None
        r=a.request(path+"/resume","POST",call)
        assert r["result"]["result"]["value"]=="100"
        trace=a.request(path+"/inspect")["trace"]
        assert trace["nodes"]==r["result"]["trace"]
        assert [n["node"] for n in trace["nodes"]]==["authorize","validate_tool","execute_tool","finalize"]
        assert trace["tool_calls"]==1 and trace["graph_steps"]==4
        assert str(doc) not in json.dumps(trace)
        for c in (member,b):
            c.request(path+"/inspect",expected=404)
            assert c.request(base)["items"]==[]
        Client().request(base,expected=401)
        a.request(base+"?limit=101",expected=422)
        j2=a.request(base,"POST",{"tool":call},201)
        page=a.request(base+"?limit=1")
        assert page["has_more"] and page["items"][0]["id"]==j2["id"]
        assert a.request(base+"?limit=1&offset=1")["items"][0]["id"]==j["id"]
        cancelled=a.request(base+"/"+j2["id"]+"/cancel","POST")
        assert cancelled["status"]=="cancelled" and a.request(base+"/"+j2["id"]+"/inspect")["trace"] is None
        print("PASS: exact durable aggregation, actual persisted graph trace, pagination, cancellation and owner isolation")
        a.request("/documents/"+doc,"DELETE");doc=None
        assert a.request(path+"/inspect")["trace"]==trace
        print("PASS: only content-free trace survives source deletion; trained model registry authenticated")
    finally:
        if doc:a.request("/documents/"+doc,"DELETE")
        for c in (a,b,member):c.request("/auth/logout","POST")
    print("GROUP 3F1 WORKSPACE INTEGRATION ACCEPTANCE PASSED")
if __name__=="__main__":main()
