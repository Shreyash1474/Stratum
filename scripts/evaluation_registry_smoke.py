"""Live smoke: actual retrieval, ACL, routing, durable pause/resume, paired comparison."""
import subprocess
import sys
from evaluation_run import store,latest,compare
from eval_registry import load_registry

def run(*args):
    cmd=[sys.executable,"scripts/evaluation_run.py",*args]
    p=subprocess.run(cmd,text=True,capture_output=True,timeout=1200)
    print(p.stdout,flush=True)
    if p.returncode:
        print(p.stderr,flush=True)
        raise RuntimeError("Evaluation command failed")
    return next((line.split()[1] for line in p.stdout.splitlines() if line.startswith("RUN_ID ")),None)

def main():
    entries=load_registry()
    assert store("register",datasets=[m for m,d in entries.values()])["registered"]==len(entries)
    assert store("register",datasets=[m for m,d in entries.values()])["registered"]==len(entries)
    cohort=["run","--split","development","--case","E001","--case","E071","--case","E074"]
    baseline=run(*cohort,"--max-cases","1")
    first=store("read",id=baseline)
    assert first["status"]=="paused" and len(first["attempts"])==1
    assert latest(first)["E001"]["outcome"]=="pass",latest(first)
    run(*cohort,"--resume",baseline)
    resumed=store("read",id=baseline)
    assert resumed["status"]=="completed" and len(resumed["attempts"])==3
    assert all(r["outcome"]=="pass" for r in latest(resumed).values()),latest(resumed)
    print("PASS: live source recovery, private scope denial, deterministic routing and exact resume",flush=True)
    candidate=run(*cohort,"--mode","lexical","--workflow","baseline")
    other=store("read",id=candidate)
    assert other["status"]=="completed" and len(other["attempts"])==3
    assert latest(other)["E071"]["outcome"]=="pass"
    assert not any(r["outcome"]=="error" for r in latest(other).values())
    comparison=compare(resumed,other)
    assert comparison["n"]==3
    run("compare",baseline,candidate,"--name","4A operator smoke")
    print("PASS: persistent matched experiment comparison; quality differences remain visible",flush=True)
    print("GROUP 4A REGISTRY AND EXECUTION ACCEPTANCE PASSED",flush=True)

if __name__=="__main__": main()
