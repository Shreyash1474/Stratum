"""Pure evidence prioritization and budget constraints."""
import re
from app.ranking import tokenize

def near_duplicate(a,b):
    # Compare only within the same version; preserve independent source documents
    # and overlapping numeric records with different values or units.
    if a["document_id"]!=b["document_id"]:return False
    x,y=a["content"],b["content"]
    if x==y:return True
    if (a.get("expanded") or b.get("expanded")) and (x in y or y in x):return True
    if any(s.get("table") for item in (a,b) for s in item["provenance"]["sources"]):return False
    units={"inr","usd","eur","gbp","lakhs","lakh","crore","million","billion","percent","kg","km","litres","days","hours"}
    if (set(tokenize(x))&units)!=(set(tokenize(y))&units):return False
    if [c for c in x if c in "$₹€£%"]!=[c for c in y if c in "$₹€£%"]:return False
    if re.findall(r"\d+(?:[.,]\d+)*",x)!=re.findall(r"\d+(?:[.,]\d+)*",y):return False
    wx,wy=set(tokenize(x)),set(tokenize(y))
    return bool(wx and wy and len(wx&wy)/len(wx|wy)>=.9)

def select_evidence(options,budget,limit,max_per_document):
    """Options in score order: (preferred parent/child, fallback child), pre-counted."""
    selected=[];skipped=[];used=0;counts={}
    for preferred,fallback in options:
        if len(selected)>=limit:
            skipped.append({"chunk_id":preferred["chunk_id"],"reason":"evidence_limit"});continue
        doc=str(preferred["document_id"])
        if counts.get(doc,0)>=max_per_document:
            skipped.append({"chunk_id":preferred["chunk_id"],"reason":"source_diversity_limit"});continue
        chosen=None
        reasons=[]
        for item in (preferred,fallback) if fallback is not None else (preferred,):
            if any(near_duplicate(item,old) for old in selected):
                reasons.append("duplicate");continue
            if item["context_tokens"]>budget-used:
                reasons.append("token_budget");continue
            chosen=item;break
        if chosen is None:
            skipped.append({"chunk_id":preferred["chunk_id"],"reason":"/".join(dict.fromkeys(reasons))});continue
        if preferred["expanded"] and not chosen["expanded"]:
            skipped.append({"chunk_id":preferred["chunk_id"],"reason":"parent_expansion_skipped"})
        used+=chosen["context_tokens"];counts[doc]=counts.get(doc,0)+1
        selected.append({**chosen,"evidence_order":len(selected)+1})
    return selected,used,skipped
