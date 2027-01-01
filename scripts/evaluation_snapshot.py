"""Build/check a public synthetic snapshot from committed documentation, never evaluation DB."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/app/ui/evaluation-snapshot.json"

def build():
    report = (ROOT / "docs/evaluation/BATCH2_RESULTS.md").read_text()
    rows = []
    for line in report.splitlines():
        if re.match(r"^\| (lexical|dense|hybrid|hybrid_rerank) \|", line):
            mode, k, *values = [v.strip() for v in line.strip("|").split("|")]
            rows.append(dict(mode=mode,k=int(k),**dict(zip(
                ("precision","recall","hit","mrr","ndcg","p50","p95"),map(float,values),strict=True))))
    assert len(rows)==16 and len({(r["mode"],r["k"]) for r in rows})==16
    assert all(0<=r[k]<=1 for r in rows for k in ("precision","recall","hit","mrr","ndcg"))
    dataset,run=re.search(r"Dataset: (\S+) · run: (\S+)",report).groups()
    registry=json.loads((ROOT/"evaluation/registry.json").read_text())
    datasets=[{k:d[k] for k in ("id","version","count","splits","designation","review_status","adapter","sha256","limitations")} for d in registry["datasets"]]
    assert all(sum(d["splits"].values())==d["count"] for d in datasets)
    ragas=(ROOT/"docs/BATCH4_RAGAS.md").read_text()
    state=(ROOT/"docs/PROJECT_STATE.md").read_text()
    assert "Sixteen of twenty planned metric evaluations" in state and "Four G008 metrics remain pending provider capacity" in state
    names={"faithfulness":"Faithfulness","answer_relevancy":"Answer relevancy",
           "llm_context_precision_with_reference":"Context precision","context_recall":"Context recall",
           "answer_correctness":"Answer correctness"}
    published={}
    for case,metric,score in re.findall(r"^\| (G\d{3}) \| (\w+) \| (\d+\.\d+) \|$",ragas,re.M):
        assert metric in names and names[metric] not in published.setdefault(case,{})
        value=float(score)
        assert 0<=value<=1
        published[case][names[metric]]=value
    assert set(published)=={"G001","G002","G003","G008"}
    assert sum(map(len,published.values()))==16 and len(published["G008"])==1
    assert "custom judge returned correctness 1.0" in ragas and "precise cause is not known" in ragas
    return {"schema":1,"baseline":"36461fa","retrieval":{"dataset":dataset,"run":run,
        "source":"docs/evaluation/BATCH2_RESULTS.md","rows":rows},
        "datasets":datasets,"ragas":{"source":"docs/BATCH4_RAGAS.md; docs/PROJECT_STATE.md",
        "completed":16,"planned":20,"pending":"Four G008 metrics pending provider capacity",
        "published":[{"case":case,"values":values} for case,values in sorted(published.items())],
        "metrics":list(names.values()),"reservations":int(re.search(r"Total hosted request reservations: (\d+)",ragas).group(1)),
        "disagreement":{"case":"G003","custom_correctness":1.0,"ragas_correctness":published["G003"]["Answer correctness"]}}}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");args=p.parse_args()
    value=json.dumps(build(),indent=2,ensure_ascii=False)+"\n"
    if args.check:
        assert OUTPUT.read_text()==value,"Snapshot differs from documented evidence"
        print("PASS: published retrieval, dataset registry and partial RAGAS snapshot matches sources")
    else:OUTPUT.write_text(value)
