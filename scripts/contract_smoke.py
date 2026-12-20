"""Live selected-document clause comparison, access guards and optional hosted classifier."""
import sys
import tempfile
from pathlib import Path
import smoke
from index_smoke import account,ready
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

POLICY="""Policy title: Vendor Security Policy
Policy ID: POL-SEC-009
Effective date: 2026-01-01
Audit requirements: Annual independent security audit required.
Security requirements: Encryption at rest required.
Payment terms: Net 30.
"""
A="""Contract title: Supplier Agreement A
Contract ID: CON-2026-001
Effective date: 2026-02-01
Contracting parties: Meridian Dynamics and Nimbus Supply
Audit rights: Annual independent security audit required.
Payment terms: Net 30.
Notice period: 60 days.
Supplier shall maintain confidentiality of all business records.
"""
B="""Contract title: Supplier Agreement B
Contract ID: CON-2026-002
Payment terms: Net 60.
Audit rights: Quarterly security audit required.
"""
def main():
    a,b=account(),account();created=[]
    def add(name,content,visibility="organization"):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/name;p.write_text(content)
            d=upload(a,p,visibility=visibility)["id"];created.append(d);ready(a,d);return d
    def run(ids,mode="contract",c=a,expected=200,**options):
        return c.request("/business/clauses","POST",{"mode":mode,"document_ids":ids,**options},expected,timeout=110)
    def rows(r):return {x["field"]:x for x in r["comparison"]}
    try:
        p=add("policy.txt",POLICY);x=add("contract-a.txt",A);y=add("contract-b.txt",B)
        r=run([x,y]);v=rows(r)
        assert v["payment"]["status"]=="different_wording_review"
        assert v["payment"]["cells"][0]["evidence"][0]["value"]=="Net 30."
        assert v["payment"]["cells"][1]["evidence"][0]["source"]["document_id"]==y
        assert v["indemnification"]["cells"][0]["status"]=="not_found"
        assert r["model_status"]=="not_requested"
        print("PASS: actual uploaded contract extraction, comparison, versioned evidence and missing fields",flush=True)
        v=rows(run([p,x],"policy"))
        assert v["audit"]["status"]=="evidence_supports_requirement"
        assert v["security"]["status"]=="requirement_not_found"
        assert v["effective_date"]["cells"][0]["evidence"][0]["value"]=="2026-01-01"
        print("PASS: policy audit wording match, missing security candidate, effective date retained",flush=True)
        run([x,y],c=b,expected=404)
        run([x,x],expected=422)
        run([p],mode="policy",expected=422)
        private=add("private-contract.txt",A.replace("CON-2026-001","CON-PRIVATE"),"private")
        if "--generation" in sys.argv:
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            try:
                run([x],use_model=True,expected=403)
                run([private],use_model=True,allow_external=True,expected=403)
                r=run([x],use_model=True,allow_external=True)
                assert r["model_status"]=="candidate_selection_completed" and r["model_usage"]["model"]
                v=rows(r)
                suggested=[e for e in v["confidentiality"]["cells"][0]["evidence"] if e["method"]=="model_candidate"]
                assert any(e["quote"]=="Supplier shall maintain confidentiality of all business records." for e in suggested),r["comparison"]
                assert v["confidentiality"]["cells"][0]["status"]=="review_candidate"
                print("PASS: live model classified an authorized verbatim confidentiality candidate:",r["model_usage"]["model"],flush=True)
            finally:a.request("/organizations/generation-policy","PUT",{"allowed":False})
        else:print("Hosted classifier not exercised; run --generation for live inference.",flush=True)
        print("PASS: cross-tenant and invalid scope rejection",flush=True)
        a.request("/documents/"+y,"DELETE");created.remove(y)
        run([x,y],expected=404)
        print("PASS: deleted source prevents subsequent comparison",flush=True)
        print("GROUP 3D2A CONTRACT AND POLICY ACCEPTANCE PASSED",flush=True)
    finally:
        for d in reversed(created):a.request("/documents/"+d,"DELETE")
        for c in (a,b):c.request("/auth/logout","POST")
if __name__=="__main__":main()
