"""Run existing reviewed real integration rubrics once; save timings and failures."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from evaluate_retrieval import memory_snapshot

ROOT=Path(__file__).resolve().parents[1]
SUITES=[
    ("agent_tools_mcp","agent_smoke.py"),
    ("durable_approval_recovery_cancellation","agent_durable_smoke.py"),
    ("financial_numerical_source_cells","business_analytics_smoke.py"),
    ("financial_individual_rubrics","financial_eval.py"),
    ("contract_policy_comparison","contract_smoke.py"),
    ("report_acl_revocation","report_smoke.py"),
]
def main():
    out=ROOT/"data/evaluation"/("batch3-integration-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:6])
    out.mkdir(parents=True)
    report={"memory_before":memory_snapshot(),"suites":[]}
    for name,script in SUITES:
        start=time.monotonic()
        log=out/(name+".log")
        print("Integration:",name,flush=True)
        with log.open("w") as f:
            # Preserve fixture-only evidence in ignored local files.
            try:
                proc=subprocess.run([sys.executable,str(ROOT/"scripts"/script)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=1200)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=124
        lines=log.read_text(errors="replace").splitlines()
        checks=[s for s in lines if s.startswith("PASS:")]
        for s in checks:print(s,flush=True)
        report["suites"].append({"suite":name,"exit_code":code,"passed":code==0,
                                 "duration_ms":(time.monotonic()-start)*1000,
                                 "checks":checks,"log":log.name,
                                 "failure_category":None if code==0 else ("timeout" if code==124 else "integration_failure_review_log")})
        (out/"integration.json").write_text(json.dumps(report,indent=2)+"\n")
        if code:print(f"FAILED {name}: see {log}",flush=True)
    report["memory_after"]=memory_snapshot()
    (out/"integration.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Integration results:",out,flush=True)
    if not all(s["passed"] for s in report["suites"]):
        raise SystemExit(1)
    print("PASS: all six integration suites",flush=True)
if __name__=="__main__":main()
