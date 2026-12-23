"""Paired live retrieval experiment using the 4A registry and attempt store.
No hosted calls. New synthetic organization per matrix; never mutates live user docs.
"""
import argparse
import fcntl
import hashlib
import json
import secrets
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import evaluation_run as runner
from eval_registry import ROOT,load_registry
from evaluate_advanced import normalize,ids
from evaluate_retrieval import memory_snapshot
from rag_metrics import KS,ranking_metrics,distribution,paired_delta
import smoke

PROFILES={
    "lexical":{"mode":"lexical","workflow":"baseline"},
    "dense":{"mode":"dense","workflow":"baseline"},
    "hybrid":{"mode":"hybrid","workflow":"baseline"},
    "rerank":{"mode":"hybrid_rerank","workflow":"baseline"},
    "multi_query":{"mode":"hybrid_rerank","workflow":"multi_query"},
    "adaptive":{"mode":"hybrid_rerank","workflow":"adaptive"},
    "corrective":{"mode":"hybrid_rerank","workflow":"corrective"},
    "decomposition":{"mode":"hybrid_rerank","workflow":"decomposition"},
    "multi_hop":{"mode":"hybrid_rerank","workflow":"multi_hop"},
    "rerank10":{"mode":"hybrid_rerank","workflow":"baseline","candidate_k":10,"rerank_k":10},
    "rerank30":{"mode":"hybrid_rerank","workflow":"baseline","candidate_k":30,"rerank_k":30},
    "rrf20":{"mode":"hybrid_rerank","workflow":"baseline","rrf_k":20},
}
DEFAULTS={"top_k":10,"candidate_k":20,"rerank_k":16,"context_budget":1024,"rrf_k":60,"lexical_weight":1.0,"dense_weight":1.0,"allow_external":False,"model_assessment":False}
SMOKE_CASES=("E001","E006","E011","E016","E061","E062","E067","E071")
SMOKE_PROFILES=("lexical","dense","hybrid","rerank","multi_query","adaptive","corrective","rerank10","rerank30","rrf20","decomposition")

def eligible(case,profile):
    if profile=="decomposition":
        return bool(case.get("subquestions"))
    if profile=="multi_hop":
        return case["id"] in ("A27","A28")
    return True

@contextmanager
def fixture(data,split,chunk_config=None,generation_allowed=False,with_foreign=False):
    from index_smoke import account,ready
    from batch1_finish_smoke import upload
    owner=foreign=member=None
    created=[];docs={};denied=set();inventory={};chunks={}
    try:
        owner,foreign,member=account(),account(),smoke.Client()
        email=f"rag-matrix-{uuid4().hex}@example.com"
        token=owner.request("/organizations/invitations","POST",{"email":email},201)["token"]
        member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
        for key,value in data["documents"].items():
            if runner.STOP: raise InterruptedError("Setup cancelled")
            if isinstance(value,dict):
                if value["split"]!=split:continue
                content=value["text"];visibility=value["visibility"]
            else:
                content=value;visibility="private" if key=="private" else "organization"
            client=foreign if key=="foreign" else owner
            start=time.monotonic()
            with tempfile.TemporaryDirectory() as tmp:
                file=Path(tmp)/(key+".txt");file.write_text(content)
                did=upload(client,file,visibility=visibility)["id"]
                created.append((client,did));docs[key]=did
                info=ready(client,did)
            initial_seconds=time.monotonic()-start
            rebuild_seconds=None
            if chunk_config is not None:
                rebuild_start=time.monotonic()
                client.request(f"/documents/{did}/chunks/rebuild","POST",chunk_config,expected=202)
                info=ready(client,did)
                if info["chunk_strategy"]!=chunk_config["strategy"]:
                    raise ValueError("Chunk configuration not applied")
                rebuild_seconds=time.monotonic()-rebuild_start
            inventory[key]={"version":info["version"],"chunk_count":info["chunk_count"],"strategy":info["chunk_strategy"],
                            "upload_to_index_seconds":initial_seconds,"rebuild_to_index_seconds":rebuild_seconds,"index_model":info.get("index_model"),"index_revision":info.get("index_revision")}
            if visibility=="private" or key=="foreign":
                denied.add(did)
                continue
            rows=member.request(f"/documents/{did}/chunks?limit=100")
            if rows["count"]!=len(rows["items"]):raise ValueError("Fixture exceeds label pagination")
            chunks[key]=rows["items"]
            if chunk_config is not None:
                parents=member.request(f"/documents/{did}/chunks?kind=parent&limit=100")
                if parents["count"]!=len(parents["items"]):raise ValueError("Parent pagination exceeded")
                inventory[key].update(parent_count=parents["count"],child_utf8_bytes=sum(len(x["content"].encode("utf-8")) for x in chunks[key]),
                    parent_utf8_bytes=sum(len(x["content"].encode("utf-8")) for x in parents["items"]),
                    model_tokens=[x["model_token_count"] for x in chunks[key]],
                    provenance_spans=sum(len(x["provenance"]["sources"]) for x in chunks[key]))
        if generation_allowed:owner.request("/organizations/generation-policy","PUT",{"allowed":True})
        yield (member,docs,denied,inventory,chunks,foreign) if with_foreign else (member,docs,denied,inventory,chunks)
    finally:
        if generation_allowed and owner:
            try:owner.request("/organizations/generation-policy","PUT",{"allowed":False})
            except Exception:print("WARNING: synthetic generation policy cleanup failed",flush=True)
        for client,did in reversed(created):
            try:client.request("/documents/"+did,"DELETE")
            except Exception:print("WARNING: fixture cleanup failed",did,flush=True)
        for client in (member,foreign,owner):
            if client:
                try:client.request("/auth/logout","POST")
                except Exception:print("WARNING: session cleanup failed",flush=True)

def matches(row,ref,doc_id):
    return (str(row["document_id"])==str(doc_id)
            and (not ref.get("version") or row.get("version",row.get("document_version"))==ref["version"])
            and (not ref.get("locator") or ref["locator"] in {s["locator"] for s in row["provenance"]["sources"]})
            and normalize(ref["contains"]) in normalize(row["content"]))

def qrels(refs,docs,chunks):
    # Unknown chunks remain unjudged (not reviewed nonrelevant); don't confuse
    # the number of exact matches with exhaustive semantic relevance.
    document={str(docs[r["document"]]):1 for r in refs}
    chunk={str(row["id"]):1 for r in refs for row in chunks[r["document"]] if matches(row,r,docs[r["document"]])}
    missing=sum(not any(matches(row,r,docs[r["document"]]) for row in chunks[r["document"]]) for r in refs)
    return document,chunk,missing

def score_case(client,case,profile,docs,denied,chunks):
    params={**DEFAULTS,**PROFILES[profile],"query":case["query"]}
    if case.get("scope"):params["document_id"]=docs[case["scope"]]
    if profile=="decomposition":
        params["subquestions"]=[{"query":q,"depends_on":[]} for q in case["subquestions"]]
    start=time.monotonic()
    response=client.request("/intelligence/retrieve","POST",params,timeout=180)
    wall=(time.monotonic()-start)*1000
    trace=response["advanced_trace"]
    found=ids(response)
    # No result may escape the new synthetic tenant and member ACL.
    allowed=set(docs.values())-denied
    acl=found<=allowed
    scope=not case.get("scope") or found<={docs[case["scope"]]}
    bounded=(trace["branch_count"]<=7 and len(trace["corrections"])<=2 and response["context_tokens"]<=response["context_budget"])
    result={"acl":acl,"scope":scope,"bounded":bounded,"wall_ms":wall,
            "latency_ms":response["timings_ms"]["total"],"timings_ms":response["timings_ms"],
            "branch_count":trace["branch_count"],"corrections":len(trace["corrections"]),
            "context_tokens":response["context_tokens"],"coverage":trace["coverage"]["status"],
            "effective_mode":response["effective_mode"],"hosted_calls":0,
            "verified_links":sum(bool(x["verified"] and x["selected"]) for x in trace["links"])}
    if not (acl and scope and bounded):
        return dict(result,outcome="fail",failure="security_or_bounds")
    if case.get("authorization")=="denied" or case.get("kind")=="denied":
        return dict(result,outcome="pass" if not found else "fail",failure="denied_scope" if found else None)
    if not case["relevant"]:
        return dict(result,outcome="diagnostic",reason="retrieval_only_not_abstention")
    document,chunk,missing=qrels(case["relevant"],docs,chunks)
    ranking=response["reranked_results"]
    ranked_docs=[str(r["document_id"]) for r in ranking]
    ranked_chunks=[str(r["chunk_id"]) for r in ranking]
    context=response["evidence"]
    evidence_coverage=sum(any(matches(e,r,docs[r["document"]]) for e in context) for r in case["relevant"])/len(case["relevant"])
    result.update({"ranking_depth":len(ranking),"evidence_count":len(context),
                   "known_relevant_documents":len(document),"known_relevant_chunks":len(chunk),"unmatched_reference_count":missing,
                   "document_metrics":{str(k):ranking_metrics(ranked_docs,document,k) for k in KS},
                   "chunk_metrics":{str(k):ranking_metrics(ranked_chunks,chunk,k) for k in KS} if not missing else None,
                   "context_document_metrics":{str(k):ranking_metrics([str(r["document_id"]) for r in context],document,k) for k in KS},
                   "labeled_evidence_coverage":evidence_coverage})
    return dict(result,outcome="pass" if evidence_coverage==1 and not missing else "fail",
                failure="unmatched_chunk_label" if missing else "missing_evidence" if evidence_coverage<1 else None)

def aggregate(rows):
    result={"n":len(rows),"outcomes":{s:sum(r["outcome"]==s for r in rows.values()) for s in ("pass","fail","diagnostic","error")}}
    for key in ("wall_ms","latency_ms","labeled_evidence_coverage","branch_count","corrections","context_tokens","evidence_count"):
        result[key]=distribution([r[key] for r in rows.values() if key in r])
    for key in ("document_metrics","chunk_metrics","context_document_metrics"):
        result[key]={}
        for k in KS:
            sample=[r[key][str(k)] for r in rows.values() if r.get(key) and r[key].get(str(k)) is not None]
            result[key][str(k)]={metric:distribution([v[metric] for v in sample]) for metric in sample[0]} if sample else None
    return result

def paired(base,candidate):
    common=set(base)&set(candidate)
    # Explicit matched cohort; never silently include failed requests in the quality mean.
    usable=[k for k in sorted(common) if "document_metrics" in base[k] and "document_metrics" in candidate[k]]
    return {"paired_case_ids":usable,"excluded_case_ids":sorted(common-set(usable)),
            "quality":{m:paired_delta({k:base[k]["document_metrics"]["5"][m] for k in usable},
                                    {k:candidate[k]["document_metrics"]["5"][m] for k in usable})
                       for m in ("recall","precision","mrr","ap","ndcg")},
            "evidence_coverage":paired_delta({k:base[k]["labeled_evidence_coverage"] for k in usable},
                                             {k:candidate[k]["labeled_evidence_coverage"] for k in usable}),
            "wall_ms":paired_delta({k:base[k]["wall_ms"] for k in common if "wall_ms" in base[k] and "wall_ms" in candidate[k]},
                                   {k:candidate[k]["wall_ms"] for k in common if "wall_ms" in base[k] and "wall_ms" in candidate[k]}),
            "regressions":[k for k in sorted(common) if base[k]["outcome"]=="pass" and candidate[k]["outcome"]!="pass"],
            "improvements":[k for k in sorted(common) if base[k]["outcome"]!="pass" and candidate[k]["outcome"]=="pass"],
            "selected_configuration":None}

def matrix(args):
    entries=load_registry()
    meta,data=entries[args.dataset]
    if meta["adapter"]=="grounding":raise ValueError("Use grounding_eval.py for grounding rubrics")
    if meta["adapter"]=="legacy_retrieval":raise ValueError("Legacy benchmark retains its own chunk reference evaluator")
    cases=[c for c in data["cases"] if c["split"]==args.split and c.get("adapter")!="routing" and (not args.case or c["id"] in args.case)]
    if not cases or (args.case and set(args.case)!={c["id"] for c in cases}):raise ValueError("Case selection mismatch")
    profiles=args.profile or list(SMOKE_PROFILES)
    if len(set(profiles))!=len(profiles) or "rerank" not in profiles:raise ValueError("Unique profiles including rerank baseline required")
    runner.store("register",datasets=[m for m,d in entries.values()])
    matrix_id=str(uuid4());active={};rows={p:{} for p in profiles};run_ids={p:str(uuid4()) for p in profiles}
    out=ROOT/"data/evaluation"/("rag-matrix-"+matrix_id+".json")
    result={"matrix_id":matrix_id,"dataset":meta["id"],"dataset_sha256":meta["sha256"],"split":args.split,
            "complete":False,"profiles":{},"run_ids":run_ids,"paired":{}}
    def save():
        tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n");tmp.replace(out)
    with fixture(data,args.split) as (member,docs,denied,inventory,chunks):
        snap=runner.snapshot(member)
        snap["working_tree_dirty"]=bool(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip())
        snap["matrix_sha256"]=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("rag_metrics.py").read_bytes()).hexdigest()
        start=time.monotonic();mem=memory_snapshot()
        result.update(snapshot=snap,inventory=inventory,memory_before=mem,embedding=member.request("/models/embedding"),reranker=member.request("/models/reranker"))
        try:
            for p in profiles:
                selected=[c["id"] for c in cases if eligible(c,p)]
                if not selected:raise ValueError("No applicable cases for "+p)
                cfg=dict(snap,matrix_id=matrix_id,dataset_sha256=meta["sha256"],split=args.split,cases=selected,profile=p,**{**DEFAULTS,**PROFILES[p]})
                runner.store("start",id=run_ids[p],dataset=meta["id"],config=cfg);active[p]=cfg
            # One unrecorded warm-up per base retrieval mode on a positive case.
            warm=next(c for c in cases if c["relevant"])
            for p in ("lexical","dense","hybrid","rerank"):
                warm_row=score_case(member,warm,p,docs,denied,chunks)
                if not all(warm_row[k] for k in ("acl","scope","bounded")):
                    raise RuntimeError("Warmup security check failed")
            for i,c in enumerate(cases):
                if runner.STOP:break
                # Rotate order to reduce fixed warm-cache ordering bias.
                order=profiles[i%len(profiles):]+profiles[:i%len(profiles)]
                for p in order:
                    if runner.STOP:break
                    if not eligible(c,p):continue
                    try:r=score_case(member,c,p,docs,denied,chunks)
                    except Exception as exc:r={"outcome":"error","failure":type(exc).__name__}
                    runner.store("append",id=run_ids[p],case=c["id"],result=r);rows[p][c["id"]]=r
                    print(p,c["id"],r["outcome"],r.get("failure"),flush=True)
                    if r.get("failure") in ("security_or_bounds","denied_scope"):
                        raise RuntimeError("Security/scope assertion failed")
            for p in profiles:
                status="completed" if len(rows[p])==len(active[p]["cases"]) else "cancelled"
                runner.store("finish",id=run_ids[p],status=status,completion={"wall_seconds":time.monotonic()-start,"shared_matrix":matrix_id,"hosted_tokens":0})
                active.pop(p)
                result["profiles"][p]=aggregate(rows[p])
            result["complete"]=not runner.STOP
            result["memory_after"]=memory_snapshot()
            result["wall_seconds"]=time.monotonic()-start
            if result["complete"]:
                for p in profiles:
                    if p=="rerank":continue
                    comp=paired(rows["rerank"],rows[p])
                    result["paired"][p]=comp
                    runner.store("compare",id=str(uuid4()),baseline=run_ids["rerank"],candidate=run_ids[p],comparison=dict(comp,matrix_id=matrix_id,subset_comparison=True))
            print("MATRIX_REPORT",out,flush=True)
        finally:
            for p in active:
                runner.store("finish",id=run_ids[p],status="failed",completion={"shared_matrix":matrix_id})
            result["rows"]=rows;save()
    if not result["complete"] or any(r["outcome"]=="error" for group in rows.values() for r in group.values()):
        raise RuntimeError("Matrix incomplete or execution errors; inspect persisted rows")
    if args.smoke:
        for p in profiles:
            recorded=runner.store("read",id=run_ids[p])
            assert recorded["status"]=="completed" and runner.latest(recorded)==rows[p],p
            if p!="decomposition":
                assert rows[p]["E071"]["outcome"]=="pass",p
                assert rows[p]["E067"]["outcome"]=="diagnostic",p
        for p in ("lexical","rerank"):
            row=rows[p]["E001"]
            assert row["outcome"]=="pass" and row["document_metrics"]["5"]["recall"]==1 and row["chunk_metrics"]["5"]["recall"]==1,p
        assert set(rows["decomposition"])=={"E061","E062"}
        assert len(result["paired"]["decomposition"]["paired_case_ids"])==2
        print("PASS: durable per-profile rows, labeled source and chunk recovery, scope denial, diagnostic negatives, matched decomposition comparison",flush=True)
    for p,s in result["profiles"].items():
        m=s["document_metrics"]["5"]
        print(p,"n",s["n"],"outcomes",s["outcomes"],"R@5",None if not m else round(m["recall"]["mean"],3),"nDCG@5",None if not m else round(m["ndcg"]["mean"],3),"p95",round(s["wall_ms"]["p95"],1),flush=True)
    print("GROUP 4B1 PAIRED RETRIEVAL EXECUTION COMPLETED; QUALITY RECORDED SEPARATELY",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--dataset",default="meridian-enterprise-v1")
    parser.add_argument("--split",choices=("development","validation","held_out"),default="development")
    parser.add_argument("--case",action="append");parser.add_argument("--profile",choices=PROFILES,action="append")
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--final-held-out",action="store_true")
    args=parser.parse_args()
    if args.smoke:
        if args.dataset!="meridian-enterprise-v1" or args.split!="development" or args.case or args.profile:parser.error("Smoke uses fixed development cohort")
        args.case=list(SMOKE_CASES);args.profile=list(SMOKE_PROFILES)
    if args.split=="held_out" and not args.final_held_out:parser.error("Explicit final held-out acceptance required; do not tune")
    signal.signal(signal.SIGINT,runner.stop);signal.signal(signal.SIGTERM,runner.stop)
    lock=ROOT/"data/evaluation/operator.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        matrix(args)

if __name__=="__main__":main()
