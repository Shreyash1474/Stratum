"""Reproducible grouped synthetic benchmark and trusted artifact builder."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report
from app.classifier_data import dataset, assert_split_integrity, VERSION
from app.classifier import normalize, LABELS

def metrics(y, p):
    precision, recall, f1, _ = precision_recall_fscore_support(y,p,average="macro",zero_division=0)
    return dict(accuracy=accuracy_score(y,p),macro_precision=precision,macro_recall=recall,macro_f1=f1,
                weighted_f1=precision_recall_fscore_support(y,p,average="weighted",zero_division=0)[2],
                per_class=classification_report(y,p,labels=list(LABELS),output_dict=True,zero_division=0),
                confusion_matrix=confusion_matrix(y,p,labels=list(LABELS)).tolist())

def train(output):
    output.mkdir(parents=True,exist_ok=True)
    rows=dataset(); assert_split_integrity(rows)
    frame=pd.DataFrame(rows)
    split={s:(frame.loc[frame.split==s,"text"].map(normalize).tolist(),frame.loc[frame.split==s,"label"].tolist()) for s in ("train","validation","test")}
    models={}
    fitted={}
    for name, estimator in (
        ("tfidf_logistic",LogisticRegression(max_iter=1000,class_weight="balanced",random_state=42)),
        ("tfidf_linear_svm",LinearSVC(class_weight="balanced",random_state=42)),
    ):
        pipeline=Pipeline([("tfidf",TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,stop_words="english")),("model",estimator)])
        t=perf_counter();pipeline.fit(*split["train"]);elapsed=perf_counter()-t
        vx,vy=split["validation"]
        path=output/(name+".joblib");joblib.dump(pipeline,path,compress=3)
        models[name]=dict(validation=metrics(vy,pipeline.predict(vx)),training_seconds=elapsed,
                          artifact_bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        fitted[name]=pipeline
    selected=max(models,key=lambda n:(models[n]["validation"]["macro_f1"],models[n]["validation"]["accuracy"],n))
    vx,vy=split["validation"]; p=fitted[selected]
    scores=np.sort(p.decision_function(vx),axis=1); gaps=scores[:,-1]-scores[:,-2]
    good=p.predict(vx)==np.array(vy)
    # Select the broadest validation coverage with >=85% accepted accuracy; abstain all if none qualifies.
    threshold=float(np.nextafter(gaps.max(),np.inf))
    for candidate in sorted(set([0.0,*gaps.tolist()])):
        mask=gaps>=candidate
        if mask.any() and good[mask].mean()>=.85:
            threshold=float(candidate);break
    x,y=split["test"]
    for name,pipeline in fitted.items():
        durations=[];pred=[]
        for sample in x:
            t=perf_counter();pred.append(str(pipeline.predict([sample])[0]));durations.append((perf_counter()-t)*1000)
        models[name]["test"]=metrics(y,pred)
        models[name]["inference_ms_p50"]=float(np.percentile(durations,50))
        models[name]["inference_ms_p95"]=float(np.percentile(durations,95))
    p=fitted[selected]; scores=np.sort(p.decision_function(x),axis=1); mask=scores[:,-1]-scores[:,-2]>=threshold
    meta=dict(dataset_version=VERSION,synthetic=True,labels=LABELS,split_counts={s:len(v[0]) for s,v in split.items()},
              source_families=frame.source_family.nunique(),selected=selected,threshold=threshold,
              selection="validation macro F1 then accuracy; test never used for model selection",
              model_version=f"{VERSION}:{selected}:{models[selected]['sha256'][:16]}",sklearn_version=sklearn.__version__,
              models=models,selective_test_coverage=float(mask.mean()),
              selective_test_accuracy=float((p.predict(x)[mask]==np.array(y)[mask]).mean()) if mask.any() else None)
    (output/"metrics.json").write_text(json.dumps(meta,indent=2,allow_nan=False))
    (output/"dataset.jsonl").write_text("\n".join(json.dumps(row) for row in rows)+"\n")
    return meta

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(); result=train(args.output)
    print(json.dumps({k:result[k] for k in ("selected","split_counts","model_version","threshold","selective_test_coverage","selective_test_accuracy")}))
    for n,m in result["models"].items():
        print(n,"validation macro F1",m["validation"]["macro_f1"],"held-out macro F1",m["test"]["macro_f1"],"accuracy",m["test"]["accuracy"])
