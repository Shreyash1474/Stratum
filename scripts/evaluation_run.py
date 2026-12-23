"""Bounded single-operator, local-only evaluation of synthetic fixtures."""
import argparse
import fcntl
import hashlib
import json
import os
import platform
import statistics
import secrets
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4
from eval_registry import ROOT,load_registry
from evaluate_advanced import metrics,ids
from evaluate_retrieval import memory_snapshot,percentile
import smoke

STOP=False
def stop(*_):
    global STOP
    STOP=True

def store(op,**kwargs):
    data=json.dumps(dict(op=op,**kwargs))
    p=subprocess.run(["docker","compose","exec","-T","backend","python","-m","app.eval_store"],input=data,text=True,capture_output=True,timeout=60,cwd=ROOT)
    if p.returncode:
        raise RuntimeError("Evaluation store failed (inspect backend operator logs)")
    return json.loads(p.stdout)

def latest(run):
    return {r["case_id"]:r["result"] for r in run["attempts"]}

def report(run):
    rows=latest(run)
    latencies=[r["wall_ms"] for r in rows.values() if "wall_ms" in r]
    metrics_keys=("recall_at_5","precision_at_5","mrr_at_5","labeled_evidence_coverage")
    aggregates={k:statistics.mean([r[k] for r in rows.values() if k in r]) for k in metrics_keys if any(k in r for r in rows.values())}
    return {"id":run["id"],"status":run["status"],"created_at":run.get("created_at"),"updated_at":run.get("updated_at"),
            "completion":run.get("completion"),"config":run["config"],"metrics":aggregates,
            "p50_wall_ms":percentile(latencies,.5),"p95_wall_ms":percentile(latencies,.95),"planned":len(run["config"]["cases"]),
            "recorded":len(rows),"passed":sum(r["outcome"]=="pass" for r in rows.values()),
            "failed":sum(r["outcome"]=="fail" for r in rows.values()),
            "diagnostic":sum(r["outcome"]=="diagnostic" for r in rows.values()),
            "errors":sum(r["outcome"]=="error" for r in rows.values()),"results":rows}

def compare(a,b):
    for key in ("dataset_id","cases","split","dataset_sha256"):
        x=a.get(key,a["config"].get(key)); y=b.get(key,b["config"].get(key))
        if x!=y: raise ValueError("Incompatible cohort: "+key)
    aa,bb=latest(a),latest(b)
    if set(aa)!=set(bb) or set(aa)!=set(a["config"]["cases"]):
        raise ValueError("Both runs must cover the same complete cohort")
    return {"n":len(aa),"baseline":a["id"],"candidate":b["id"],
            "regressions":[k for k in aa if aa[k]["outcome"]=="pass" and bb[k]["outcome"]!="pass"],
            "improvements":[k for k in aa if aa[k]["outcome"]!="pass" and bb[k]["outcome"]=="pass"],
            "baseline_metrics":report(a)["metrics"],"candidate_metrics":report(b)["metrics"],
            "baseline_p95_wall_ms":report(a)["p95_wall_ms"],"candidate_p95_wall_ms":report(b)["p95_wall_ms"],
            "baseline_config":a["config"],"candidate_config":b["config"],
            "held_out_selection_prohibited":True,"selected_configuration":None}

def snapshot(client):
    model=client.request("/models")
    models={k:{f:model[k].get(f) for f in ("model","revision","provider")} for k in ("embedding","reranker","generation")}
    # Hash the running image (not just the checkout), plus runner and metric source.
    image=subprocess.check_output(["docker","compose","images","-q","backend"],cwd=ROOT,text=True).strip()
    inference=subprocess.check_output(["docker","compose","images","-q","inference"],cwd=ROOT,text=True).strip()
    files=[Path(__file__),ROOT/"scripts/evaluate_advanced.py",ROOT/"scripts/eval_registry.py"]
    return {"models":models,"backend_image":image,"inference_image":inference,
            "runner_sha256":hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest(),
            "git":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "external":False,"concurrency":1,
            "hardware":{"logical_cpus":os.cpu_count(),"machine":platform.machine(),"os":platform.system(),"ram_kib":next((int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemTotal:")),None)},
            "runtime":store("runtime"),"random_seed":None,"generation_enabled":False}

def evaluate(client,c,docs,denied,config):
    start=time.monotonic()
    if c.get("adapter")=="routing":
        r=client.request("/intelligence/inspect","POST",{"query":c["query"],"use_model":False},timeout=config["timeout"])
        ok=r["intent"]==c["expected_intent"] and r["tool"]==c["expected_tool"]
        return {"outcome":"pass" if ok else "fail","intent_correct":r["intent"]==c["expected_intent"],"tool_correct":r["tool"]==c["expected_tool"],"wall_ms":(time.monotonic()-start)*1000}
    params={"query":c["query"],"workflow":config["workflow"],"mode":config["mode"],"top_k":5,"candidate_k":20,"rerank_k":16,"context_budget":1024,"allow_external":False}
    if c.get("scope"): params["document_id"]=docs[c["scope"]]
    r=client.request("/intelligence/retrieve","POST",params,timeout=config["timeout"])
    found=ids(r)
    acl=not bool(found&denied)
    scope=not c.get("scope") or found<={docs[c["scope"]]}
    trace=r["advanced_trace"]
    bounded=trace["branch_count"]<=7 and len(trace["corrections"])<=2 and r["context_tokens"]<=r["context_budget"]
    result={"acl":acl,"scope":scope,"bounded":bounded,"coverage":trace["coverage"]["status"],"wall_ms":(time.monotonic()-start)*1000,"latency_ms":r["timings_ms"]["total"],"context_tokens":r["context_tokens"]}
    if not (acl and scope and bounded):
        return dict(result,outcome="fail",failure="security_or_bounds")
    if c.get("authorization")=="denied" or c.get("kind")=="denied":
        return dict(result,outcome="fail" if found else "pass",failure="denied_scope" if found else None)
    if not c["relevant"]:
        return dict(result,outcome="diagnostic",reason="retrieval_only_not_generation_abstention")
    result.update(metrics(r,c["relevant"],docs))
    if c.get("adapter")=="retrieval":
        # Existing metric counts source text; enforce the additional reviewed version/locator.
        checked=sum(any(str(e["document_id"])==docs[ref["document"]] and
            e.get("version")==ref["version"] and
            ref["locator"] in {src["locator"] for src in e["provenance"]["sources"]} and
            " ".join(ref["contains"].casefold().split()) in " ".join(e["content"].casefold().split())
            for e in r["evidence"]) for ref in c["relevant"])
        result["version_locator_coverage"]=checked/len(c["relevant"])
        if checked!=len(c["relevant"]):
            return dict(result,outcome="fail",failure="missing_versioned_evidence")
    return dict(result,outcome="pass" if result["labeled_evidence_coverage"]==1 else "fail",failure=None if result["labeled_evidence_coverage"]==1 else "missing_evidence")

def run(args,entries):
    from index_smoke import account,ready
    from batch1_finish_smoke import upload
    meta,data=entries[args.dataset]
    if meta["adapter"]=="grounding":raise ValueError("Use grounding_eval.py for grounding rubrics")
    if meta["adapter"]=="legacy_retrieval":
        raise ValueError("Use scripts/evaluate_retrieval.py for legacy corpus; registry preserves its version")
    selected=[c for c in data["cases"] if c["split"]==args.split and (not args.case or c["id"] in args.case) and (not args.category or c.get("category",c.get("kind"))==args.category)]
    if not selected or (args.case and set(args.case)!={c["id"] for c in selected}):
        raise ValueError("Empty or unmatched case selection")
    owner=foreign=member=None
    created=[]
    rid=args.resume or str(uuid4())
    active=False
    try:
        owner,foreign,member=account(),account(),smoke.Client()
        email=f"eval4-{uuid4().hex}@example.com"
        token=owner.request("/organizations/invitations","POST",{"email":email},201)["token"]
        member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
        config=dict(snapshot(member),dataset_sha256=meta["sha256"],split=args.split,cases=[c["id"] for c in selected],mode=args.mode,workflow=args.workflow,timeout=args.timeout,category=args.category,top_k=5,candidate_k=20,rerank_k=16,context_budget=1024)
        if args.resume:
            old=store("read",id=rid)
            if old["dataset_id"]!=meta["id"] or old["config"]!=config: raise ValueError("Resume configuration mismatch")
            previous=latest(old)
            store("resume",id=rid,config=config)
        else:
            previous={}
            store("start",id=rid,dataset=meta["id"],config=config)
        active=True
        started=time.monotonic(); memory_before=memory_snapshot()
        print("RUN_ID",rid,flush=True)
        pending=[c for c in selected if c["id"] not in previous or (args.rerun_failed and previous[c["id"]]["outcome"] in ("fail","error"))]
        docs={}; denied=set()
        if any(c.get("adapter")!="routing" for c in pending):
            for key,value in data["documents"].items():
                if STOP: break
                if isinstance(value,dict):
                    if value["split"]!=args.split: continue
                    content=value["text"]; visibility=value["visibility"]
                else:
                    content=value; visibility="private" if key=="private" else "organization"
                client=foreign if key=="foreign" else owner
                with tempfile.TemporaryDirectory() as tmp:
                    file=Path(tmp)/(key+".txt"); file.write_text(content)
                    did=upload(client,file,visibility=visibility)["id"]
                    created.append((client,did)); docs[key]=did
                    ready(client,did)
                if visibility=="private" or key=="foreign": denied.add(did)
        count=0
        for c in pending:
            if STOP or (args.max_cases is not None and count>=args.max_cases): break
            try:
                result=evaluate(member,c,docs,denied,config)
            except Exception as e:
                result={"outcome":"error","failure":type(e).__name__}
            store("append",id=rid,case=c["id"],result=result)
            print(c["id"],json.dumps(result),flush=True)
            count+=1
        status="cancelled" if STOP else "paused" if count<len(pending) else "completed"
        store("finish",id=rid,status=status,completion={"segment_runtime_seconds":time.monotonic()-started,"memory_before":memory_before,"memory_after":memory_snapshot(),"hosted_tokens":0}); active=False
    finally:
        if active: store("finish",id=rid,status="failed")
        for client,did in reversed(created):
            try: client.request("/documents/"+did,"DELETE")
            except Exception: print("WARNING: synthetic document cleanup failed",did,flush=True)
        for client in (member,foreign,owner):
            if client:
                try: client.request("/auth/logout","POST")
                except Exception: print("WARNING: synthetic session logout failed",flush=True)
    print(json.dumps(report(store("read",id=rid)),indent=2))

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("registry")
    r=sub.add_parser("run")
    r.add_argument("--dataset",default="meridian-enterprise-v1")
    r.add_argument("--split",choices=("development","validation","held_out"),default="development")
    r.add_argument("--case",action="append"); r.add_argument("--category")
    r.add_argument("--mode",choices=("lexical","dense","hybrid","hybrid_rerank"),default="hybrid_rerank")
    r.add_argument("--workflow",choices=("baseline","multi_query","adaptive","corrective"),default="adaptive")
    r.add_argument("--timeout",type=int,choices=range(5,181),metavar="5..180",default=60)
    r.add_argument("--max-cases",type=int); r.add_argument("--resume"); r.add_argument("--rerun-failed",action="store_true")
    s=sub.add_parser("report"); s.add_argument("id")
    c=sub.add_parser("compare"); c.add_argument("baseline"); c.add_argument("candidate"); c.add_argument("--name",default="Paired retrieval comparison"); c.add_argument("--hypothesis",default="Compare paired retrieval configurations"); c.add_argument("--conclusion",default="Not selected; review development or validation evidence")
    args=p.parse_args()
    entries=load_registry()
    if args.command=="registry":
        print(store("register",datasets=[m for m,d in entries.values()])); return
    if args.command=="report":
        print(json.dumps(report(store("read",id=args.id)),indent=2)); return
    if args.command=="compare":
        result=compare(store("read",id=args.baseline),store("read",id=args.candidate))
        result.update(name=args.name,hypothesis=args.hypothesis,conclusion=args.conclusion)
        print(store("compare",id=str(uuid4()),baseline=args.baseline,candidate=args.candidate,comparison=result))
        print(json.dumps(result,indent=2)); return
    if args.max_cases is not None and args.max_cases<0: p.error("max-cases must be nonnegative")
    if args.rerun_failed and not args.resume: p.error("rerun-failed requires resume")
    signal.signal(signal.SIGINT,stop); signal.signal(signal.SIGTERM,stop)
    lock=ROOT/"data/evaluation/operator.lock"; lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        store("register",datasets=[m for m,d in entries.values()])
        run(args,entries)

if __name__=="__main__":
    main()
