"""Export verified reports and revalidate access against live PostgreSQL/API."""
import csv,io,json,secrets,sys,tempfile
from uuid import uuid4
from pathlib import Path
from urllib.request import Request
from urllib.error import HTTPError
import smoke
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

def download(c,rid,fmt,expected=200):
    req=Request(smoke.BASE+"/reports/"+rid+"/export/"+fmt)
    try:
        with c.opener.open(req,timeout=40) as response:
            assert response.status==expected
            assert response.headers["Cache-Control"]=="no-store"
            assert "attachment" in response.headers["Content-Disposition"]
            return response.read().decode()
    except HTTPError as e:
        assert e.code==expected,(e.code,e.read())
        return None

def main():
    a,outsider,b=account(),account(),Client();created=[];reports=[];conversations=[]
    member=f"report-member-{uuid4().hex}@example.com"
    tok=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    b.request("/auth/accept-invite","POST",{"email":member,"password":secrets.token_urlsafe(24),"token":tok},201)
    def add(name,data,visibility="organization"):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/name;p.write_text(data)
            d=upload(a,p,visibility=visibility)["id"];created.append(d);ready(a,d);return d
    def track(c,r):
        assert r.get("report_id"),r.get("report_error",r)
        rid=r["report_id"];reports.append((c,rid));return rid
    try:
        doc=add("report-expenses.csv","Department,Cost,Currency\nHR,72,INR\nIT,168,INR\n","private")
        grant=a.request("/documents/"+doc+"/grants","POST",{"email":member},201)
        tool={"name":"financial_analysis","arguments":{"document_id":doc,"start_row":1,"end_row":3,"start_column":1,"end_column":3,"operation":"department_expenditure","value_column":"cost","unit":"money","currency_column":"currency","group_by":"department"}}
        r=b.request("/agent/execute?save_report=true","POST",{"route":"tool","tool":tool},timeout=110)
        rid=track(b,r)
        j=json.loads(download(b,rid,"json"));assert j["analysis_execution_id"]==r["execution_id"]
        assert j["numerical_calculations"]==r["result"]
        assert {p["label"]:p["value"] for p in j["numerical_calculations"]["results"]}=={"HR":"72","IT":"168"}
        csv_rows=list(csv.DictReader(io.StringIO(download(b,rid,"csv"))))
        assert {p["label"]:p["value"] for p in csv_rows}=={"HR":"72","IT":"168"}
        md=download(b,rid,"md");assert "B2" in md and "B3" in md and "SUM" in md
        assert rid in {p["report_id"] for p in b.request("/reports")}
        download(a,rid,"json",404);download(outsider,rid,"csv",404)
        job=b.request("/agent/executions","POST",{"tool":tool,"require_approval":True},201)
        b.request("/agent/executions/"+job["id"]+"/approve","POST",tool)
        approved=b.request("/agent/executions/"+job["id"]+"/resume?save_report=true","POST",tool,timeout=110)
        arid=track(b,approved["result"])
        assert json.loads(download(b,arid,"json"))["analysis_execution_id"]==job["id"]
        print("PASS: approved durable financial execution produces its own report",flush=True)
        a.request("/documents/"+doc+"/grants/"+grant["user_id"],"DELETE")
        download(b,rid,"json",404);download(b,rid,"md",404)
        assert rid not in {p["report_id"] for p in b.request("/reports")}
        print("PASS: persisted exact financial JSON/Markdown/CSV, user isolation, grant revoked at export",flush=True)
        x=add("supplier-alpha.txt","Contract title: Supplier Alpha\nPayment terms: Net 30 days.\nAudit rights: Annual independent audit required.")
        y=add("supplier-beta.txt","Contract title: Supplier Beta\nPayment terms: Net 60 days.\nAudit rights: Quarterly audit required.")
        r=a.request("/business/clauses?save_report=true","POST",{"mode":"contract","document_ids":[x,y]},timeout=110)
        crid=track(a,r);j=json.loads(download(a,crid,"json"))
        assert j["supporting_evidence"]==r["comparison"] and "Net 30 days" in download(a,crid,"md")
        download(a,crid,"csv",422)
        print("PASS: immutable server contract comparison export; CSV denied for nonnumerical result",flush=True)
        if "--generation" in sys.argv:
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            try:
                queries=[("What are Supplier Alpha payment terms?",{"document_id":x},"document_intelligence"),
                         ("Compare payment terms for Supplier Alpha and Supplier Beta.",{"document_type":"txt","top_k":2},"cross_document_research")]
                for question,scope,kind in queries:
                    r=a.request("/chat","POST",{"query":question,"allow_external":True,**scope},timeout=110)
                    conversations.append(r["conversation_id"])
                    assert r["status"] in {"answered","partially_answered"} and r["citations"],r["status"]
                    obj={"conversation_id":r["conversation_id"],"turn_id":r["turn_id"],"report_type":kind}
                    rid=track(a,a.request("/reports/from-turn","POST",obj,201))
                    j=json.loads(download(a,rid,"json"))
                    assert j["executive_summary"]==r["answer"] and j["model_identifiers"][0]["model"]==r["model"]
                    outsider.request("/reports/from-turn","POST",obj,404)
                    print("PASS: real cited "+kind+" report: "+r["model"],flush=True)
            finally:a.request("/organizations/generation-policy","PUT",{"allowed":False})
        policy=add("supplier-policy.txt","Policy title: Audit Policy\nAudit requirements: Annual independent audit required.")
        pr=track(a,a.request("/business/clauses?save_report=true","POST",{"mode":"policy","document_ids":[policy,x]},timeout=110))
        assert json.loads(download(a,pr,"json"))["report_type"]=="policy_comparison"
        a.request("/reports/"+pr,"DELETE");reports.remove((a,pr));download(a,pr,"json",404)
        a.request("/documents/"+y,"DELETE");created.remove(y)
        download(a,crid,"json",404)
        assert crid not in {p["report_id"] for p in a.request("/reports")}
        print("PASS: policy report, explicit report deletion and source-deletion invalidation",flush=True)
        print("GROUP 3D2B BUSINESS REPORT ACCEPTANCE PASSED",flush=True)
    finally:
        for c,rid in reports:
            try:c.request("/reports/"+rid,"DELETE")
            except AssertionError as e:
                if "got 404" not in str(e):raise
        for cid in conversations:a.request("/conversations/"+cid,"DELETE")
        for d in reversed(created):a.request("/documents/"+d,"DELETE")
        for c in (a,b,outsider):c.request("/auth/logout","POST")
if __name__=="__main__":main()
