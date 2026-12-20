"""Live Graph, tool and MCP acceptance with synthetic fixtures; one optional LLM call."""
import argparse
import http.cookiejar
import urllib.request
import json
import secrets
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

def tool(c,name,arguments,expected=200):
    return c.request("/agent/execute","POST",{"route":"tool","tool":{"name":name,"arguments":arguments}},
                     expected=expected,timeout=110)

def session(c):
    return next(cookie.value for h in c.opener.handlers if isinstance(h,urllib.request.HTTPCookieProcessor)
                for cookie in h.cookiejar if cookie.name=="stratum_session")

def main():
    p=argparse.ArgumentParser();p.add_argument("--generation",action="store_true");args=p.parse_args()
    Client().request("/agent/tools",expected=401)
    a,b=account(),account()
    member=Client()
    email=f"agent-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
    created=[];conversations=[]
    def add(c,name,content,visibility="organization"):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/name;path.write_text(content)
            doc=upload(c,path,visibility=visibility)["id"];created.append((c,doc));ready(c,doc)
            return doc
    try:
        doc=add(a,"stratum-costs.csv","Item,Cost\nA,10\nB,20\nC,30\n")
        private=add(a,"private-costs.csv","Item,Cost\nHidden,987654\n","private")
        foreign=add(b,"other-costs.csv","Item,Cost\nHidden,123456\n")
        catalog=member.request("/agent/tools")
        assert {"document_search","document_metadata","document_sections","spreadsheet_range","spreadsheet_aggregate"}<={t["name"] for t in catalog} and all(t["side_effect"]=="none" and t["input_schema"] and t["output_schema"] for t in catalog)
        rg={"document_id":doc,"start_row":2,"end_row":4,"start_column":2,"end_column":2}
        agg={**rg,"operation":"sum"}
        answer=tool(member,"spreadsheet_aggregate",agg)
        assert answer["status"]=="completed" and answer["graph_steps"]==4 and answer["tool_calls"]==1,answer
        assert answer["result"]["value"]=="60" and answer["result"]["numeric_count"]==3,answer
        assert answer["result"]["source"]["locator"]=="CSV!B2:B4"
        assert [x["node"] for x in answer["trace"]]==["authorize","validate_tool","execute_tool","finalize"]
        print("PASS: LangGraph -> validated financial tool -> exact sum 60, source CSV!B2:B4",flush=True)
        cells=tool(member,"spreadsheet_range",rg)["result"]
        assert [c["value"] for c in cells["cells"]]==["10","20","30"]
        assert tool(member,"document_metadata",{"document_id":doc})["result"]["source"]["document_id"]==doc
        assert tool(member,"document_sections",{"document_id":doc})["result"]["sections"]
        hits=tool(member,"document_search",{"query":"Item Cost","document_id":doc})["result"]["hits"]
        assert hits and all(h["source"]["document_id"]==doc for h in hits)
        for target in (private,foreign):
            for name,params in [("document_metadata",{}),("document_sections",{}),("spreadsheet_range",rg),
                ("spreadsheet_aggregate",agg),("document_search",{"query":"Cost"})]:
                tool(member,name,{**params,"document_id":target},404)
        tool(member,"spreadsheet_aggregate",{**agg,"organization_id":a.request("/auth/me")["organization_id"]},422)
        tool(member,"shell",{"command":"not permitted"},422)
        tool(member,"spreadsheet_aggregate",{**agg,"start_row":1},422)
        print("PASS: five live tools; same-tenant private and foreign document rejection; schema and allowlist enforcement",flush=True)
        grant=a.request("/documents/"+private+"/grants","POST",{"email":email},201)
        tool(member,"document_metadata",{"document_id":private})
        a.request("/documents/"+private+"/grants/"+member.request("/auth/me")["user_id"],"DELETE")
        tool(member,"document_metadata",{"document_id":private},404)
        print("PASS: grant and revocation revalidated on every call",flush=True)
        payload={"session":session(member),"range":agg,"foreign_id":foreign}
        subprocess.run(["docker","compose","exec","-T","backend","python","-m","app.mcp_demo"],
                       input=json.dumps(payload),text=True,check=True,timeout=120)
        if args.generation:
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            # The original knowledge pipeline runs through the LangGraph supervisor.
            leave=add(a,"agent-hr.txt","Annual leave entitlement: 24 days per year for fictional employees.")
            r=member.request("/agent/execute","POST",{"route":"knowledge","query":"How many annual leave days?",
                 "allow_external":True},timeout=110)
            result=r["result"]
            if result.get("conversation_id"):conversations.append((member,result["conversation_id"]))
            assert r["status"] in {"answered","partially_answered"} and "24" in result["answer"],r
            assert leave in {c["document_id"] for c in result["citations"]},r
            assert r["tool_calls"]==0 and any(t["node"]=="knowledge_worker" for t in r["trace"])
            print("PASS: existing grounded RAG invoked by LangGraph, live answer:",result["answer"],flush=True)
        else:print("Hosted RAG not run; use --generation to verify that route.",flush=True)
        print("GROUP 3C1 SUPERVISOR AND READ-ONLY TOOLS ACCEPTANCE PASSED",flush=True)
    finally:
        for c,cid in conversations:
            c.request("/conversations/"+cid,"DELETE")
        for c,doc in reversed(created):
            c.request("/documents/"+doc,"DELETE")
        if args.generation:a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for c in (a,b,member):
            c.request("/auth/logout","POST")

if __name__=="__main__":main()
