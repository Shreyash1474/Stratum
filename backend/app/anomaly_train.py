"""Temporal training, dev threshold selection, held-out test reporting and registration."""
import argparse,csv,hashlib,json
from datetime import datetime,timezone,date
from pathlib import Path
from time import perf_counter
import joblib,numpy as np,sklearn
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_score,recall_score,f1_score,average_precision_score,roc_auc_score,confusion_matrix
from app.anomaly_data import VERSION,dataset,write_dataset
from app.anomaly_features import FEATURES,FEATURE_VERSION,features,parse
from app.anomaly_model import score,sha,LIMITATIONS

def metrics(y,s,t,elapsed):
    pred=s>=t;tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    top=np.argsort(-s,kind="stable")[:max(1,round(len(y)*.1))]
    return {"precision":float(precision_score(y,pred,zero_division=0)),"recall":float(recall_score(y,pred,zero_division=0)),
            "f1":float(f1_score(y,pred,zero_division=0)),"average_precision":float(average_precision_score(y,s)),
            "roc_auc":float(roc_auc_score(y,s)),"false_positive_rate":float(fp/(fp+tn)),"precision_at_top_10_percent":float(y[top].mean()),
            "tp":int(tp),"fp":int(fp),"fn":int(fn),"tn":int(tn),"score_ms_per_transaction":elapsed*1000/len(y),
            "transactions_per_second":len(y)/max(elapsed,1e-9)}

def train(output,seed=42,days=120,trees=100,train_fraction=.6,validation_fraction=.2,dataset_dir=None):
    if not 30<=trees<=200 or not .5<=train_fraction<=.7 or not .15<=validation_fraction<=.25 or train_fraction+validation_fraction>.85:
        raise ValueError("invalid training config")
    output.mkdir(parents=True,exist_ok=True)
    if dataset_dir is None:
        rows,labels=write_dataset(output,seed,days)
    else:
        # Explicit path to a previously generated synthetic dataset; never load
        # a serialized artifact or train on uploaded enterprise documents.
        raw=(dataset_dir/"transactions.csv").read_bytes()
        rows=parse(raw)
        raw_labels=(dataset_dir/"labels.csv").read_bytes()
        labels=list(csv.DictReader(raw_labels.decode("utf-8").splitlines()))
        if len(labels)!=len(rows) or [l.get("transaction_id") for l in labels]!=[r["transaction_id"] for r in rows] or any(l.get("label") not in {"0","1"} for l in labels):
            raise ValueError("label alignment mismatch")
        for l in labels:l["label"]=int(l["label"])
        days=(date.fromisoformat(rows[-1]["transaction_date"])-date.fromisoformat(rows[0]["transaction_date"])).days+1
        expected_rows,expected_labels=dataset(seed,days)
        if rows!=expected_rows or labels!=expected_labels:raise ValueError("dataset is not the declared synthetic generator output")
        (output/"transactions.csv").write_bytes(raw);(output/"labels.csv").write_bytes(raw_labels)
    prepared=features(rows);start=date.fromisoformat(rows[0]["transaction_date"])
    split={k:[] for k in ("train","validation","test")}
    by_id={r["transaction_id"]:r["label"] for r in labels}
    for r in prepared:
        day=(date.fromisoformat(r["transaction"]["transaction_date"])-start).days
        part="train" if day<int(days*train_fraction) else "validation" if day<int(days*(train_fraction+validation_fraction)) else "test"
        split[part].append(r)
    x={k:np.asarray([r["vector"] for r in v],dtype=float) for k,v in split.items()}
    y={k:np.array([by_id[r["transaction"]["transaction_id"]] for r in v]) for k,v in split.items()}
    if any(len(np.unique(y[k]))!=2 for k in ("validation","test")):raise ValueError("split requires both classes")
    # Labels are never used to fit either model, or to filter training rows.
    idx=[0,1,2,3,5,6,9];tx=x["train"][:,idx]
    med=np.median(tx,axis=0);mad=1.4826*np.median(np.abs(tx-med),axis=0)
    q25,q75=np.percentile(tx,[25,75],axis=0)
    scale=np.where(mad>1e-6,mad,np.maximum((q75-q25)/1.349,.2))
    robust={"indices":idx,"median":med.tolist(),"scale":scale.tolist(),"q25":q25.tolist(),"q75":q75.tolist(),"mad_scaled":mad.tolist()}
    forest=IsolationForest(n_estimators=trees,max_samples=min(256,len(tx)),contamination="auto",random_state=seed,n_jobs=1)
    t=perf_counter();forest.fit(x["train"]);fit_seconds=perf_counter()-t
    models={};csv_rows=[];fitted={"robust_statistics":robust,"isolation_forest":forest}
    for name,model in fitted.items():
        path=output/(name+(".joblib" if name=="isolation_forest" else ".json"))
        if name=="isolation_forest":joblib.dump(model,path,compress=3)
        else:path.write_text(json.dumps(model,allow_nan=False))
        t=perf_counter();vs=score(name,model,x["validation"]);duration=perf_counter()-t
        candidates=np.unique(np.quantile(vs,np.linspace(.65,.99,35)))
        best=max(candidates,key=lambda v:(f1_score(y["validation"],vs>=v,zero_division=0),v))
        thresholds={"more":float(min(best,np.quantile(vs,.80))),"default":float(best),"fewer":float(max(best,np.quantile(vs,.97)))}
        digest=sha(path);vhash=hashlib.sha256(json.dumps({"sha":digest,"thresholds":thresholds,"feature_version":FEATURE_VERSION},sort_keys=True).encode()).hexdigest()[:16]
        models[name]={"version":f"{VERSION}:{name}:{vhash}","algorithm":name,"artifact":path.name,"sha256":digest,
                      "artifact_bytes":path.stat().st_size,"thresholds":thresholds,
                      "validation":metrics(y["validation"],vs,best,duration),"training_seconds":fit_seconds if name=="isolation_forest" else None}
        for level,threshold in thresholds.items():
            csv_rows.append({"model":name,"split":"validation","level":level,"threshold":threshold,**metrics(y["validation"],vs,threshold,duration)})
    selected=max(models,key=lambda n:(models[n]["validation"]["f1"],models[n]["validation"]["precision"],n))
    # Final test is evaluated only after both thresholds and model selection are frozen.
    for name,model in fitted.items():
        t=perf_counter();s=score(name,model,x["test"]);duration=perf_counter()-t
        for level,threshold in models[name]["thresholds"].items():
            m=metrics(y["test"],s,threshold,duration)
            csv_rows.append({"model":name,"split":"test","level":level,"threshold":threshold,**m})
            if level=="default":models[name]["test"]=m
    meta={"dataset_version":VERSION,"synthetic":True,"dataset_sha256":sha(output/"transactions.csv"),"label_sha256":sha(output/"labels.csv"),
          "feature_version":FEATURE_VERSION,"features":FEATURES,"selected":selected,"registered_at":datetime.now(timezone.utc).isoformat(),
          "configuration":{"seed":seed,"days":days,"trees":trees,"train_fraction":train_fraction,"validation_fraction":validation_fraction,
                           "contamination":"auto; threshold separately selected on validation only"},
          "dependencies":{"sklearn":sklearn.__version__,"numpy":np.__version__,"joblib":joblib.__version__},
          "splits":{k:{"rows":len(v),"positives":int(y[k].sum()),"first":v[0]["transaction"]["transaction_date"],"last":v[-1]["transaction"]["transaction_date"]} for k,v in split.items()},
          "models":models,"limitations":LIMITATIONS}
    (output/"registry.json").write_text(json.dumps(meta,indent=2,allow_nan=False))
    with (output/"evaluation.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=csv_rows[0].keys());w.writeheader();w.writerows(csv_rows)
    (output/"experiment.md").write_text("# Stratum synthetic anomaly experiment\n\nSelected on validation F1: "+selected+"\n\n"+
      "| Model | Validation F1 | Test F1 | Test AP | Test ROC-AUC |\n|---|---:|---:|---:|---:|\n"+
      "".join(f"| {n} | {m['validation']['f1']:.4f} | {m['test']['f1']:.4f} | {m['test']['average_precision']:.4f} | {m['test']['roc_auc']:.4f} |\n" for n,m in models.items())+
      "\n"+"\n".join("- "+l for l in LIMITATIONS))
    return meta
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path);p.add_argument("--seed",type=int,default=42);p.add_argument("--days",type=int,default=120);p.add_argument("--trees",type=int,default=100);p.add_argument("--train-fraction",type=float,default=.6);p.add_argument("--validation-fraction",type=float,default=.2);p.add_argument("--dataset-dir",type=Path)
    a=p.parse_args();meta=train(a.output,a.seed,a.days,a.trees,a.train_fraction,a.validation_fraction,a.dataset_dir)
    print(json.dumps(meta,indent=2,allow_nan=False))
