"""Bounded actual-response semantic judge experiment using existing durable store."""
import argparse
import fcntl
import hashlib
import json
import math
import signal
import subprocess
from uuid import uuid4

import evaluation_run as runner
from eval_registry import ROOT,load_registry
from judge_metrics import summary,compare

CASES=["G001","G002","G003","G004","G008"]
PROFILES={
    "baseline":("judge-v1",CASES,None,False),
    "candidate":("judge-v2",CASES,None,False),
    "repeat":("judge-v1",["G001"],None,False),
    "reversed_context":("judge-v1",["G008"],None,True),
    "contradiction_control":("judge-v1",["G001"],"wrong_value",False),
    "unsupported_control":("judge-v1",["G001"],"unsupported",False),
}

def operator(msg):
    p=subprocess.run(["docker","compose","exec","-T","backend","python","-m","app.semantic_judge"],
                     input=json.dumps(msg),text=True,capture_output=True,timeout=220,cwd=ROOT)
    if p.returncode:raise RuntimeError("Semantic judge operator failed; inspect backend logs")
    return json.loads(p.stdout)

def sources(args,meta):
    original=runner.store("read",id=args.original)
    retry=runner.store("read",id=args.retry)
    for r in (original,retry):
        if r["dataset_id"]!=meta["id"] or r["status"]!="completed" or r["config"]["dataset_sha256"]!=meta["sha256"] or r["config"]["split"]!="development":
            raise ValueError("Archived benchmark incompatible")
    if retry["config"].get("retry_of")!=args.original:raise ValueError("Retry provenance mismatch")
    a,b=runner.latest(original),runner.latest(retry)
    if set(b)!={k for k,v in a.items() if v["outcome"]=="error"} or set(b)!={"G001","G008"}:
        raise ValueError("Retry coverage mismatch")
    merged={**a,**b}
    if any(r["outcome"]!="pass" or r.get("acl") is not True or r.get("issues") for r in merged.values()):
        raise ValueError("Archived results not verified")
    return {k:args.retry if k in b else args.original for k in CASES}

def run(args):
    meta,data=load_registry()["meridian-grounding-v1"]
    source_ids=sources(args,meta)
    raw=(ROOT/"evaluation"/meta["path"]).read_text()
    status=operator({"op":"status"})
    total=sum(len(p[1]) for p in PROFILES.values())
    required=total*(2 if status["provider"]=="gemini" else 1)
    if not status["configured"] or not status["external"] or status["remaining"]<required:
        raise RuntimeError(f"Configured hosted judge and {required} remaining requests required")
    mid=str(uuid4());out=ROOT/"data/evaluation"/("semantic-matrix-"+mid+".json")
    report={"matrix_id":mid,"dataset":meta["id"],"dataset_sha256":meta["sha256"],"source_runs":source_ids,
            "judge_status":status,"complete":False,"profiles":{},"actual_response_cases":CASES,"controls_are_not_actual_responses":True,
            "cost_rates_usd_per_million":{"input":args.input_rate,"output":args.output_rate}}
    report["backend_image"]=subprocess.check_output(["docker","compose","images","-q","backend"],text=True,cwd=ROOT).strip()
    report["git"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip()
    report["prompt_catalog_sha256"]=hashlib.sha256((ROOT/"evaluation/prompt_catalog_v2.json").read_bytes()).hexdigest()
    report["runtime"]=runner.store("runtime")
    allrows={}
    def save():
        tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n");tmp.replace(out)
    for profile,(variant,cases,control,reverse) in PROFILES.items():
        if runner.STOP:break
        rid=str(uuid4());rows={};allrows[profile]=rows
        cfg={"split":"development","dataset_sha256":meta["sha256"],"cases":cases,"source_runs":{k:source_ids[k] for k in cases},
             "profile":profile,"variant":variant,"case_variants":{k:(variant+"-abstention-v1" if k=="G004" else variant) for k in cases},"control":control,"reverse":reverse,"judge":status,
             "backend_image":report["backend_image"],"git":report["git"],"catalog_sha256":report["prompt_catalog_sha256"],
             "runner_sha256":hashlib.sha256(open(__file__,"rb").read()).hexdigest()}
        info=report["profiles"][profile]={"run_id":rid,"config":cfg,"rows":rows}
        runner.store("start",id=rid,dataset=meta["id"],config=cfg)
        try:
            for k in cases:
                if runner.STOP:break
                try:
                    row=operator({"op":"judge","allow_external":True,"dataset_json":raw,"run_id":source_ids[k],"case_id":k,
                                  "variant":cfg["case_variants"][k],"control":control,"reverse":reverse})
                except Exception as exc:row={"outcome":"error","error_type":type(exc).__name__}
                rows[k]=row;runner.store("append",id=rid,case=k,result=row)
                info["summary"]=summary(rows,args.input_rate,args.output_rate);save()
                print(profile,k,row["outcome"],row.get("error"),flush=True)
            runner.store("finish",id=rid,status="completed" if len(rows)==len(cases) else "paused",completion=info.get("summary",{}))
        except BaseException:
            runner.store("finish",id=rid,status="failed");raise
        record=runner.store("read",id=rid)
        assert runner.latest(record)==rows,"Persistent rows differ"
    report["complete"]=all(len(allrows.get(p,{}))==len(v[1]) for p,v in PROFILES.items())
    if report["complete"]:
        report["paired_prompt_comparison"]=compare(allrows["baseline"],allrows["candidate"])
        report["repeat_agreement"]=compare(allrows["baseline"],allrows["repeat"])
        report["context_order_sensitivity"]=compare(allrows["baseline"],allrows["reversed_context"])
        report["control_labels"]={p:[c["status"] for c in allrows[p]["G001"].get("judgment",{}).get("claims",[])] for p in ("contradiction_control","unsupported_control")}
        report["same_model_judging"]=any(r.get("same_exact_model") for p in allrows.values() for r in p.values())
        report["request_total"]=sum(r.get("requests",0) for p in allrows.values() for r in p.values())
        # Durable comparison record; profile configs preserve original model and prompt versions.
        runner.store("compare",id=str(uuid4()),baseline=report["profiles"]["baseline"]["run_id"],candidate=report["profiles"]["candidate"]["run_id"],comparison=report["paired_prompt_comparison"])
    save()
    print("SEMANTIC_REPORT",out,flush=True)
    for p,info in report["profiles"].items():print(p,json.dumps(info.get("summary",{}),allow_nan=False),flush=True)
    for k in ("repeat_agreement","context_order_sensitivity","control_labels","same_model_judging","request_total"):
        print(k,json.dumps(report.get(k)),flush=True)
    assert report["complete"],"Incomplete matrix"
    assert all(r["outcome"]=="pass" for rows in allrows.values() for r in rows.values()),"Judge provider/schema errors retained"
    print("GROUP 4B4A SEMANTIC JUDGE EXECUTION COMPLETED; QUALITY AND BIAS REPORTED SEPARATELY")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--hosted",action="store_true")
    p.add_argument("--original",required=True);p.add_argument("--retry",required=True)
    p.add_argument("--input-rate",type=float);p.add_argument("--output-rate",type=float)
    args=p.parse_args()
    if not args.hosted:p.error("Explicit hosted consent required")
    if any(v is not None and (not math.isfinite(v) or v<0) for v in (args.input_rate,args.output_rate)):p.error("Invalid USD per million token rate")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);run(args)

if __name__=="__main__":main()
