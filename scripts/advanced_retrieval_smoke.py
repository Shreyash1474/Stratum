"""Small paired live retrieval evaluation on fictional labeled business documents."""
import argparse,json,secrets,tempfile
from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready,operator
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

def search(c,query,workflow,**options):
    return c.request("/intelligence/retrieve","POST",{"query":query,"workflow":workflow,"top_k":5,**options},timeout=240)

def ids(r):
    all_rows=[x for k in ("results","lexical_results","dense_results","reranked_results","evidence") for x in r[k]]
    all_rows.extend(x for b in r["advanced_trace"]["branches"] for x in b["ranking"])
    return {x["document_id"] for x in all_rows}

def metric(r,expected):
    ordered=list(dict.fromkeys(e["document_id"] for e in r["evidence"]))[:5]
    hit=set(ordered)&expected
    return {"precision_at_5":len(hit)/5,"recall_at_5":len(hit)/len(expected),"mrr_at_5":next((1/i for i,d in enumerate(ordered,1) if d in expected),0),
            "coverage":r["advanced_trace"]["coverage"]["status"],"branches":r["advanced_trace"]["branch_count"],"latency_ms":round(r["timings_ms"]["total"],2)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--generation",action="store_true");p.add_argument("--generation-only",action="store_true");args=p.parse_args()
    a,b=account(),account();member=Client()
    email=f"advanced-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
    created=[];conversations=[]
    fixtures={
        "supplier-contract":"Contract ID: CON-2026-001\nSupplier: Fictional Nimbus Supply\nSupplier contract requires security audits. The contract is governed by policy POL-SEC-009.\nMonthly audit evidence must be submitted.",
        "security-policy":"Policy ID: POL-SEC-009\nCybersecurity policy: Supplier security audits require annual independent assessments and quarterly reports.",
        "finance-q2":"Q2 revenue (INR): 1000000\nQ2 expenses (INR): 700000",
        "finance-q3":"Q3 revenue (INR): 1200000\nQ3 operating expenses (INR): 800000\nQ3 operating profit (INR): 400000",
        "procurement":"Vendor missed delivery deadline remedies: service credit INR 10000",
        "hr":"Annual leave days: 24\nRemote work days per week: 2",
        "private-policy":"Policy ID: POL-HIDDEN-010\nRestricted budget INR: 143211",
    }
    d={}
    def add(c,key,content,visibility="organization"):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/(key+".txt");path.write_text(content)
            doc=upload(c,path,visibility=visibility)["id"];created.append((c,doc));ready(c,doc)
            return doc
    try:
        for key,content in fixtures.items():
            if args.generation_only and key not in {"supplier-contract","security-policy"}:continue
            d[key]=add(a,key,content,"private" if key=="private-policy" else "organization")
        multi="Which supplier contracts require security audits and what does the cybersecurity policy require?"
        if not args.generation_only:
            outsider=add(b,"foreign-policy","Policy ID: POL-SEC-009\nSupplier security audits require unrelated external reporting.")
            denied={d["private-policy"],outsider}
            pairs=[
                ("What are late delivery penalties?","multi_query",{"procurement"},{}),
                ("Compare Q2 revenue and Q3 operating profit","decomposition",{"finance-q2","finance-q3"},{"subquestions":[{"query":"What was Q2 revenue?","depends_on":[]},{"query":"What was Q3 operating profit?","depends_on":[]}]}),
                (multi,"multi_hop",{"supplier-contract","security-policy"},{}),
                ("How many annual leave days?","adaptive",{"hr"},{}),
            ]
            measured=[]
            for question,workflow,labels,options in pairs:
                expected={d[label] for label in labels}
                for mode in ("baseline",workflow):
                    r=search(member,question,mode,**(options if mode==workflow else {}))
                    assert not ids(r)&denied
                    assert r["advanced_trace"]["branch_count"]<=7
                    assert r["context_tokens"]<=r["context_budget"]
                    result=metric(r,expected);measured.append({"question":question,"workflow":mode,**result})
                    print(mode,question,json.dumps(result),flush=True)
                    if mode==workflow:
                        assert expected<={e["document_id"] for e in r["evidence"]},(workflow,result)
                        if mode=="multi_query":assert r["advanced_trace"]["branch_count"]>1
                        if mode=="decomposition":assert r["advanced_trace"]["coverage"]["covered_groups"]==2
                        if mode=="multi_hop":assert any(l["verified"] and l["selected"] for l in r["advanced_trace"]["links"]),r["advanced_trace"]["links"]
            unknown=search(member,"What is Mars office lease renewal date in 2099?","corrective")
            assert unknown["advanced_trace"]["coverage"]["status"] in {"missing","irrelevant"}
            assert len(unknown["advanced_trace"]["corrections"])==2
            assert not ids(unknown)&denied
            for mode in ("multi_query","corrective","multi_hop"):
                r=search(member,"Find restricted budget POL-HIDDEN-010",mode,document_id=d["private-policy"])
                assert not ids(r)
            assert not ids(search(b,multi,"multi_hop",document_id=d["supplier-contract"]))
            assert not ids(search(member,multi,"multi_hop",document_id=d["supplier-contract"]))&denied
            scoped=search(member,multi,"multi_hop",document_id=d["supplier-contract"])
            assert not any(l["verified"] for l in scoped["advanced_trace"]["links"])
            assert scoped["advanced_trace"]["coverage"]["status"]!="sufficient"
            print("PASS: bounded corrections, real linked-policy evidence, immutable ACL and explicit scope across all branches")
            out=Path("data/evaluation")/("advanced-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:6])
            out.mkdir(parents=True);(out/"comparison.json").write_text(json.dumps(measured,indent=2)+"\n")
            print("Actual paired evaluation:",out)
        if args.generation or args.generation_only:
            cfg=a.request("/models/status")
            used=int(operator("""from app.chat_store import used_requests
from app.llm import Config
print(used_requests(Config()))
"""))
            if not cfg["configured"] or (cfg["external"] and cfg["daily_request_limit"]-used<(4 if cfg["provider"]=="gemini" else 2)):
                raise SystemExit("Local retrieval complete; hosted acceptance deferred due to configuration or quota. Run --generation-only later.")
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            r=member.request("/chat","POST",{"query":multi,"advanced_query":True,"allow_external":True},timeout=240)
            conversations.append(r["conversation_id"])
            print("Live advanced answer:",r["answer"],r.get("advanced_retrieval"),flush=True)
            print("Generation limitations:",r.get("limitations"),flush=True)
            print("Generation attempts:",r.get("generation_attempts"),flush=True)
            print("Validation errors:",r.get("generation_validation_errors"),flush=True)
            print("Identifier citation completions:",r.get("identifier_citation_completions"),flush=True)
            print("Generation usage:",r.get("usage"),flush=True)
            print("Generation provider/model:",r.get("provider"),r.get("model"),flush=True)
            print("Citation mode:",r.get("citation_mode"),flush=True)
            plan=r.get("query_analysis") or {}
            print("Query planning:",{k:plan.get(k) for k in ("planning_method","model_status","strategy","clarification_required")},flush=True)
            assert plan.get("planning_method")=="deterministic" and plan.get("model_status")=="not_needed", "Explicit linked question must not require hosted planning"

            assert r["provider"]==cfg["provider"],"Provider acceptance requires the primary, not fallback"
            if cfg["provider"]=="groq":assert r.get("citation_mode")=="server_excerpt_ids","Actual Groq evidence ID grounding required"
            assert r["status"] in {"answered","partially_answered"} and r["citations"] and r["advanced_retrieval"]["workflow"]=="multi_hop",r["status"]
            assert {d["supplier-contract"],d["security-policy"]}<={e["document_id"] for e in r["evidence_supplied"]}
            assert {d["supplier-contract"],d["security-policy"]}<={c["document_id"] for c in r["citations"]},"Both linked documents must be cited"
            for c in r["citations"]:member.request(c["preview_url"].removeprefix("/api/v1"))
            print("PASS: hosted advanced chat cites authorized linked documents")
        else:print("Hosted generation not run; use --generation-only when quota permits.")
    finally:
        a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for c,cid in [(member,x) for x in conversations]:c.request("/conversations/"+cid,"DELETE")
        for owner,doc in reversed(created):owner.request("/documents/"+doc,"DELETE")
        for c in (a,b,member):c.request("/auth/logout","POST")
    print("GROUP 3B LIVE GENERATION ACCEPTANCE PASSED" if args.generation_only else "GROUP 3B ADVANCED RETRIEVAL ACCEPTANCE PASSED")
if __name__=="__main__":main()
