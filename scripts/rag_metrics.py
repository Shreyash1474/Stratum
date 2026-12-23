"""Deterministic ranking metrics for explicit, potentially incomplete qrels."""
import math
import random
import statistics
from evaluate_retrieval import percentile

KS=(1,3,5,10)

def ranking_metrics(ranking, grades, k):
    """Remove duplicate identities before truncation; unknown = zero gain.
    AP@K denominator is min(K, known relevant count). No positive labels => N/A.
    """
    if k<1 or any(not isinstance(v,int) or v<0 or v>4 for v in grades.values()):
        raise ValueError("Invalid cutoff or grade")
    ranked=list(dict.fromkeys(ranking))[:k]
    positive=sum(v>0 for v in grades.values())
    if not positive:
        return None
    hits=[int(grades.get(x,0)>0) for x in ranked]
    gains=[grades.get(x,0) for x in ranked]
    dcg=sum((2**g-1)/math.log2(i+2) for i,g in enumerate(gains))
    ideal=sum((2**g-1)/math.log2(i+2) for i,g in enumerate(sorted(grades.values(),reverse=True)[:k]))
    return {"precision":sum(hits)/k,"recall":sum(hits)/positive,
            "hit_rate":float(any(hits)),"mrr":next((1/(i+1) for i,h in enumerate(hits) if h),0.0),
            "ap":sum(sum(hits[:i+1])/(i+1) for i,h in enumerate(hits) if h)/min(k,positive),
            "dcg":dcg,"ndcg":dcg/ideal,"failure_rate":float(not any(hits)),
            "judged_at_k":sum(x in grades for x in ranked)/k}

def distribution(values):
    if not values:
        return None
    return {"n":len(values),"mean":statistics.mean(values),"median":statistics.median(values),
            "sample_sd":statistics.stdev(values) if len(values)>1 else None,
            "p95":percentile(values,.95)}

def paired_delta(base,candidate,seed=42,resamples=2000):
    """Paired percentile bootstrap over cases, not independent samples."""
    if set(base)!=set(candidate):
        raise ValueError("Paired metric cohorts differ")
    if not base:
        return None
    diffs=[candidate[k]-base[k] for k in sorted(base)]
    mean=statistics.mean(diffs)
    baseline=statistics.mean(base.values())
    interval=None
    if len(diffs)>1:
        rng=random.Random(seed)
        sample=[statistics.mean(rng.choices(diffs,k=len(diffs))) for _ in range(resamples)]
        interval=[percentile(sample,.025),percentile(sample,.975)]
    return {"n":len(diffs),"mean_delta":mean,"relative_delta":mean/baseline if baseline else None,
            "bootstrap_95_interval":interval,"seed":seed,"resamples":resamples if interval else 0,
            "improved":sum(x>0 for x in diffs),"degraded":sum(x<0 for x in diffs),"unchanged":sum(x==0 for x in diffs)}
