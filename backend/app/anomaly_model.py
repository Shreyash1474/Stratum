"""Read-only image-built model registry. No user-supplied serialized artifacts."""
import hashlib,json,os
from pathlib import Path
from functools import lru_cache
from app.anomaly_features import FEATURES,FEATURE_VERSION,features

MODELS=("robust_statistics","isolation_forest")
ARTIFACTS=Path("/app/ml_artifacts/anomaly")
LIMITATIONS=["Synthetic training and evaluation; scores are not fraud probabilities.",
 "Only INR, positive transaction amounts and explicit per-transaction budgets; no exchange rate conversion.",
 "First 30 rows are history only. CSV order is the ledger sequence for transactions on the same date.",
 "Prior rows may include anomalous transactions; new suppliers use department or global history.",
 "Rules and comparisons are descriptive, not causal explanations of Isolation Forest."]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def score(name,model,x):
    import numpy as np
    x=np.asarray(x,dtype=float)
    if name=="isolation_forest":return -model.score_samples(x)
    # Positive-side robust deviations of meaningful high-spend/frequency features.
    idx=model["indices"];delta=(x[:,idx]-np.array(model["median"]))/np.array(model["scale"])
    return np.maximum(0,delta).max(axis=1)+2*x[:,7]+1.5*x[:,8]

def active(meta):
    name=os.getenv("ANOMALY_MODEL","auto")
    if name=="auto":name=meta["selected"]
    if name not in MODELS:raise RuntimeError("Invalid anomaly model selection")
    return name

@lru_cache(maxsize=1)
def metadata():
    meta=json.loads((ARTIFACTS/"registry.json").read_text())
    if meta["feature_version"]!=FEATURE_VERSION or tuple(meta["features"])!=FEATURES or set(meta["models"])!=set(MODELS):
        raise RuntimeError("Anomaly registry incompatible")
    return meta

def verified_path(root,meta,name):
    import sklearn,numpy,joblib
    if name not in MODELS or meta["dependencies"]!={"sklearn":sklearn.__version__,"numpy":numpy.__version__,"joblib":joblib.__version__}:
        raise RuntimeError("Anomaly artifact dependency mismatch")
    path=root/(name+(".joblib" if name=="isolation_forest" else ".json"))
    if sha(path)!=meta["models"][name]["sha256"]:raise RuntimeError("Anomaly artifact checksum mismatch")
    return path

@lru_cache(maxsize=2)
def load(name):
    path=verified_path(ARTIFACTS,metadata(),name)
    if name=="robust_statistics":return json.loads(path.read_text())
    import joblib
    from sklearn.ensemble import IsolationForest
    model=joblib.load(path)
    if not isinstance(model,IsolationForest) or model.n_features_in_!=len(FEATURES):raise RuntimeError("Anomaly artifact incompatible")
    return model

def evaluate_rows(rows,name=None,level="default"):
    meta=metadata();name=name or active(meta);entry=meta["models"][name]
    threshold=entry["thresholds"][level]
    prepared=features(rows)
    scores=score(name,load(name),[r["vector"] for r in prepared])
    results=[]
    for r,s in zip(prepared,scores):
        results.append({"row":r["row"],"transaction":r["transaction"],"score":float(s),"flagged":bool(s>=threshold),
                        "features":dict(zip(FEATURES,r["vector"])),"baseline":r["baseline"],"rules":r["rules"]})
    return {"model_id":name,"model_version":entry["version"],"threshold":threshold,"review_level":level,
            "total":len(rows),"warmup":len(rows)-len(results),"scored":len(results),"flagged":sum(r["flagged"] for r in results),
            "results":results,"limitations":LIMITATIONS}

if __name__=="__main__":
    import argparse
    from app.anomaly_features import parse
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--model",choices=MODELS);p.add_argument("--level",choices=["more","default","fewer"],default="default")
    a=p.parse_args()
    print(json.dumps(evaluate_rows(parse(a.input.read_bytes()),a.model,a.level),allow_nan=False))
