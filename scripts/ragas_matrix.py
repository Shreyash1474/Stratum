"""Durable RAGAS 0.2.15 experiment using already executed synthetic answers."""
import argparse
import asyncio
import fcntl
import hashlib
import json
import math
import signal
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from semantic_matrix import ROOT, sources, runner, load_registry, operator
from rag_metrics import distribution
from ragas_adapter import Budget, JudgeLLM, LocalEmbeddings, metrics_for, inventory, checksum, BridgeError, NAMES, PIN
from ragas.dataset_schema import SingleTurnSample

CASES=("G001","G002","G003","G008")

def bridge(msg):
    proc=subprocess.run(["docker","compose","exec","-T","backend","python","-m","app.ragas_bridge"],
        input=json.dumps(msg),text=True,capture_output=True,timeout=240,cwd=ROOT)
    if proc.returncode:raise BridgeError("operator_process")
    return json.loads(proc.stdout)

def save_json(path,value):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n");tmp.replace(path)

def read_comparison(path,meta,source_ids):
    report=json.loads(Path(path).read_text())
    if not report["complete"] or report["dataset"]!=meta["id"] or report["dataset_sha256"]!=meta["sha256"] or report["source_runs"]!=source_ids:
        raise ValueError("Semantic comparison provenance mismatch")
    baseline=report["profiles"]["baseline"]
    record=runner.store("read",id=baseline["run_id"])
    if record["status"]!="completed" or record["dataset_id"]!=meta["id"] or record["config"]!=baseline["config"] or runner.latest(record)!=baseline["rows"]:
        raise ValueError("Semantic comparison not durable")
    return baseline["run_id"],baseline["rows"]

RETRYABLE={"privacy_sensitive_data_detected","rate_limited","daily_limit","experiment_budget"}
STOP_REASONS={"rate_limited","daily_limit","experiment_budget","interrupted"}

def recovery_selection(path,meta,args,source_ids,baseline_id,judge,embedding,inv):
    old=json.loads(Path(path).read_text())
    cfg=old["config"]
    record=runner.store("read",id=old["id"])
    if (old.get("accounting_uncertain") or cfg["dataset_sha256"]!=meta["sha256"]
            or not set(args.cases)<=set(cfg["cases"]) or cfg["source_runs"]!={k:source_ids[k] for k in cfg["cases"]}
            or cfg["semantic_baseline_run"]!=baseline_id or cfg["ragas"]!=PIN
            or cfg["prompt_variant"] not in {"upstream-instructions-no-examples-v1","upstream-instructions-no-examples-v2-structured"}
            or cfg["prompt_inventory"]!=inv or cfg["embedding"]!=embedding
            or any(cfg["judge"][k]!=judge[k] for k in ("provider","model"))
            or record["status"]!=("completed" if old["complete"] else "paused") or record["dataset_id"]!=meta["id"]
            or record["config"]!=cfg or runner.latest(record)!=old["rows"]):
        raise ValueError("Recovery provenance mismatch")
    planned=cfg.get("selected_metrics",{k:list(NAMES) for k in cfg["cases"]})
    if set(planned)!=set(cfg["cases"]):raise ValueError("Invalid archived metric plan")
    targets={}
    for case in args.cases:
        rows=old["rows"].get(case,{}).get("metrics",{})
        if not set(rows)<=set(planned[case]) or not set(planned[case])<=set(NAMES):
            raise ValueError("Invalid archived metric inventory")
        failures=[]
        for name in planned[case]:
            if name not in rows:
                if old.get("stop_reason") not in STOP_REASONS:raise ValueError("Unexplained missing metric")
                failures.append(name)
            elif rows[name]["outcome"]!="pass":
                if rows[name].get("error") not in RETRYABLE:raise ValueError("Recovery requires an explicitly retryable error")
                failures.append(name)
        if failures:targets[case]=failures
    if not targets:raise ValueError("No outstanding metrics selected")
    return old,targets

def run(args):
    meta,_=load_registry()["meridian-grounding-v1"]
    source_ids=sources(args,meta)
    raw=(ROOT/"evaluation"/meta["path"]).read_text()
    status=bridge({"op":"status"})
    judge=status["judge"];embedding=status["embedding"]
    if not judge["external"] or not judge["configured"]:raise ValueError("Hosted judge unavailable")
    if not args.preflight and judge["remaining"]<args.max_requests:raise ValueError("Insufficient daily budget for requested cap")
    if embedding["model"]!="BAAI/bge-small-en-v1.5" or embedding["dimension"]!=384:raise ValueError("Unexpected BGE model")
    baseline_id,baseline=read_comparison(args.semantic_report,meta,source_ids)
    budget=Budget(args.max_requests,judge["provider"])
    def prepare(case):
        fixed={"dataset_json":raw,"run_id":source_ids[case],"case_id":case}
        prep=bridge({**fixed,"op":"prepare"})
        assert prep["sha256"]==checksum(prep["sample"])
        def call(msg):
            return bridge({**msg,**fixed,"sample_sha256":prep["sha256"],"allow_external":args.hosted,
                "judge_provider":judge["provider"],"judge_model":judge["model"]})
        llm=JudgeLLM(call,budget);emb=LocalEmbeddings(call,budget,embedding["dimension"])
        return prep,llm,emb,metrics_for(llm,emb)
    prep,llm,emb,metrics=prepare(args.cases[0])
    inv=inventory(metrics)
    print("RAGAS",PIN,"metric inventory",json.dumps(inv),flush=True)
    if args.preflight:
        assert len(emb.embed_query(prep["sample"]["user_input"]))==384
        assert len(emb.embed_documents(prep["sample"]["retrieved_contexts"]))==len(prep["sample"]["retrieved_contexts"])
        assert budget.reserved==0 and not budget.calls
        print("PASS: real RAGAS metric constructors, prompt schemas, archived fixture and live BGE adapter; zero hosted calls")
        return
    old=None
    targets={k:list(NAMES) for k in args.cases}
    if args.retry_report:
        old,targets=recovery_selection(args.retry_report,meta,args,source_ids,baseline_id,judge,embedding,inv)
        print("RECOVERY_TARGETS",json.dumps(targets),flush=True)
        args.cases=list(targets)
    run_id=str(uuid4())
    path=ROOT/"data/evaluation"/("ragas-"+run_id+".json")
    lock=subprocess.check_output([__import__("sys").executable,"-m","pip","freeze"],text=True,cwd=ROOT).splitlines()
    cfg={"split":"development","dataset_sha256":meta["sha256"],"cases":args.cases,
         "ragas":PIN,"prompt_variant":"upstream-instructions-no-examples-v2-structured","prompt_inventory":inv,
         "selected_metrics":targets,"retry_of":old["id"] if old else None,
         "judge":judge,"embedding":embedding,"source_runs":{k:source_ids[k] for k in args.cases},
         "semantic_baseline_run":baseline_id,"request_cap":args.max_requests,
         "dependency_lock":lock,
         "backend_image":subprocess.check_output(["docker","compose","images","-q","backend"],text=True,cwd=ROOT).strip(),
         "git":subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip(),
         "code_sha256":{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ("scripts/ragas_adapter.py","scripts/ragas_matrix.py","backend/app/ragas_bridge.py")}}
    report={"id":run_id,"config":cfg,"rows":{},"complete":False,"excluded_abstention":"G004 (no reference answer or substantive claims)"}
    runner.store("start",id=run_id,dataset=meta["id"],config=cfg)
    save_json(path,report)
    try:
        for case in args.cases:
            if runner.STOP or budget.uncertain or budget.halt_reason:break
            prep,llm,emb,metrics=prepare(case)
            assert inventory(metrics)==inv
            sample=SingleTurnSample(**prep["sample"])
            row={"outcome":"pass","metrics":{},"source_run":source_ids[case],"sample_sha256":prep["sha256"],
                 "same_model_judging":prep["generation_model"]==judge["model"]}
            for m in metrics:
                if m.name not in targets[case]:continue
                t=time.monotonic();c=len(budget.calls);e=len(budget.embeddings)
                llm.bind_prompts(m)
                result={"score":None,"outcome":"error"}
                try:
                    score=float(asyncio.run(m.single_turn_ascore(sample)))
                    if not math.isfinite(score):raise BridgeError("non_finite_score")
                    # Answer relevancy is cosine-based; retain negative values.
                    if not (-1 if m.name=="answer_relevancy" else 0)<=score<=1+1e-9:raise BridgeError("score_range")
                    result.update(score=score,outcome="pass")
                except Exception as exc:
                    result["error_type"]=type(exc).__name__
                    if isinstance(exc,BridgeError):result["error"]=str(exc)
                    if budget.halt_reason:result["error"]=budget.halt_reason
                    row["outcome"]="error"
                result.update(wall_ms=(time.monotonic()-t)*1000,calls=budget.calls[c:],embeddings=budget.embeddings[e:])
                row["metrics"][m.name]=result
                print(case,m.name,result["outcome"],result["score"],result.get("error"),flush=True)
                if budget.reserved>=budget.limit and not budget.halt_reason:budget.halt_reason="experiment_budget"
                if budget.uncertain or budget.halt_reason or runner.STOP:break
            if set(row["metrics"])!=set(targets[case]):row["outcome"]="error"
            # Comparison is descriptive, not interchangeable metric definitions.
            judge_scores=baseline[case].get("judgment",{}).get("scores",{})
            row["custom_comparison"]={ragas:{"ragas":row["metrics"].get(ragas,{}).get("score"),"custom_judge":judge_scores.get(custom,0)/2 if judge_scores.get(custom,-1)>=0 else None}
                for ragas,custom in (("faithfulness","faithfulness"),("answer_relevancy","relevance"),("answer_correctness","correctness"))}
            runner.store("append",id=run_id,case=case,result=row)
            report["rows"][case]=row;report["requests_reserved"]=budget.reserved;report["accounting_uncertain"]=budget.uncertain
            save_json(path,report)
        report["complete"]=set(report["rows"])==set(args.cases) and all(set(report["rows"][k]["metrics"])==set(targets[k]) for k in args.cases)
        report["stop_reason"]=budget.halt_reason or ("interrupted" if runner.STOP else None)
        report["metrics"]={name:distribution([row["metrics"][name]["score"] for row in report["rows"].values() if row["metrics"].get(name,{}).get("outcome")=="pass"]) for name in NAMES}
        if old:
            report["combined_scores"]={}
            for case in args.cases:
                combined=report["combined_scores"][case]={}
                for name in NAMES:
                    retry=name in targets[case]
                    source=report["rows"] if retry else old["rows"]
                    metric=source.get(case,{}).get("metrics",{}).get(name,{})
                    combined[name]={"score":metric.get("score"),"outcome":metric.get("outcome","not_executed"),
                                    "run_id":run_id if retry else old["id"]}
                    # A chained recovery may have successful ancestor metrics
                    # outside the immediate parent's selected metric plan.
                    if not retry and not metric:
                        combined[name]={"score":None,"outcome":"outside_parent_selection","run_id":None}
            report["combined_interpretation"]="Immediate parent successful values plus targeted recovery; ancestor selections outside the immediate parent remain in historical reports."
        report["requests_reserved"]=budget.reserved
        report["accounting_uncertain"]=budget.uncertain
        report["usage"]={k:{"known_sum":sum(c.get("usage",{}).get(k,0) for c in budget.calls if isinstance(c.get("usage",{}).get(k),int)),
                            "reported_calls":sum(isinstance(c.get("usage",{}).get(k),int) for c in budget.calls)} for k in ("input_tokens","output_tokens","total_tokens")}
        runner.store("finish",id=run_id,status="completed" if report["complete"] else "paused",completion={"metrics":report["metrics"],"requests_reserved":budget.reserved})
        assert runner.latest(runner.store("read",id=run_id))==report["rows"]
        save_json(path,report)
    except BaseException:
        runner.store("finish",id=run_id,status="failed")
        raise
    print("RAGAS_REPORT",path,flush=True)
    print(json.dumps({"metrics":report["metrics"],"requests_reserved":budget.reserved,"usage":report["usage"],"combined_scores":report.get("combined_scores")}),flush=True)
    if budget.halt_reason in STOP_REASONS or runner.STOP:
        if not report["complete"] or any(r["outcome"]!="pass" for r in report["rows"].values()):
            print("RAGAS_PAUSED",report["stop_reason"],"Resume using this report after quota is available.",flush=True)
            raise SystemExit(75)
    assert report["complete"] and not budget.uncertain and all(r["outcome"]=="pass" for r in report["rows"].values()),"Partial or failed RAGAS execution; report retained"
    print("GROUP 4B4B RAGAS EXECUTION COMPLETED FOR SELECTED CASES; QUALITY REPORTED SEPARATELY")

def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--hosted",action="store_true");g.add_argument("--preflight",action="store_true")
    p.add_argument("--original",required=True);p.add_argument("--retry",required=True);p.add_argument("--semantic-report",required=True)
    p.add_argument("--cases",nargs="+",choices=CASES,default=list(CASES))
    p.add_argument("--max-requests",type=int,default=20)
    p.add_argument("--retry-report")
    args=p.parse_args()
    if args.preflight and args.retry_report:p.error("Recovery requires hosted execution")
    if not 1<=args.max_requests<=60 or len(set(args.cases))!=len(args.cases):p.error("Invalid case list or budget")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);run(args)

if __name__=="__main__":main()
