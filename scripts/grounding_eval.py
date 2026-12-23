"""One bounded, serial synthetic hosted generation experiment (explicit opt-in)."""
import argparse
import fcntl
import hashlib
import json
import signal
import time
from pathlib import Path
from uuid import uuid4

import evaluation_run as runner
from eval_registry import ROOT,load_registry
from rag_matrix import fixture
from grounding_metrics import grade,aggregate
from evaluate_retrieval import memory_snapshot

def run(args):
    entries=load_registry()
    meta,data=entries["meridian-grounding-v1"]
    cases=[c for c in data["cases"] if c["split"]=="development"]
    prior=None
    if args.retry_report:
        prior=json.loads(Path(args.retry_report).read_text())
        record=runner.store("read",id=prior["id"])
        if (not prior["complete"] or record["status"]!="completed" or prior["dataset"]!=meta["id"]
                or prior["config"]["dataset_sha256"]!=meta["sha256"] or record["config"]!=prior["config"]
                or runner.latest(record)!=prior["rows"] or set(prior["rows"])!={c["id"] for c in cases}):
            raise ValueError("Original complete development run does not match persisted benchmark")
        failed={k:r for k,r in prior["rows"].items() if r["outcome"]!="pass"}
        if not failed or any(r["outcome"]!="error" or r.get("issues") or r.get("acl") is not True
                            or not any(a["status"]=="privacy_sensitive_data_detected" for a in r.get("response",{}).get("usage",{}).get("provider_attempts",[]))
                            for r in failed.values()):
            raise ValueError("Retry mode is limited to privacy-blocked errors with no integrity failure")
        cases=[c for c in cases if c["id"] in failed]
        print("RETRY_OF",prior["id"],"CASES",[c["id"] for c in cases],flush=True)
    runner.store("register",datasets=[m for m,d in entries.values()])
    rid=str(uuid4())
    out=ROOT/"data/evaluation"/("grounding-"+rid+".json")
    report={"id":rid,"dataset":meta["id"],"complete":False,"rows":{}}
    rows=report["rows"]
    def save():
        tmp=out.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
        tmp.replace(out)
    with fixture(data,"development",generation_allowed=True,with_foreign=True) as (member,docs,denied,inventory,chunks,foreign):
        status=member.request("/models/status")
        if not status["configured"] or not status["external"] or not status["external_policy"]:
            raise RuntimeError("Configured hosted provider and synthetic organization policy required")
        # Seven generation-eligible cases, each at most two generation validation attempts.
        # The structured operation, clarification, unsupported action, consent probe and private denial use no hosted calls.
        required=2*sum(c["kind"] not in {"consent","denied"} and not c["advanced"] for c in cases)
        if status["daily_request_limit"]-status["daily_requests_used"]<required:
            raise RuntimeError(f"At least {required} primary provider requests must remain")
        config=dict(runner.snapshot(member),dataset_sha256=meta["sha256"],split="development",cases=[c["id"] for c in cases],
                    generation_enabled=True,external=True,mode="hybrid_rerank",top_k=5,context_budget=1024,
                    rubric_sha256=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("grounding_metrics.py").read_bytes()).hexdigest())
        if prior:config["retry_of"]=prior["id"]
        report.update(config=config,inventory=inventory,memory_before=memory_snapshot(),primary_usage_before=status["daily_requests_used"])
        runner.store("start",id=rid,dataset=meta["id"],config=config)
        active=True
        try:
            for case in cases:
                if runner.STOP:break
                start=time.monotonic()
                conversation=None
                try:
                    conversation=member.request("/conversations","POST",{"title":"Synthetic grounding evaluation"},201)["id"]
                    params=dict(query=case["query"],conversation_id=conversation,mode="hybrid_rerank",top_k=5,candidate_k=20,rerank_k=16,context_budget=1024,expand_parents=False,
                                allow_external=case["kind"] not in {"consent","denied"} and not case["advanced"],advanced_query=case["advanced"])
                    if case.get("scope"):params["document_id"]=docs[case["scope"]]
                    response=member.request("/chat","POST",params,timeout=180)
                    allowed=set(docs.values())-denied
                    if case.get("scope"):allowed&={docs[case["scope"]]}
                    if any(e["document_id"] not in allowed for e in response["evidence_supplied"]+response["citations"]):
                        # Never archive or print potentially unauthorized content.
                        row=dict(outcome="fail",status=response["status"],kind=case["kind"],acl=False,issues=["authorization_or_scope"])
                    else:
                        previews={};foreign_denied={}
                        for c in response["citations"]:
                            cid=c["citation_id"];path="/citations/"+str(cid)
                            # Never follow a server-supplied external URL.
                            if c["preview_url"]!="/api/v1"+path:continue
                            try:previews[cid]=member.request(path)
                            except Exception:pass
                            try:
                                foreign.request(path,expected=404)
                                foreign_denied[cid]=True
                            except Exception:foreign_denied[cid]=False
                        row=grade(case,response,docs,denied,chunks,previews,foreign_denied)
                        row["response"]={k:response[k] for k in ("answer","claims","citations","evidence_supplied","limitations","follow_up_questions","provider","model","prompt_version","usage","generation_attempts","generation_validation_errors","timings_ms")}
                        row["provider_completed"]=any(x["status"]=="completed" for x in response["usage"].get("provider_attempts",[]))
                        row["query_analysis"]=response.get("query_analysis")
                except Exception as exc:
                    row=dict(outcome="error",kind=case["kind"],error_type=type(exc).__name__)
                finally:
                    if conversation:
                        try:member.request("/conversations/"+conversation,"DELETE")
                        except Exception:print("WARNING: synthetic conversation cleanup failed",flush=True)
                row["wall_ms"]=(time.monotonic()-start)*1000
                rows[case["id"]]=row
                runner.store("append",id=rid,case=case["id"],result=row)
                report["aggregate"]=aggregate(rows)
                save()
                print(case["id"],row["outcome"],row.get("status"),row.get("issues"),row.get("error_type"),flush=True)
                if row.get("acl") is False:break
            report["complete"]=len(rows)==len(cases)
            report["memory_after"]=memory_snapshot()
            report["primary_usage_after"]=member.request("/models/status")["daily_requests_used"]
            report["aggregate"]=aggregate(rows)
            runner.store("finish",id=rid,status="completed" if report["complete"] else "paused",completion=report["aggregate"])
            active=False
            save()
        finally:
            if active:runner.store("finish",id=rid,status="failed")
    print("GROUNDING_REPORT",out,flush=True)
    print(json.dumps(report["aggregate"],indent=2),flush=True)
    record=runner.store("read",id=rid)
    assert runner.latest(record)==rows
    assert report["complete"] and record["status"]=="completed","Incomplete run"
    assert not any(r.get("acl") is False or r.get("issues") for r in rows.values()),"Security or citation integrity failure"
    if prior:
        # The original run and retry use separate image/config snapshots and
        # durable rows. Never rewrite the original run or present as one run.
        merged={**prior["rows"],**rows}
        report["recovery_summary"]={"original_run":prior["id"],"retry_run":rid,
            "retained_case_ids":sorted(set(prior["rows"])-set(rows)),
            "retried_case_ids":sorted(rows),"aggregate_across_runs":aggregate(merged)}
        save()
        print("RECOVERY_SUMMARY",json.dumps(report["recovery_summary"],indent=2),flush=True)
        assert all(r["outcome"]=="pass" and r.get("provider_completed") for r in rows.values()),"Targeted hosted cases did not pass"
        print("GROUP 4B3 TARGETED PRIVACY RECOVERY PASSED; ORIGINAL RUN PRESERVED")
        return
    assert rows["G005"]["outcome"]==rows["G009"]["outcome"]=="pass","ACL or consent gate regression"
    assert any(r["outcome"]=="pass" and r.get("provider_completed") and r["kind"]=="answer" for r in rows.values()),"No verified live hosted answer"
    assert any(r["outcome"]=="pass" and r["kind"]=="abstain" for r in rows.values()),"No verified abstention"
    assert not any(r["outcome"]=="error" for r in rows.values()),"Provider/transport errors recorded; not successful answers"
    print("PASS: durable actual responses, authorized citation previews, cross-tenant denial, hosted consent gate and abstention")
    print("GROUP 4B3 GROUNDING EXECUTION COMPLETED; QUALITY RECORDED SEPARATELY")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--hosted",action="store_true",help="Allow only frozen fictional fixtures to be sent to configured provider")
    parser.add_argument("--retry-report",help="Retry only privacy-blocked cases from a verified persisted complete development run")
    args=parser.parse_args()
    if not args.hosted:parser.error("Explicit --hosted required; no external call made")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(args)

if __name__=="__main__":main()
