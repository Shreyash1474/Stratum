"""Real per-tenant chunk/index rebuilds, paired retrieval and fixed embedding comparison."""
import argparse
import fcntl
import hashlib
import json
import signal
import subprocess
import time
from pathlib import Path
from uuid import uuid4
import evaluation_run as runner
from eval_registry import ROOT,load_registry
from evaluate_retrieval import memory_snapshot
from rag_matrix import fixture,score_case,aggregate,paired,qrels
from rag_metrics import KS,ranking_metrics,distribution,paired_delta

DATASET="meridian-chunking-v1"
PROFILES={
    "structural256":{"strategy":"structural","max_tokens":256,"overlap":32},
    "fixed128":{"strategy":"fixed","max_tokens":128,"overlap":0},
    "fixed128_overlap":{"strategy":"fixed","max_tokens":128,"overlap":24},
    "recursive192":{"strategy":"recursive","max_tokens":192,"overlap":24},
    "parent128":{"strategy":"parent_child","max_tokens":128,"overlap":16},
    "semantic128":{"strategy":"semantic","max_tokens":128,"overlap":0,"semantic_threshold":.55},
}
DEFAULTS=list(PROFILES)[:-1]

def save(path,report):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)

def resource_report(inventory,dimension):
    docs=[d for d in inventory.values() if "model_tokens" in d] # only member-authorized documents
    counts=[v for d in docs for v in d["model_tokens"]]
    if not counts or any(type(v)!=int or v<=0 for v in counts):raise ValueError("Missing actual tokenizer counts")
    children=sum(d["chunk_count"] for d in docs)
    if len(counts)!=children:raise ValueError("Index/chunk count mismatch")
    return {"accessible_documents":len(docs),"child_chunks":children,"parent_chunks":sum(d["parent_count"] for d in docs),
            "child_utf8_bytes":sum(d["child_utf8_bytes"] for d in docs),
            "parent_utf8_bytes":sum(d["parent_utf8_bytes"] for d in docs),
            "provenance_spans":sum(d["provenance_spans"] for d in docs),
            "estimated_raw_float32_vector_bytes":children*dimension*4,
            "model_token_counts":distribution(counts),"max_model_tokens":max(counts),
            "sum_rebuild_to_index_seconds":sum(d["rebuild_to_index_seconds"] for d in docs)}

def embedding_input(cases,docs,chunks):
    # All models receive the very same indexed 128-token children, not a different chunking treatment.
    records=[{"id":str(row["id"]),"text":row["content"]} for group in chunks.values() for row in group]
    if len({v["id"] for v in records})!=len(records):raise ValueError("Duplicate chunk id")
    queries=[]
    for c in cases:
        if not c["relevant"]:continue
        _,known,missing=qrels(c["relevant"],docs,chunks)
        queries.append({"id":c["id"],"query":c["query"],"known":known,"unmatched_references":missing})
    return {"passages":records,"queries":queries}

def embedding_experiment(payload,allow_download):
    code=(ROOT/"scripts/embedding_cosine_worker.py").read_text()
    def invoke(command,mode,timeout):
        t=time.monotonic();mem_before=memory_snapshot()
        p=subprocess.run(command+["python","-c",code,mode],input=json.dumps(payload),text=True,capture_output=True,timeout=timeout,cwd=ROOT)
        if p.returncode:
            # Never dump runtime logs or environment values. Distinguish missing cache from failed inference.
            raise RuntimeError(f"Embedding worker {mode} exited {p.returncode}; inspect local Docker logs")
        result=json.loads(p.stdout)
        result.update(operator_wall_seconds=time.monotonic()-t,memory_before=mem_before,memory_after=memory_snapshot())
        if result["status"]=="completed":
            lookup={q["id"]:q for q in payload["queries"]}
            result["metrics"]={cid:{str(k):ranking_metrics(ranking,lookup[cid]["known"],k) for k in KS} if not lookup[cid]["unmatched_references"] else None for cid,ranking in result.pop("rankings").items()}
        return result
    bge=invoke(["docker","compose","exec","-T","inference"],"existing",300)
    # A second model runs in a disposable container, never changes the live service.
    # Existing model cache is reused; network downloads are explicitly opt-in.
    candidate_name="stratum-embedding-eval-"+uuid4().hex[:12]
    cmd=["docker","compose","run","--rm","--no-deps","-T","--name",candidate_name,"-e","EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2","-e","EMBEDDING_REVISION=","-e","EMBEDDING_THREADS=1","-e","HF_HUB_OFFLINE="+("0" if allow_download else "1"),"inference"]
    try:
        mini=invoke(cmd,"download" if allow_download else "cached",900 if allow_download else 180)
    except (RuntimeError,subprocess.TimeoutExpired) as exc:
        mini={"status":"error","reason":type(exc).__name__,"model":"sentence-transformers/all-MiniLM-L6-v2"}
    finally:
        # Only remove the unique disposable container created above, even on timeout.
        subprocess.run(["docker","rm","-f",candidate_name],capture_output=True,timeout=30,cwd=ROOT)
    return {"baseline":bge,"candidate":mini,"comparison":embedding_pair(bge,mini),"same_passages":len(payload["passages"]),"same_queries":len(payload["queries"])}

def embedding_pair(a,b):
    if a["status"]!="completed" or b["status"]!="completed":return None
    keys=set(a["metrics"])&set(b["metrics"])
    good=[k for k in keys if a["metrics"][k] and b["metrics"][k]]
    return {m:paired_delta({k:a["metrics"][k]["5"][m] for k in good},{k:b["metrics"][k]["5"][m] for k in good}) for m in ("recall","precision","mrr","ndcg")}

def persist_embedding(result,payload,meta,split,matrix_id):
    run_ids={}
    for key in ("baseline","candidate"):
        model=result[key]
        if model["status"]!="completed":continue
        rid=str(uuid4());run_ids[key]=rid
        case_ids=[q["id"] for q in payload["queries"]]
        cfg={"matrix_id":matrix_id,"dataset_sha256":meta["sha256"],"split":split,"cases":case_ids,
             "model":model["model"],"chunk_config":PROFILES["fixed128"],"method":"exact_cosine_in_memory",
             "fixture_sha256":hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest(),
             "git":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
             "external":False,"generation_enabled":False}
        runner.store("start",id=rid,dataset=DATASET,config=cfg)
        ok=False
        try:
            for cid in case_ids:
                metrics=model["metrics"][cid]
                row={"outcome":"diagnostic" if metrics is None else "pass" if metrics["5"]["recall"]==1 else "fail",
                     "chunk_metrics":metrics,"reason":"unmatched_chunk_label" if metrics is None else None}
                runner.store("append",id=rid,case=cid,result=row)
            ok=True
        finally:
            runner.store("finish",id=rid,status="completed" if ok else "failed",completion={k:v for k,v in model.items() if k!="metrics"})
    if set(run_ids)=={"baseline","candidate"}:
        runner.store("compare",id=str(uuid4()),baseline=run_ids["baseline"],candidate=run_ids["candidate"],
                     comparison={"matrix_id":matrix_id,"paired_metrics":result["comparison"],"method":"exact_cosine_in_memory","selected_configuration":None})
    return run_ids

def run(args):
    registry=load_registry();meta,data=registry[DATASET]
    cases=[c for c in data["cases"] if c["split"]==args.split]
    profiles=args.profile or DEFAULTS
    if len(set(profiles))!=len(profiles):raise ValueError("Duplicate profile")
    if not args.embedding_only and "structural256" not in profiles:raise ValueError("Include the baseline")
    if args.embedding_only:profiles=["fixed128"]
    runner.store("register",datasets=[m for m,d in registry.values()])
    mid=str(uuid4());out=ROOT/"data/evaluation"/("chunk-matrix-"+mid+".json")
    report={"matrix_id":mid,"dataset":DATASET,"dataset_sha256":meta["sha256"],"split":args.split,"profiles":{},"runs":{},"comparison":{},"complete":False,"embedding":None}
    rows={};embedding_payload=None
    try:
        for p in profiles:
            if runner.STOP:raise InterruptedError("Cancelled")
            cfg=PROFILES[p];print("PROFILE",p,cfg,flush=True)
            mem=memory_snapshot()
            with fixture(data,args.split,chunk_config=cfg) as (member,docs,denied,inventory,chunks):
                snap=runner.snapshot(member)
                model=member.request("/models/embedding")
                resources=resource_report(inventory,model["dimension"])
                if resources["max_model_tokens"]>model["max_tokens"]:raise ValueError("Model limit violated")
                if p=="fixed128":embedding_payload=embedding_input(cases,docs,chunks)
                if args.embedding_only:continue
                rid=str(uuid4());report["runs"][p]=rid;rows[p]={}
                cfg_record=dict(snap,matrix_id=mid,dataset_sha256=meta["sha256"],split=args.split,cases=[c["id"] for c in cases],
                                chunk_config=cfg,profile=p,mode="hybrid_rerank",workflow="baseline",top_k=10,candidate_k=20,rerank_k=16,context_budget=1024,
                                matrix_sha256=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("rag_matrix.py").read_bytes()+Path(__file__).with_name("rag_metrics.py").read_bytes()).hexdigest())
                runner.store("start",id=rid,dataset=DATASET,config=cfg_record)
                complete=False
                try:
                    warm=score_case(member,next(c for c in cases if c["relevant"]),"rerank",docs,denied,chunks)
                    if not all(warm[k] for k in ("acl","scope","bounded")):raise RuntimeError("Warmup security check")
                    for c in cases:
                        if runner.STOP:raise InterruptedError("Cancelled")
                        try:r=score_case(member,c,"rerank",docs,denied,chunks)
                        except Exception as exc:r={"outcome":"error","failure":type(exc).__name__}
                        runner.store("append",id=rid,case=c["id"],result=r);rows[p][c["id"]]=r
                        print(p,c["id"],r["outcome"],r.get("failure"),flush=True)
                        if r.get("failure") in ("security_or_bounds","denied_scope") or r["outcome"]=="error":raise RuntimeError("Execution or security failure")
                    complete=True
                finally:
                    runner.store("finish",id=rid,status="completed" if complete else "failed",completion={"inventory":inventory,"resources":resources,"memory_before":mem,"memory_after":memory_snapshot(),"hosted_tokens":0})
                stored=runner.store("read",id=rid)
                assert stored["status"]=="completed" and runner.latest(stored)==rows[p]
                report["profiles"][p]={"resources":resources,"inventory":inventory,"metrics":aggregate(rows[p]),"model":model}
            save(out,report)
        if not args.embedding_only:
            for p in profiles:
                if p=="structural256":continue
                comp=paired(rows["structural256"],rows[p]);report["comparison"][p]=comp
                runner.store("compare",id=str(uuid4()),baseline=report["runs"]["structural256"],candidate=report["runs"][p],comparison=dict(comp,matrix_id=mid,selected_configuration=None))
        if embedding_payload is not None and not args.skip_embedding:
            report["embedding"]=embedding_experiment(embedding_payload,args.allow_model_download)
            report["embedding"]["run_ids"]=persist_embedding(report["embedding"],embedding_payload,meta,args.split,mid)
        if args.embedding_only and not report["embedding"]:raise ValueError("Embedding comparison absent")
        report["complete"]=True
    finally:
        report["rows"]=rows;save(out,report)
    if args.split=="development" and not args.embedding_only:
        for p in profiles:
            assert rows[p]["C012"]["outcome"]=="pass"
        assert any(r.get("labeled_evidence_coverage")==1 for r in rows["structural256"].values()),"No baseline source recovered"
    for p,v in report["profiles"].items():
        print(p,"chunks",v["resources"]["child_chunks"],"parents",v["resources"]["parent_chunks"],"outcomes",v["metrics"]["outcomes"],
              "evidence coverage",v["metrics"]["labeled_evidence_coverage"],"P95",v["metrics"]["wall_ms"]["p95"],flush=True)
    if report["embedding"]:
        for key in ("baseline","candidate"):
            result=report["embedding"][key]
            print("EMBEDDING",key,result["status"],result.get("model"),result.get("reason"),flush=True)
            if result.get("metrics"):
                vals=[v["5"]["recall"] for v in result["metrics"].values() if v]
                print("known-label chunk Recall@5",distribution(vals),flush=True)
    print("CHUNK_MATRIX_REPORT",out,flush=True)
    print("GROUP 4B2 CHUNKING EXPERIMENT COMPLETED; EMBEDDING STATUS REPORTED SEPARATELY",flush=True)
    if report["embedding"] and report["embedding"]["candidate"]["status"]=="error":
        print("WARNING: candidate experiment failed; chunk results are preserved",flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=["development","validation","held_out"],default="development")
    p.add_argument("--profile",action="append",choices=PROFILES)
    p.add_argument("--skip-embedding",action="store_true");p.add_argument("--embedding-only",action="store_true")
    p.add_argument("--allow-model-download",action="store_true",help="Explicitly allow MiniLM artifact download if absent")
    p.add_argument("--final-held-out",action="store_true")
    args=p.parse_args()
    if args.split=="held_out" and not args.final_held_out:p.error("Do not tune on held-out data")
    if args.embedding_only and args.skip_embedding:p.error("Conflicting options")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);run(args)

if __name__=="__main__":main()
