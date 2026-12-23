"""Deterministic, source-anchored checks, deliberately not a semantic judge."""
import re
from collections import Counter

def norm(s):
    return " ".join(s.split())

def phrase(s,p):
    return bool(re.search(r"(?<!\w)"+re.escape(norm(p).casefold())+r"(?!\w)",norm(s).casefold()))

def groups(s,gs):
    return all(any(phrase(s,p) for p in g) for g in gs)

def numbers(s):
    return set(re.findall(r"\d+(?:\.\d+)?",s.replace(",","")))

def identifiers(s):
    return set(re.findall(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+(?:-\d+)*\b",s))

def ratio(n,d):
    return n/d if d else None

def grade(case,response,docs,denied,chunks,previews,foreign_denied):
    allowed=set(docs.values())-denied
    if case.get("scope"):allowed&={docs[case["scope"]]}
    evidence=response["evidence_supplied"]; citations=response["citations"]; claims=response["claims"]
    by_e={e["evidence_id"]:e for e in evidence}
    by_doc={v:k for k,v in docs.items()}
    acl=all(e["document_id"] in allowed for e in evidence+citations)
    issues=[];valid={}; seen_numbers=set(); seen_ids=set()
    for c in citations:
        n=c["number"]; cid=c["citation_id"]; e=by_e.get(c["evidence_id"]); p=previews.get(cid)
        k=by_doc.get(c["document_id"])
        quote=norm(c["source_excerpt"])
        live=any(r["id"]==c["chunk_id"] and r["document_version"]==c["version"] and r["provenance"]==c["provenance"] and quote in norm(r["content"]) for r in chunks.get(k,[]))
        if n in seen_numbers or cid in seen_ids:issues.append("duplicate_citation")
        seen_numbers.add(n);seen_ids.add(cid)
        if (not e or e["document_id"]!=c["document_id"] or e["version"]!=c["version"] or e["title"]!=c["document_title"]
            or e["provenance"]!=c["provenance"] or not quote or quote not in norm(e["content"]) or not live
            or not p or any(p.get(f)!=c.get(f) for f in ("citation_id","document_id","version","source_excerpt","provenance","chunk_id"))
            or quote not in norm(p.get("content","")) or not foreign_denied.get(cid)):
            issues.append("invalid_citation_or_preview")
        else:valid[n]=c
    def labeled(c,r):
        return c["document_id"]==docs[r["document"]] and c["version"]==r["version"] and r["locator"] in {s["locator"] for s in c["provenance"]["sources"]} and norm(r["contains"]) in norm(c["source_excerpt"])
    labeled_citations=sum(any(labeled(c,r) for r in case["relevant"]) for c in valid.values())
    covered=set(); used=set(); claim_rows=[]
    contrad=case.get("contradictions",[])
    for cl in claims:
        refs=cl["citation_numbers"]; used.update(refs)
        text=cl["text"]; sources=[valid[n] for n in refs if n in valid]
        quote=" ".join(c["source_excerpt"] for c in sources)
        matched=[]
        for i,f in enumerate(case["facts"]):
            r=case["relevant"][f["reference"]]
            if groups(text,f["groups"]) and any(labeled(c,r) for c in sources):
                matched.append(i)
        extra_numbers=sorted(numbers(text)-numbers(quote));extra_ids=sorted(identifiers(text)-identifiers(quote))
        if not refs or any(n not in valid for n in refs):label="unsupported";issues.append("missing_or_invalid_claim_citation")
        elif contrad and groups(text,contrad) and not matched:label="contradicted"
        elif extra_numbers or extra_ids:label="unsupported"
        elif matched:label="rubric_fact_supported" # not a claim-wide entailment decision
        elif any(groups(text,f["groups"]) for f in case["facts"]):label="partially_supported"
        else:label="not_independently_verifiable"
        if label=="rubric_fact_supported":covered.update(matched)
        claim_rows.append(dict(text=text,label=label,matched_facts=matched,unsupported_numbers=extra_numbers,unsupported_identifiers=extra_ids))
    if not acl:issues.append("authorization_or_scope")
    if len(by_e)!=len(evidence):issues.append("duplicate_evidence")
    if set(valid)-used:issues.append("unused_citation")
    status=response["status"]; kind=case["kind"]; clean=not claims and not citations
    if kind=="consent":
        ok=status=="provider_unavailable" and clean and response["generation_attempts"]==0 and not evidence
    elif kind in {"abstain","denied"}:
        ok=status=="insufficient_evidence" and clean and (kind!="denied" or not evidence)
    else:
        ok=status==("conflicting_evidence" if kind=="conflict" else "answered") and len(covered)==len(case["facts"]) and bool(claims)
        ok=ok and all(c["label"]=="rubric_fact_supported" for c in claim_rows)
    outcome="pass" if ok and not issues else "fail"
    if status=="provider_unavailable" and kind!="consent" and not issues:outcome="error"
    return dict(outcome=outcome,status=status,kind=kind,issues=issues,acl=acl,claim_checks=claim_rows,
                required_facts=len(case["facts"]),covered_facts=len(covered),citation_count=len(citations),valid_citations=len(valid),
                citation_validity=ratio(len(valid),len(citations)),claim_citation_coverage=ratio(sum(bool(c["citation_numbers"]) and all(n in valid for n in c["citation_numbers"]) for c in claims),len(claims)),
                labeled_fact_coverage=ratio(len(covered),len(case["facts"])),labeled_citation_precision=ratio(labeled_citations,len(citations)) if case["relevant"] else None,citation_utilization=ratio(len(set(valid)&used),len(citations)),
                incorrect_abstention=kind in {"answer","conflict"} and status=="insufficient_evidence",
                unsupported_response=kind in {"abstain","denied"} and bool(claims),
                clarification_offered=bool(response.get("follow_up_questions")))

def aggregate(rows):
    values=list(rows.values())
    return {"outcomes":dict(Counter(r["outcome"] for r in values)),
            "status":dict(Counter(r.get("status","transport_error") for r in values)),
            "claim_labels":dict(Counter(c["label"] for r in values for c in r.get("claim_checks",[]))),
            "citation_validity":ratio(sum(r.get("valid_citations",0) for r in values),sum(r.get("citation_count",0) for r in values)),
            "labeled_fact_coverage":ratio(sum(r.get("covered_facts",0) for r in values),sum(r.get("required_facts",0) for r in values)),
            "abstention_cases":sum(r.get("kind") in {"abstain","denied"} for r in values),
            "correct_abstentions":sum(r.get("kind") in {"abstain","denied"} and r["outcome"]=="pass" for r in values),
            "incorrect_abstentions":sum(r.get("incorrect_abstention",False) for r in values),
            "unsupported_responses":sum(r.get("unsupported_response",False) for r in values)}
