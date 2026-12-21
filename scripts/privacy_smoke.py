"""Synthetic real API acceptance. Hosted positive check is explicit and quota-aware."""
import argparse,secrets,tempfile,time
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready,operator
from batch1_finish_smoke import upload

smoke.BASE="http://127.0.0.1:37880/api/v1"
SOURCE="Alice Morgan submitted the request. Email: staff@example.invalid. Phone: +91 00000 12345. National ID: DEMO-12345. Bank account: 000012345678. Card 4111 1111 1111 1111. Employee ID: EMP-TEST42."
SAFE="Annual leave entitlement is 24 days per year."
def main():
    p=argparse.ArgumentParser();p.add_argument("--generation",action="store_true");args=p.parse_args()
    a,b,foreign=account(),Client(),account()
    member=f"privacy-{uuid4().hex}@example.com"
    inv=a.request("/organizations/invitations","POST",{"email":member},201)
    b.request("/auth/accept-invite","POST",{"email":member,"token":inv["token"],"password":secrets.token_urlsafe(24)},201)
    ids=[];conversations=[]
    try:
        policy=a.request("/privacy/policy")
        assert policy["external_policy"]=="block_on_detection_or_scan_failure"
        body={"types":policy["types"]}
        with tempfile.TemporaryDirectory() as temp:
            def add(name,source,visibility="organization"):
                path=Path(temp)/name;path.write_text(source)
                d=upload(a,path,visibility=visibility)["id"];ids.append(d);ready(a,d);return d
            d=add("privacy-synthetic.txt",SOURCE,"private")
            def call(c,method="preview",expected=200,selection=body):
                return c.request("/privacy/"+d+"/"+method,"POST",selection,expected=expected,timeout=90)
            for c in (b,foreign,Client()):
                for operation in ("preview","export"):
                    call(c,operation,401 if c not in (b,foreign) else 404)
            masked=call(a);export=call(a,"export")
            assert export==masked and masked["version"]==1
            content=" ".join(s["content"] for s in masked["sections"])
            for raw in ("Alice Morgan","staff@example.invalid","+91 00000 12345","DEMO-12345","000012345678","4111 1111 1111 1111","EMP-TEST42"):
                assert raw not in content,"Expected synthetic value not masked"
            assert set(masked["counts"])==set(body["types"])
            subset=call(a,selection={"types":["email"]})
            assert subset["counts"]=={"email":1} and "Alice Morgan" in subset["sections"][0]["content"]
            assert a.request("/documents/"+d+"/sections")[0]["content"]==SOURCE
            print("PASS: real local NER and rules, configurable masked preview, JSON export and unchanged original")
            grant=a.request("/documents/"+d+"/grants","POST",{"email":member},201)
            assert call(b)==masked and call(b,"export")==masked
            a.request("/documents/"+d+"/grants/"+grant["user_id"],"DELETE")
            call(b,expected=404);call(b,"export",404)
            call(foreign,expected=404)
            a.request("/documents/"+d,"DELETE");ids.remove(d)
            call(a,expected=404);call(a,"export",404)
            print("PASS: authentication, same-tenant private and foreign denial, grant, revocation and deletion")
            # One genuinely blocked hosted call with synthetic user input and then
            # one with synthetic source evidence. No provider budget may be reserved.
            cfg=a.request("/models/status")
            if cfg["configured"] and cfg["external"]:
                clean=add("privacy-clean-policy.txt",SAFE)
                sensitive=add("privacy-sensitive-policy.txt",SAFE+" Email: staff@example.invalid.")
                a.request("/organizations/generation-policy","PUT",{"allowed":True})
                usage_code="from app.chat_store import used_requests\nfrom app.llm import Config\nprint(used_requests(Config()))"
                used=int(operator(usage_code))
                def ask(doc,q):
                    r=a.request("/chat","POST",{"query":q,"document_id":doc,"allow_external":True},timeout=180)
                    conversations.append(r["conversation_id"]);return r
                for doc,q in ((clean,"How many annual leave days? Contact staff@example.invalid."),(sensitive,"How many annual leave days?")):
                    r=ask(doc,q)
                    assert r["status"]=="provider_unavailable" and not r["citations"],r["status"]
                    assert any("privacy_sensitive_data_detected" in x for x in r["limitations"]),r["limitations"]
                    assert r["usage"]["provider_attempts"][-1]["status"]=="privacy_sensitive_data_detected"
                    assert int(operator(usage_code))==used
                print("PASS: live gateway blocks synthetic PII in query and source, zero hosted quota consumed")
                if args.generation:
                    r=ask(clean,"How many annual leave days?")
                    assert r["status"] in {"answered","partially_answered"} and "24" in r["answer"] and r["citations"],r["limitations"]
                    assert any(c["document_id"]==clean for c in r["citations"]) and r["provider"]==cfg["provider"]
                    print("PASS: real hosted inference still works for clean authorized evidence:",r["model"])
                else:print("Hosted positive acceptance not requested; run with --generation when quota permits.")
            elif args.generation:
                raise SystemExit("Hosted acceptance requires a configured external provider.")
            else:print("Hosted gateway integration deferred: no configured external provider.")
    finally:
        a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for cid in conversations:a.request("/conversations/"+cid,"DELETE")
        for doc in ids:a.request("/documents/"+doc,"DELETE")
        for c in (a,b,foreign):c.request("/auth/logout","POST")
    print("GROUP 3E2B PRIVACY ACCEPTANCE PASSED")
if __name__=="__main__":main()
