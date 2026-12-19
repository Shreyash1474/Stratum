"""Live acceptance only; no simulated LLM. Uses fictional demo documents."""
import json,secrets,tempfile
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload

# Direct loopback backend avoids development frontend proxy timeouts.
smoke.BASE="http://127.0.0.1:37880/api/v1"
def ask(c,query,**fields):
    return c.request("/chat","POST",{"query":query,**fields},timeout=180)

def main():
    a,b,outsider=account(),Client(),account()
    member=f"chat-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    b.request("/auth/accept-invite","POST",{"email":member,"password":secrets.token_urlsafe(24),"token":token},201)
    docs=[];conversations=[]
    def track(r,c):
        pair=(c,r["conversation_id"])
        if pair not in conversations:conversations.append(pair)
        return r
    try:
        meta=a.request("/models/status")
        assert meta["configured"],"Provider disabled; run scripts/configure_generation.py first"
        print("Generation configuration:",meta)
        print("Provider connectivity:",a.request("/models/generation/check","POST",timeout=90))
        finance=upload(a,Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf"))["id"]
        docs.append(finance);ready(a,finance)
        question="What was Q3 revenue in INR?"
        a.request("/organizations/generation-policy","PUT",{"allowed":False})
        if meta["external"]:
            denied=track(ask(a,question,document_id=finance,allow_external=True),a)
            assert denied["status"]=="provider_unavailable" and not denied["evidence_supplied"]
            b.request("/organizations/generation-policy","PUT",{"allowed":True},403)
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            denied=track(ask(a,question,document_id=finance),a)
            assert denied["status"]=="provider_unavailable" and not denied["evidence_supplied"]
            print("PASS: explicit external policy and per-request consent")
        answer=track(ask(b,question,document_id=finance,allow_external=True),b)
        print("Generated answer:",answer["answer"],"status:",answer["status"])
        print("Provider/model:",answer["provider"],answer["model"],"usage:",answer["usage"],"timing:",answer["timings_ms"])
        assert answer["status"] in {"answered","partially_answered"},answer
        assert "1200000" in answer["answer"].replace(",","").replace(" ",""),answer
        assert answer["citations"] and any(c["document_id"]==finance and any(s.get("page")==2 for s in c["provenance"]["sources"]) for c in answer["citations"])
        cid=answer["conversation_id"];citation=answer["citations"][0]
        preview=b.request(citation["preview_url"].removeprefix("/api/v1"))
        assert preview["source_excerpt"]==citation["source_excerpt"]
        outsider.request(citation["preview_url"].removeprefix("/api/v1"),expected=404)
        a.request("/conversations/"+cid,expected=404)
        b.request("/conversations/"+cid,"PATCH",{"title":"Finance verification"})
        assert b.request("/conversations/"+cid)["title"]=="Finance verification"
        print("PASS: genuine generated answer, server citation preview and user-private conversation")
        no=track(ask(outsider,question,document_id=finance,allow_external=True),outsider)
        assert no["status"]=="insufficient_evidence" and not no["citations"] and not no["evidence_supplied"]
        unknown=track(ask(b,"What is the Mars office's 2099 lease renewal date?",document_id=finance,allow_external=True),b)
        assert unknown["status"]=="insufficient_evidence",unknown
        print("PASS: unauthorized and unanswerable questions abstain")
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"private.txt";p.write_text("Confidential project ZETA-831. Budget INR 143211.")
            doc=upload(a,p,visibility="private")["id"];docs.append(doc);ready(a,doc)
            if meta["external"]:
                private=track(ask(a,"What is the ZETA-831 budget?",document_id=doc,allow_external=True),a)
                assert private["status"]=="insufficient_evidence" and not private["evidence_supplied"]
                print("PASS: private document excluded from hosted generation")
        stream_body=json.dumps({"query":question,"document_id":finance,"allow_external":True,"conversation_id":cid}).encode()
        from urllib.request import Request
        with b.opener.open(Request(smoke.BASE+"/chat/stream",data=stream_body,headers={"Content-Type":"application/json"}),timeout=180) as res:
            raw=res.read().decode()
        assert "event: response_completed" in raw and "event: response_delta" in raw and "event: error" not in raw
        complete=next(json.loads(line[6:]) for block in raw.split("\n\n") if block.startswith("event: response_completed") for line in block.splitlines() if line.startswith("data: "))
        assert complete["status"] in {"answered","partially_answered"}
        print("PASS: SSE observable stages and validated answer deltas")
        a.request("/documents/"+finance,"DELETE");docs.remove(finance)
        b.request(citation["preview_url"].removeprefix("/api/v1"),expected=404)
        assert any(t.get("redacted") for t in b.request("/conversations/"+cid)["turns"])
        print("PASS: document deletion invalidates citation and stored answer access")
    finally:
        a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for doc in reversed(docs):a.request("/documents/"+doc,"DELETE")
        for client,cid in conversations:client.request("/conversations/"+cid,"DELETE")
        for client in (a,b,outsider):client.request("/auth/logout","POST")
    print("GROUP 2E GROUNDED GENERATION ACCEPTANCE PASSED")

if __name__=="__main__":main()
