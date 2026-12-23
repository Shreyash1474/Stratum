"""Executed inside the existing inference image. Only synthetic passages on stdin.
Exact normalized cosine ranking, one model per process. No Qdrant writes.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import urllib.request
import numpy as np

def http(path,payload=None):
    body=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request("http://127.0.0.1:8080"+path,data=body,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as r:return json.load(r)

def artifact_bytes(meta):
    from huggingface_hub import snapshot_download
    try:
        directory=Path(snapshot_download(repo_id=meta["artifact_repo"],revision=meta["revision"],cache_dir="/models/hub",local_files_only=True,token=False))
        files=[directory/meta["artifact_file"],directory/"tokenizer.json"]
        return sum(f.stat().st_size for f in files if f.is_file())
    except (OSError,ValueError):
        return None
    except Exception:
        # Metadata size cannot be determined without fetching: keep unavailable.
        return None

def main():
    mode=sys.argv[1]
    if mode not in ("existing","cached","download"):raise ValueError("Invalid execution mode")
    fixture=json.load(sys.stdin)
    passages=fixture["passages"];queries=fixture["queries"]
    if not 1<=len(passages)<=200 or not 1<=len(queries)<=50:raise ValueError("Bounded experiment input exceeded")
    start=time.monotonic()
    if mode=="existing":
        meta=http("/model")
        encode=lambda texts,query: http("/embed",{"texts":texts,"query":query})
    else:
        import server
        if server.MODEL!="sentence-transformers/all-MiniLM-L6-v2":raise ValueError("Candidate model mismatch")
        marker=Path("/models")/("revision-"+hashlib.sha256((server.MODEL+"|"+os.getenv("EMBEDDING_REVISION","").strip()).encode()).hexdigest()[:20]+".json")
        if mode=="cached":
            if not marker.is_file():
                print(json.dumps({"status":"skipped","reason":"candidate_revision_not_cached","model":server.MODEL}));return
            from huggingface_hub import snapshot_download
            revision=json.loads(marker.read_text())["revision"]
            try:
                spec=server.MODELS[server.MODEL]
                directory=Path(snapshot_download(repo_id=spec["repo"],revision=revision,allow_patterns=[spec["file"],spec["tokenizer"]],cache_dir="/models/hub",local_files_only=True,token=False))
                if not all((directory/p).is_file() for p in (spec["file"],spec["tokenizer"])):raise FileNotFoundError()
            except Exception:
                print(json.dumps({"status":"skipped","reason":"candidate_artifacts_not_cached","model":server.MODEL}));return
        model=server.Encoder()
        meta=model.metadata
        encode=model.embed
    load_seconds=time.monotonic()-start
    if not meta["normalized"]:raise ValueError("Expected normalized embeddings")
    def batch(texts,query):
        vectors=[];counts=[]
        for off in range(0,len(texts),4):
            res=encode(texts[off:off+4],query)
            for name in ("model","revision","dimension","normalized","preprocessing"):
                if res[name]!=meta[name]:raise ValueError("Model identity changed")
            vectors.extend(res["vectors"]);counts.extend(res["token_counts"])
        v=np.asarray(vectors,dtype=np.float32)
        if v.shape!=(len(texts),meta["dimension"]) or not np.isfinite(v).all() or not np.allclose(np.linalg.norm(v,axis=1),1,atol=.01):
            raise ValueError("Invalid embedding result")
        if len(counts)!=len(texts) or max(counts)>meta["max_tokens"]:raise ValueError("Token budget violation")
        return v,counts
    start=time.monotonic()
    p,pt=batch([r["text"] for r in passages],False)
    passage_seconds=time.monotonic()-start
    start=time.monotonic()
    q,qt=batch([r["query"] for r in queries],True)
    query_seconds=time.monotonic()-start
    start=time.monotonic()
    scores=q @ p.T
    rankings={row["id"]:[passages[int(i)]["id"] for i in np.argsort(-scores[j],kind="stable")] for j,row in enumerate(queries)}
    rank_seconds=time.monotonic()-start
    print(json.dumps({"status":"completed","model":meta,"model_artifact_bytes":artifact_bytes(meta),"load_seconds":load_seconds,
                      "passage_encode_seconds":passage_seconds,"passages_per_second":len(passages)/max(passage_seconds,1e-9),
                      "query_encode_seconds":query_seconds,"cosine_rank_seconds":rank_seconds,
                      "vector_bytes":p.nbytes,"max_passage_model_tokens":max(pt),"max_query_model_tokens":max(qt),
                      "worker_peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"similarity":"exact cosine on normalized float32 vectors",
                      "rankings":rankings},allow_nan=False))

if __name__=="__main__":main()
