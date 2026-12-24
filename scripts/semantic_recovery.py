"""Retry only the two archived abstention errors, preserving original evidence."""
import argparse
import fcntl
import hashlib
import json
import signal
import subprocess
from pathlib import Path
from uuid import uuid4

from semantic_matrix import ROOT, PROFILES, CASES, operator, sources, runner, load_registry, summary, compare

EXPECTED={("baseline","G004"),("candidate","G004")}

def verify_rows(profiles):
    if set(profiles)!=set(PROFILES):
        raise ValueError("Unexpected profile set")
    errors=set()
    for profile,(_,cases,_,_) in PROFILES.items():
        rows=profiles[profile]["rows"]
        if set(rows)!=set(cases):raise ValueError("Incomplete original profile")
        for case,row in rows.items():
            if row["outcome"]=="error" and row.get("error")=="judge_schema_validation":
                errors.add((profile,case))
            elif row["outcome"]!="pass":
                raise ValueError("Unexpected original error")
    if errors!=EXPECTED:raise ValueError("Recovery targets differ")

def run(args):
    meta,_=load_registry()["meridian-grounding-v1"]
    original=json.loads(Path(args.matrix_report).read_text())
    source_ids=sources(args,meta)
    if not original["complete"] or original["dataset"]!=meta["id"] or original["dataset_sha256"]!=meta["sha256"] or original["source_runs"]!=source_ids:
        raise ValueError("Original report provenance mismatch")
    profiles=original["profiles"]
    verify_rows(profiles)
    for profile,(variant,cases,control,reverse) in PROFILES.items():
        info=profiles[profile]; cfg=info["config"]
        record=runner.store("read",id=info["run_id"])
        if (record["status"]!="completed" or record["dataset_id"]!=meta["id"] or record["config"]!=cfg or runner.latest(record)!=info["rows"]
            or cfg["cases"]!=cases or cfg["profile"]!=profile or cfg["variant"]!=variant or cfg["control"]!=control or cfg["reverse"]!=reverse
            or cfg["dataset_sha256"]!=meta["sha256"] or cfg["source_runs"]!={k:source_ids[k] for k in cases}):
            raise ValueError("Original persistent profile mismatch")
    status=operator({"op":"status"})
    old=original["judge_status"]
    if (not status["configured"] or not status["external"] or status["remaining"]<2*(2 if status["provider"]=="gemini" else 1)
        or any(status[k]!=old[k] for k in ("provider","model"))
        or any(status["prompt_versions"][k]!=old["prompt_versions"][k] for k in ("judge-v1","judge-v2"))):
        raise ValueError("Judge model, budget or original prompt changed")
    raw=(ROOT/"evaluation"/meta["path"]).read_text()
    rid=str(uuid4())
    out=ROOT/"data/evaluation"/("semantic-recovery-"+rid+".json")
    report={"recovery_id":rid,"original_matrix":original["matrix_id"],"dataset":meta["id"],"dataset_sha256":meta["sha256"],
            "source_runs":source_ids,"judge_status":status,"profiles":{},"complete":False,
            "backend_image":subprocess.check_output(["docker","compose","images","-q","backend"],text=True,cwd=ROOT).strip(),
            "git":subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip(),
            "catalog_sha256":hashlib.sha256((ROOT/"evaluation/prompt_catalog_v2.json").read_bytes()).hexdigest()}
    def save():
        tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n");tmp.replace(out)
    merged={p:dict(i["rows"]) for p,i in profiles.items()}
    for profile in ("baseline","candidate"):
        if runner.STOP:break
        variant=PROFILES[profile][0]+"-abstention-v1"
        run_id=str(uuid4())
        cfg={"split":"development","dataset_sha256":meta["sha256"],"cases":["G004"],"profile":profile,"variant":variant,
             "source_runs":{"G004":source_ids["G004"]},"retry_of":profiles[profile]["run_id"],"judge":status,
             "backend_image":report["backend_image"],"git":report["git"],"catalog_sha256":report["catalog_sha256"],
             "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        info=report["profiles"][profile]={"run_id":run_id,"config":cfg,"rows":{}}
        runner.store("start",id=run_id,dataset=meta["id"],config=cfg)
        try:
            try:
                row=operator({"op":"judge","allow_external":True,"dataset_json":raw,"run_id":source_ids["G004"],"case_id":"G004","variant":variant})
            except Exception as exc:
                row={"outcome":"error","error_type":type(exc).__name__}
            info["rows"]["G004"]=row
            runner.store("append",id=run_id,case="G004",result=row)
            info["summary"]=summary(info["rows"])
            runner.store("finish",id=run_id,status="completed",completion=info["summary"])
        except BaseException:
            runner.store("finish",id=run_id,status="failed");raise
        assert runner.latest(runner.store("read",id=run_id))==info["rows"]
        merged[profile]["G004"]=row
        save()
        print(profile,"G004",row["outcome"],row.get("error"),row.get("validation_code"),json.dumps(row.get("judgment")),flush=True)
    report["complete"]=len(report["profiles"])==2
    report["original_outcomes"]={"pass":12,"error":2}
    report["retry_passes"]=sum(i["rows"]["G004"]["outcome"]=="pass" for i in report["profiles"].values())
    report["retry_requests"]=sum(i["rows"]["G004"].get("requests",0) for i in report["profiles"].values())
    report["total_requests_including_original"]=original["request_total"]+report["retry_requests"]
    report["combined_profile_summaries"]={p:summary(rows) for p,rows in merged.items()}
    report["combined_prompt_comparison"]=compare(merged["baseline"],merged["candidate"])
    report["interpretation"]="Original 12 successful rows plus two separately versioned abstention retries; not a fresh paired full rerun. Inapplicable categories excluded."
    save()
    print("SEMANTIC_RECOVERY_REPORT",out,flush=True)
    print(json.dumps({k:report[k] for k in ("original_outcomes","retry_passes","retry_requests","total_requests_including_original")}),flush=True)
    assert report["complete"] and report["retry_passes"]==2,"Recovery incomplete; errors retained"
    print("GROUP 4B4A TARGETED SEMANTIC RECOVERY COMPLETED; QUALITY REPORTED SEPARATELY")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--hosted",action="store_true")
    p.add_argument("--original",required=True);p.add_argument("--retry",required=True);p.add_argument("--matrix-report",required=True)
    args=p.parse_args()
    if not args.hosted:p.error("Explicit hosted consent required")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);run(args)

if __name__=="__main__":main()
