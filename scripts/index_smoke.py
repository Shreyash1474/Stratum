"""One live business question, genuine ONNX vectors, and access lifecycle checks."""
import json
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4
from smoke import Client
from batch1_finish_smoke import upload

def account():
    c=Client()
    c.request("/auth/register","POST",{"email":f"vector-{uuid4().hex}@example.com","password":secrets.token_urlsafe(24),"organization":"Vector acceptance"},201)
    return c

def ready(c,doc):
    for _ in range(180):
        r=c.request("/documents/"+doc)
        if "failed" in (r["status"],r["chunk_status"],r["index_status"]):raise AssertionError(r)
        if r["index_status"]=="ready" and r["chunk_status"]=="ready":
            assert r["index_count"]==r["chunk_count"]>0
            return r
        time.sleep(1)
    raise AssertionError("Vector index timed out")

def operator(code,*args):
    return subprocess.check_output(["docker","compose","exec","-T","backend","python","-c",code,*args],text=True).strip()

def vectors(collection,org,doc):
    return int(operator("""import sys
from app.vector_db import VectorDB
q=VectorDB()
print(q.count(sys.argv[1],q.doc_filter(sys.argv[2],sys.argv[3])))""",collection,org,doc))

def main():
    a,outsider,b=account(),account(),Client()
    org=a.request("/auth/me")["organization_id"]
    member=f"member-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    b.request("/auth/accept-invite","POST",{"email":member,"password":secrets.token_urlsafe(24),"token":token},201)
    meta=a.request("/models/embedding")
    print("Live model:",meta["model"],meta["revision"],"dimension",meta["dimension"],"max tokens",meta["max_tokens"])
    assert meta["dimension"] in (384,768,1024)
    operator("""from app.embedding import EmbeddingProvider,ModelInputError
p=EmbeddingProvider();m=p.info();s=' revenue'*(m['max_tokens']+10)
assert p.counts([s])['token_counts'][0]>m['max_tokens']
try:p.encode([s])
except ModelInputError:pass
else:raise AssertionError('Silent truncation')
""")
    print("PASS: actual tokenizer rejects oversized model input")
    ids=[]
    try:
        pdf=Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf")
        doc=upload(a,pdf,visibility="private")["id"];ids.append(doc)
        r=ready(a,doc)
        chunks=a.request(f"/documents/{doc}/chunks?limit=100")["items"]
        assert len(chunks)==r["index_count"]
        assert all(c["model_token_count"]<=meta["max_tokens"] and c["vector_id"] and c["embedding_revision"]==meta["revision"] for c in chunks)
        question={"query":"What was Q3 revenue in INR?","top_k":5,"document_id":doc}
        def search(c):return c.request("/search/dense","POST",question)
        result=search(a);collection=result["collection"]
        assert vectors(collection,org,doc)==r["index_count"]
        assert any("1200000" in h["content"] and any(s.get("page")==2 for s in h["provenance"]["sources"]) for h in result["results"]),result
        print("PASS: business finance question retrieves authentic page-2 evidence")
        for h in result["results"]:
            print("  rank",h["rank"],"score",round(h["score"],4),"source",h["title"],[s["locator"] for s in h["provenance"]["sources"]])
        print("  timings_ms",json.dumps(result["timings_ms"]))
        assert search(outsider)["results"]==[] and search(b)["results"]==[]
        grant=a.request(f"/documents/{doc}/grants","POST",{"email":member},201)
        assert search(b)["results"]
        a.request(f"/documents/{doc}/grants/{grant['user_id']}","DELETE")
        assert search(b)["results"]==[]
        print("PASS: cross-tenant exclusion and live grant/revocation")
        a.request(f"/documents/{doc}/index/rebuild","POST",expected=202)
        again=ready(a,doc)
        assert again["index_count"]==r["index_count"]==vectors(collection,org,doc)
        print("PASS: reindex retains exact vector count without stale generations")
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"semantic.txt"
            path.write_text("Employees may work remotely three days per week. Staff should agree their remote days with managers. Quarterly sales revenue increased substantially. Finance monitors operating costs and profit.")
            sem=upload(a,path)["id"];ids.append(sem);ready(a,sem)
            a.request(f"/documents/{sem}/chunks/rebuild","POST",{"strategy":"semantic","max_tokens":128,"overlap":8,"semantic_threshold":0.6},202)
            ready(a,sem)
            items=a.request(f"/documents/{sem}/chunks")["items"]
            assert items and all(i["strategy"]=="semantic" and i["vector_id"] and i["provenance"]["sources"] for i in items)
            print("PASS: semantic chunking uses the active real model and retains provenance")
        a.request(f"/documents/{doc}","DELETE");ids.remove(doc)
        assert search(a)["results"]==[]
        for _ in range(30):
            if vectors(collection,org,doc)==0:break
            time.sleep(1)
        else:raise AssertionError("Physical vector deletion timed out")
        print("PASS: deleted document excluded and Qdrant points removed")
    finally:
        for doc in ids:a.request("/documents/"+doc,"DELETE")
        for c in (a,b,outsider):c.request("/auth/logout","POST")
    print("GROUP 2B VECTOR ACCEPTANCE PASSED")

if __name__=="__main__":main()
