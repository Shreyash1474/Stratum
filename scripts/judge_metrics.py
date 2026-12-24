"""Agreement and prompt-regression summaries; missing scores stay missing."""
import statistics
from collections import Counter
from rag_metrics import distribution,paired_delta

def kappa(a,b):
    if len(a)!=len(b) or not a:return None
    n=len(a);agree=sum(x==y for x,y in zip(a,b))/n
    ca,cb=Counter(a),Counter(b)
    expected=sum(ca[k]*cb[k] for k in ca)/n**2
    return {"n":n,"agreement":agree,"cohen_kappa":(agree-expected)/(1-expected) if expected<1 else None}

def compare(a,b):
    common=sorted(set(a)&set(b))
    valid=[k for k in common if a[k]["outcome"]==b[k]["outcome"]=="pass"]
    metrics={}
    cats=next((list(a[k]["judgment"]["scores"]) for k in valid),[])
    for c in cats:
        paired=[k for k in valid if a[k]["judgment"]["scores"][c]>=0 and b[k]["judgment"]["scores"][c]>=0]
        x={k:a[k]["judgment"]["scores"][c]/2 for k in paired}
        y={k:b[k]["judgment"]["scores"][c]/2 for k in paired}
        metrics[c]={"paired":paired_delta(x,y),"mean_absolute_difference":statistics.mean(abs(x[k]-y[k]) for k in paired) if paired else None}
    left=[];right=[]
    for k in valid:
        ax={x["ordinal"]:x["status"] for x in a[k]["judgment"]["claims"]}
        bx={x["ordinal"]:x["status"] for x in b[k]["judgment"]["claims"]}
        for i in sorted(set(ax)&set(bx)):
            left.append(ax[i]);right.append(bx[i])
    return {"eligible_cases":common,"scored_cases":valid,"categories":metrics,"claim_agreement":kappa(left,right)}

def summary(rows,input_rate=None,output_rate=None):
    passed=[r for r in rows.values() if r["outcome"]=="pass"]
    labels=Counter(c["status"] for r in passed for c in r["judgment"]["claims"])
    n=sum(labels.values())
    scores={}
    for c in next((r["judgment"]["scores"] for r in passed),{}):
        scores[c]=distribution([r["judgment"]["scores"][c]/2 for r in passed if r["judgment"]["scores"][c]>=0])
    def token(field):
        vals=[r.get("usage",{}).get(field) for r in rows.values()]
        return {"known_sum":sum(v for v in vals if isinstance(v,int)),"reported_rows":sum(isinstance(v,int) for v in vals)}
    use={f:token(f) for f in ("input_tokens","output_tokens","total_tokens")}
    cost=None
    if input_rate is not None and output_rate is not None and use["input_tokens"]["reported_rows"]==use["output_tokens"]["reported_rows"]==len(rows):
        cost=(use["input_tokens"]["known_sum"]*input_rate+use["output_tokens"]["known_sum"]*output_rate)/1e6
    return {"outcomes":dict(Counter(r["outcome"] for r in rows.values())),"scores":scores,"claim_status_counts":dict(labels),
       "supported_claim_ratio":labels["supported"]/n if n else None,"unsupported_claim_ratio":labels["unsupported"]/n if n else None,
       "contradiction_rate":labels["contradicted"]/n if n else None,"uncertain_count":sum(r["judgment"]["uncertain"] for r in passed),
       "tokens":use,"requests_reserved":sum(r.get("requests",0) for r in rows.values()),"estimated_usd":cost,
       "wall_ms":distribution([r["wall_ms"] for r in rows.values() if "wall_ms" in r])}
