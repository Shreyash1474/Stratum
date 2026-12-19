"""Live Group 2A checks on isolated synthetic accounts."""
import hashlib
import secrets
import tempfile
import time
from pathlib import Path
from uuid import uuid4
from smoke import Client

def account():
    c=Client()
    email=f"chunk-{uuid4().hex}@example.com"
    c.request("/auth/register","POST",{"email":email,"password":secrets.token_urlsafe(24),"organization":"Chunk acceptance"},201)
    return c

def ready(c,doc):
    for _ in range(90):
        r=c.request("/documents/"+doc)
        if r["status"]=="failed" or r["chunk_status"]=="failed":raise AssertionError(r)
        if r["status"]=="ready" and r["chunk_status"]=="ready":return r
        time.sleep(1)
    raise AssertionError("Chunk generation timeout")

def chunks(c,doc,kind="child"):
    r=c.request(f"/documents/{doc}/chunks?kind={kind}&limit=100")
    assert r["status"]=="ready"
    assert r["count"]==len(r["items"])
    return r["items"]

def rebuild(c,doc,strategy):
    result=c.request(f"/documents/{doc}/chunks/rebuild","POST",{"strategy":strategy,"max_tokens":64,"overlap":8},202)
    assert result["status"]=="pending"
    ready(c,doc)

def main():
    c,other=account(),account()
    base=Path("datasets/generated")
    pdf=base/"tenant-1/Finance/tenant-1-finance-01.pdf"
    csv=base/"tenant-1/HR/tenant-1-hr-03.csv"
    docs=[]
    for path in (pdf,csv):
        doc=c.upload(path)["id"];docs.append(doc);ready(c,doc)
        rows=chunks(c,doc)
        assert rows and all(r["document_id"]==doc for r in rows)
        assert all(hashlib.sha256(r["content"].encode()).hexdigest()==r["content_hash"] for r in rows)
        assert all(r["provenance"]["sources"] for r in rows)
        other.request(f"/documents/{doc}/chunks",expected=404)
        other.request(f"/documents/{doc}/chunks/rebuild","POST",{"strategy":"fixed"},404)
        if path.suffix==".pdf":assert any(ref.get("page")==2 for r in rows for ref in r["provenance"]["sources"])
        if path.suffix==".csv":assert any(ref.get("role")=="first_row_context" for r in rows for ref in r["provenance"]["sources"])
        print(f"PASS: {path.suffix} automatic chunking, provenance and cross-tenant rejection")
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"long.txt"
        path.write_text(" ".join("policy"+str(i) for i in range(350)))
        doc=c.upload(path)["id"];docs.append(doc);ready(c,doc)
        for mode in ("fixed","recursive","parent_child"):
            rebuild(c,doc,mode)
            first=chunks(c,doc)
            assert all(r["token_count"]<=64 for r in first)
            rebuild(c,doc,mode)
            second=chunks(c,doc)
            assert [r["id"] for r in first]==[r["id"] for r in second]
            if mode=="parent_child":
                parents={r["id"] for r in chunks(c,doc,"parent")}
                assert parents and all(r["parent_id"] in parents for r in second)
            print(f"PASS: {mode} constraints and stable idempotent rechunking")
    for doc in docs:
        c.request("/documents/"+doc,"DELETE")
        c.request("/documents/"+doc+"/chunks",expected=404)
    print("PASS: Deleted documents cannot expose chunks")
    c.request("/auth/logout","POST");other.request("/auth/logout","POST")
    print("GROUP 2A CHUNKING ACCEPTANCE PASSED")

if __name__=="__main__":main()
