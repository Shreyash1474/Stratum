"""Live retrieval with real finance source, private contract, and historical version."""
import json
import secrets
import tempfile
from pathlib import Path
from uuid import uuid4
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload

def search(c,query,mode="hybrid",**filters):
    return c.request("/search","POST",{"query":query,"mode":mode,"top_k":5,"candidate_k":10,**filters})

def all_rows(result):
    return result["results"]+result["lexical_results"]+result["dense_results"]

def main():
    a,outsider,b=account(),account(),Client()
    member=f"hybrid-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    b.request("/auth/accept-invite","POST",{"email":member,"password":secrets.token_urlsafe(24),"token":token},201)
    docs=[]
    try:
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            p=root/"contract.txt";p.write_text("Contract ZXQ-842 governs the annual supplier agreement. Confidential settlement amount INR 849212.")
            q=root/"contract-v2.txt";q.write_text("Contract ZXQ-842 governs the annual supplier agreement. Updated settlement amount INR 949213.")
            shared=root/"guidance.txt";shared.write_text("Employee holiday calendar and remote work guidance. Finance teams should file travel reimbursements.")
            private=upload(a,p,visibility="private")["id"];docs.append(private);ready(a,private)
            public=upload(a,shared)["id"];docs.append(public);ready(a,public)
            finance=upload(a,Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf"),visibility="private")["id"];docs.append(finance);ready(a,finance)
            exact="ZXQ-842 settlement"
            lexical=search(a,exact,"lexical")
            assert lexical["results"][0]["document_id"]==private
            assert lexical["results"][0]["score"]>0 and not lexical["dense_results"]
            print("PASS: genuine BM25 retrieves rare contract identifier at rank 1")
            hybrid=search(a,"What was Q3 revenue in INR?")
            assert any(r["document_id"]==finance and "1200000" in r["content"] and any(s.get("page")==2 for s in r["provenance"]["sources"]) for r in hybrid["results"])
            for row in hybrid["results"]:
                expected=sum(1/(60+n) for n in (row["lexical_rank"],row["dense_rank"]) if n is not None)
                assert abs(row["rrf_score"]-expected)<1e-12
            for label in ("lexical_results","dense_results","results"):
                print(label,[(row["rank"],row["title"],round(row["score"],5)) for row in hybrid[label]])
            print("timings_ms",json.dumps(hybrid["timings_ms"]))
            assert search(a,exact,"dense")["dense_results"]
            assert not search(a,exact,"dense")["lexical_results"]
            print("PASS: independent lexical/dense rankings and exact RRF fusion")
            for mode in ("lexical","dense","hybrid"):
                assert not all_rows(search(outsider,exact,mode,document_id=private))
                assert not all_rows(search(b,exact,mode,document_id=private))
                assert all(r["document_id"]!=private for r in all_rows(search(b,exact,mode)))
            grant=a.request(f"/documents/{private}/grants","POST",{"email":member},201)
            assert search(b,exact,document_id=private)["results"]
            a.request(f"/documents/{private}/grants/{grant['user_id']}","DELETE")
            assert not all_rows(search(b,exact,document_id=private))
            print("PASS: permission checks across all modes and every ranking trace")
            assert search(a,exact,department="Finance",document_id=private)["results"]==[]
            assert search(a,exact,document_type="pdf",document_id=private)["results"]==[]
            assert search(a,exact,created_before="2000-01-01",document_id=private)["results"]==[]
            assert search(a,exact,document_id=private,collection=hybrid["collection"])["results"]
            assert search(a,exact,document_id=private,department="HR")["results"]
            second=upload(a,q,endpoint=f"/documents/{private}/versions")["id"];docs.append(second);ready(a,second)
            assert not all_rows(search(a,exact,document_id=private))
            assert search(a,exact,document_id=private,version=1)["results"]
            assert search(a,exact,version=2,document_id=second)["results"]
            assert not all_rows(search(b,exact,document_id=private,version=1))
            print("PASS: metadata filters, latest-version default and authorized history")
            a.request(f"/documents/{second}","DELETE");docs.remove(second)
            assert not all_rows(search(a,exact,document_id=second))
            print("PASS: deleted document absent from all retrieval traces")
    finally:
        for doc in reversed(docs):a.request("/documents/"+doc,"DELETE")
        for c in (a,b,outsider):c.request("/auth/logout","POST")
    print("GROUP 2C HYBRID RETRIEVAL ACCEPTANCE PASSED")

if __name__=="__main__":main()
