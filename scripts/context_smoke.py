"""Live real-model reranking and bounded evidence acceptance."""
import json,secrets,tempfile
from pathlib import Path
from uuid import uuid4
from smoke import Client
from index_smoke import account,ready,operator
from batch1_finish_smoke import upload

def context(client,query,**fields):
    return client.request("/search/context","POST",{"query":query,**fields})

def rows(result):
    return result["results"]+result["lexical_results"]+result["dense_results"]+result["reranked_results"]+result["evidence"]

def main():
    # Warm the actual model outside the 30s frontend request timeout.
    print(operator("""import json
from app.reranking import RerankerProvider
p=RerankerProvider()
m=p.info()
_,r=p.score('What was quarterly revenue?',[
 {'content':'Revenue was INR 1200000.','rank':1,'chunk_id':'a'},
 {'content':'Holiday calendar for employees.','rank':2,'chunk_id':'b'},
 {'content':'revenue '*700,'rank':3,'chunk_id':'c'}])
assert m['score_type']=='raw_logit'
assert next(x for x in r if x['chunk_id']=='c')['reranking_input']['truncated']
assert all(x['reranking_input']['scored_tokens']<=512 for x in r)
print(json.dumps(m))
print('PASS: actual paired tokenizer reports truncation and real classifier scores')"""))
    a,b,outsider=account(),Client(),account()
    member=f"context-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    b.request("/auth/accept-invite","POST",{"email":member,"password":secrets.token_urlsafe(24),"token":token},201)
    docs=[]
    try:
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            finance=upload(a,Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf"),visibility="private")["id"]
            docs.append(finance);ready(a,finance)
            distract=root/"contract.txt";distract.write_text("INR 849212 contract settlement. Supplier invoice due in quarter three. Quarterly finance review.")
            other=upload(a,distract)["id"];docs.append(other);ready(a,other)
            question="What was Q3 revenue in INR?"
            result=context(a,question)
            assert result["effective_mode"]=="hybrid_rerank" and result["reranker"]["score_type"]=="raw_logit"
            scores=[row["reranking_score"] for row in result["reranked_results"]]
            assert scores and scores==sorted(scores,reverse=True)
            assert any(r["document_id"]==finance and "1200000" in r["content"] and any(s.get("page")==2 for s in r["provenance"]["sources"]) for r in result["evidence"])
            assert sum(r["context_tokens"] for r in result["evidence"])==result["context_tokens"]<=result["context_budget"]
            assert len({r["evidence_id"] for r in result["evidence"]})==len(result["evidence"])
            print("Reranker:",result["reranker"])
            for row in result["reranked_results"]:
                print("  RRF rank",row["retrieval_rank"],"rerank",row["reranking_rank"],"logit",round(row["reranking_score"],4),row["title"],[s["locator"] for s in row["provenance"]["sources"]])
            print("Evidence:",[(x["evidence_order"],x["title"],x["context_tokens"],x["evidence_id"]) for x in result["evidence"]])
            print("Timings:",json.dumps(result["timings_ms"]))
            print("PASS: real cross-encoder ranking, finance evidence and exact context-budget accounting")
            assert not rows(context(outsider,question,document_id=finance))
            assert not rows(context(b,question,document_id=finance))
            grant=a.request(f"/documents/{finance}/grants","POST",{"email":member},201)
            assert context(b,question,document_id=finance)["evidence"]
            a.request(f"/documents/{finance}/grants/{grant['user_id']}","DELETE")
            assert not rows(context(b,question,document_id=finance))
            print("PASS: no unauthorized passage in any ranking or evidence trace")
            policy=root/"policy.txt"
            policy.write_text("The remote work policy permits three days of remote work each week. "+" ".join(f"Section {i} describes employee scheduling and approval procedures." for i in range(1,16)))
            doc=upload(a,policy)["id"];docs.append(doc);ready(a,doc)
            a.request(f"/documents/{doc}/chunks/rebuild","POST",{"strategy":"parent_child","max_tokens":64,"overlap":8},202)
            ready(a,doc)
            expanded=context(a,"remote work policy",mode="lexical",document_id=doc,context_budget=2048)
            assert any(e["expanded"] and e["parent_id"] for e in expanded["evidence"])
            small=context(a,"remote work policy",mode="lexical",document_id=doc,context_budget=128)
            assert small["context_tokens"]<=128 and small["context_omissions"]
            print("PASS: authorized parent expansion and explicit budget omissions")
            # Actual CSV chunk includes first-row context; selection cannot cut a row.
            csv=upload(a,Path("datasets/generated/tenant-1/HR/tenant-1-hr-03.csv"))["id"]
            docs.append(csv);ready(a,csv)
            inspected=a.request(f"/documents/{csv}/chunks?limit=100")["items"]
            row=next(x for x in inspected if any(s.get("role")=="first_row_context" for s in x["provenance"]["sources"]))
            table=context(a,row["content"],mode="lexical",document_id=csv,context_budget=2048,top_k=6,max_per_document=6)
            evidence=[x for x in table["evidence"] if any(s.get("role")=="first_row_context" for s in x["provenance"]["sources"])]
            assert evidence and all(any(c["content"]==e["content"] for c in inspected) for e in evidence)
            print("PASS: table header provenance and complete row content retained")
    finally:
        for doc in reversed(docs):a.request("/documents/"+doc,"DELETE")
        for client in (a,b,outsider):client.request("/auth/logout","POST")
    print("GROUP 2D RERANKING AND CONTEXT ACCEPTANCE PASSED")

if __name__=="__main__":main()
