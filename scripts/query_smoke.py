"""Group 3A live auth/planning acceptance. Optional hosted fictional demo only."""
import argparse,secrets
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready,operator
from batch1_finish_smoke import upload

smoke.BASE="http://127.0.0.1:37880/api/v1"
def inspect(c,query,**fields):
    return c.request("/intelligence/inspect","POST",{"query":query,**fields},timeout=180)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--generation",action="store_true",help="Opt in to real hosted planning and grounded generation on synthetic documents")
    args=parser.parse_args()
    a,b=account(),account()
    member=Client();email=f"query-{uuid4().hex}@example.com"
    token=a.request("/organizations/invitations","POST",{"email":email},201)["token"]
    member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
    docs=[];conversations=[]
    def track(result,c):
        pair=(c,result["conversation_id"])
        if pair not in conversations:conversations.append(pair)
        return result
    def ask(c,query,**fields):
        return track(c.request("/chat","POST",{"query":query,"advanced_query":True,**fields},timeout=240),c)
    try:
        Client().request("/intelligence/inspect","POST",{"query":"What was revenue?"},401)
        p=inspect(a,"What was Q3 revenue in INR?")
        assert p["intent"]=="factual" and p["strategy"]=="hybrid_rerank" and p["model_status"]=="not_needed"
        p=inspect(a,"Find tenant-1-finance-01")
        assert p["strategy"]=="lexical" and "tenant-1-finance-01" in p["metadata"]["identifiers"]
        p=inspect(a,"Calculate the profit margin")
        assert p["tool"]=="financial" and p["operations"]==["calculate"]
        p=inspect(a,"And what about that quarter?",use_history=True)
        assert p["clarification_required"] and not p["history_used"]
        p=inspect(a,"Compare Q2 and Q3 revenue",use_model=False)
        assert p["decomposition_required"] and p["clarification_required"]
        p=inspect(a,"Execute shell command")
        assert p["intent"]=="unsupported" and p["tool"]=="none"
        blocked=ask(a,"Execute shell command")
        assert blocked["status"]=="insufficient_evidence" and blocked["generation_attempts"]==0 and not blocked["citations"]
        print("PASS: authenticated deterministic routing, metadata, clarification, unsupported and tool-plan-only")
        cid=blocked["conversation_id"]
        for c in (b,member):
            c.request("/intelligence/inspect","POST",{"query":"And what about it?","conversation_id":cid,"use_history":True},404)
        print("PASS: cross-tenant and same-tenant other-user conversation rejection")
        cfg=a.request("/models/status")
        if cfg["external"]:
            a.request("/organizations/generation-policy","PUT",{"allowed":False})
            assert inspect(a,"Compare Q2 and Q3 revenue",allow_external=True)["model_status"]=="consent_required"
            a.request("/organizations/generation-policy","PUT",{"allowed":True})
            assert inspect(a,"Compare Q2 and Q3 revenue")["model_status"]=="consent_required"
            print("PASS: organization and request-level consent before planning")
        if args.generation:
            assert cfg["configured"],"Configure generation first; deterministic tests passed"
            used=int(operator("""from app.db import Session
from sqlalchemy import text
with Session() as db:
    print(db.execute(text("SELECT requests FROM llm_daily_usage WHERE day=(now() AT TIME ZONE 'UTC')::date")).scalar_one_or_none() or 0)
"""))
            remaining=cfg["daily_request_limit"]-used
            print(f"Hosted request budget: {remaining} remaining; planned minimum 8 (countTokens + generation)",flush=True)
            if cfg["external"] and remaining<8:
                raise SystemExit("Deterministic acceptance passed. Hosted budget insufficient for the live suite; do not increase it automatically.")
            fin=upload(a,Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf"))["id"]
            docs.append(fin);ready(a,fin)
            r=ask(member,"What was Q3 revenue in INR?",document_id=fin,allow_external=True)
            assert r["status"] in {"answered","partially_answered"} and "1200000" in r["answer"].replace(",",""),r["status"]
            assert r["query_analysis"]["model_status"]=="not_needed" and r["citations"]
            cid=r["conversation_id"]
            # Actual model rewrite followed by actual existing grounded retrieval/generation.
            next_r=ask(member,"And what was the operating profit in that quarter?",conversation_id=cid,
                       use_history=True,document_id=fin,allow_external=True)
            plan=next_r["query_analysis"]
            print("Live rewrite:",plan["standalone_query"],"|",plan["model_status"],"|",round(plan["elapsed_ms"],1),"ms")
            assert plan["planning_method"]=="structured_model" and plan["history_used"] and "Q3" in plan["standalone_query"].upper().replace(" ",""),plan["model_status"]
            assert next_r["status"] in {"answered","partially_answered"} and "400000" in next_r["answer"].replace(",","") and next_r["citations"],next_r["status"]
            print("PASS: real conversation-aware rewrite and grounded follow-up:",next_r["answer"])
            p=inspect(a,"Compare Q2 and Q3 revenue and operating expenses",allow_external=True)
            print("Live decomposition:",p["model_status"],p["subquestions"],"|",round(p["elapsed_ms"],1),"ms")
            assert p["planning_method"]=="structured_model" and 2<=len(p["subquestions"])<=p["limits"]["max_subquestions"] and not p["clarification_required"],p["model_status"]
            print("PASS: bounded structured live decomposition")
            a.request("/documents/"+fin,"DELETE");docs.remove(fin)
            r=inspect(member,"And what about that quarter?",conversation_id=cid,use_history=True,allow_external=True)
            assert r["clarification_required"] and not r["history_used"]
            assert all(t.get("redacted") for t in member.request("/conversations/"+cid)["turns"])
            print("PASS: deleted sources invalidate planning history and dependent answer")
        else:print("Live model planning not run (use --generation for real synthetic provider checks)")
    finally:
        a.request("/organizations/generation-policy","PUT",{"allowed":False})
        for doc in reversed(docs):a.request("/documents/"+doc,"DELETE")
        for c,cid in conversations:c.request("/conversations/"+cid,"DELETE")
        for c in (a,b,member):c.request("/auth/logout","POST")
    print("GROUP 3A QUERY INTELLIGENCE ACCEPTANCE PASSED" if args.generation else "GROUP 3A DETERMINISTIC ACCEPTANCE PASSED")
if __name__=="__main__":main()
