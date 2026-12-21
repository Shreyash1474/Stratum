"""Pure query expansion, RRF aggregation support and heuristic evidence coverage."""
import re
from app.ranking import tokenize,rrf
from app.query_intelligence import ID,normalize

STOP=set("a an the in on of to and or for is are was were what which how does do did compare show tell me about with from by as at please find locate information document documents evidence across between this that it its be has have had would could should can".split())
ALIASES=(
    (r"\bsuppliers?\b","vendor"),(r"\bvendors?\b","supplier"),
    (r"\blate delivery\b","missed delivery deadline"),(r"\bdeliver on time\b","delivery schedule"),
    (r"\bpenalties?\b","remedies"),(r"\bexpenditure\b","expenses"),
    (r"\bexpenses?\b","expenditure"),(r"\brevenue\b","sales"),
    (r"\bturnover\b","revenue"),(r"\bremote work\b","work from home"),
    (r"\bwork from home\b","remote work"),(r"\bannual leave\b","vacation"),
    (r"\bvacation\b","annual leave"),(r"\boperating profit\b","operating income"),
    (r"\bpayment terms\b","payment deadline"),(r"\bsecurity audits?\b","security assessments"),
)
INFLECTIONS={"contracts":"contract","agreements":"agreement","audits":"audit",
             "requires":"require","required":"require","requiring":"require","requirements":"require","requirement":"require",
             "suppliers":"supplier","vendors":"vendor","policies":"policy"}

def terms(q):
    return {INFLECTIONS.get(t,t) for t in tokenize(q) if t not in STOP and len(t)>1}

def role_matches(row,role):
    # Explicit source heading, not a mere mention of a contract/policy.
    if not role:return True
    pattern=r"^\s*"+role+r"\s+(?:title|id|identifier|code)\s*:"
    return any(re.match(pattern,line,re.I) for line in row["content"].splitlines())

def variants(query,max_variants=3):
    q=normalize(query);out=[];seen={q.casefold()}
    def add(v):
        v=normalize(v)
        # Exact identifiers/currencies/periods are never discarded by expansion.
        if v and len(v)<=1000 and v.casefold() not in seen and all(x in v for x in ID.findall(q)):
            out.append(v);seen.add(v.casefold())
    for regex,replacement in ALIASES:
        v=re.sub(regex,replacement,q,flags=re.I)
        add(v)
        if len(out)>=max_variants:break
    # Keyword variant only when token removal leaves the original exact IDs intact.
    if len(out)<max_variants:
        add(" ".join(w for w in q.split() if w.casefold().strip("?.,") not in STOP))
    return out[:max_variants]

def lexical_signal(query,content,title=""):
    # This is an intentionally conservative diagnostic, not an entailment score.
    # Exact identifiers and explicit numbers must be present if requested.
    hay=normalize(content+" "+title).casefold()
    wanted=terms(query)
    if not wanted:return 0.
    identifiers=ID.findall(query)
    if any(i.casefold() not in hay for i in identifiers):return 0.
    numeric=set(re.findall(r"\b(?:q[1-4]|fy\d{2,4}|\d{4})\b",query.casefold()))
    if any(n not in terms(hay) for n in numeric):return 0.
    original=len(wanted & terms(hay))/len(wanted)
    # Alternative vocabulary can improve semantic coverage, but never remove
    # required exact anchors.
    alternatives=[terms(v) for v in variants(query,2)]
    score=max([original]+[len(a & terms(hay))/len(a) for a in alternatives if a])
    return min(1.,score)

def relevant_compound_rows(rows,questions,roles):
    """Never fill a structured compound context with unrelated candidate rows.

    This is relevance minimization, independent of sensitive-data detection:
    a relevant passage containing sensitive information must still reach the
    normal privacy gate and block hosted generation.
    """
    if roles is None:return list(rows)
    return [r for r in rows if any(role_matches(r,role) and
        lexical_signal(q,r["content"],r.get("title",""))>=.45
        for q,role in zip(questions,roles))]

def coverage(questions,rows,roles=None):
    rows=list(rows)
    report=[]
    for i,q in enumerate(questions):
        matches=[]
        for r in rows:
            if roles and not role_matches(r,roles[i]):continue
            s=lexical_signal(q,r["content"],r.get("title",""))
            if s>=.45:matches.append((str(r.get("vector_id",r.get("chunk_id"))),s))
        report.append({"group":i,"query":q,"covered":bool(matches),"best_signal":max((s for _,s in matches),default=0.),
                       "supporting_ids":[key for key,_ in matches]})
    n=sum(x["covered"] for x in report)
    return {"status":"sufficient" if n==len(report) and n else "partial" if n else "irrelevant" if rows else "missing",
            "covered_groups":n,"total_groups":len(report),"groups":report,"method":"lexical-anchor heuristic; not semantic entailment"}

def mmr_order(rows,questions,diversity=.25,roles=None):
    """Coverage-first MMR over token Jaccard; rank relevance in [0,1]."""
    remaining=list(rows);selected=[];n=max(1,len(rows))
    order={str(r["vector_id"]):i for i,r in enumerate(rows)}
    words={str(r["vector_id"]):terms(r["content"]) for r in rows}
    def choose(r):
        remaining.remove(r);selected.append(r)
    for i,q in enumerate(questions):
        def matches(r):
            return (not roles or role_matches(r,roles[i])) and lexical_signal(q,r["content"],r.get("title",""))>=.45
        if any(matches(r) for r in selected):continue
        possible=[r for r in remaining if matches(r)]
        if possible:choose(possible[0])
    while remaining:
        def score(r):
            key=str(r["vector_id"]);x=words[key]
            redundancy=max((len(x&words[str(s["vector_id"])])/max(1,len(x|words[str(s["vector_id"])])) for s in selected),default=0)
            return (1-diversity)*(1-order[key]/n)-diversity*redundancy
        choose(max(remaining,key=score))
    return selected

def linked_policy_ids(row):
    """Extract only explicitly referenced policy IDs, not inferred relationships."""
    links=[]
    for line in row["content"].splitlines():
        if not re.search(r"\b(?:references?|subject to|governed by|comply with|according to|follow|as required by)\b",line,re.I):continue
        links.extend(i for i in ID.findall(line) if re.search(r"(?:^|[-_/])POL(?:ICY)?[-_/]",i,re.I))
    return list(dict.fromkeys(links))

def conflicts(rows):
    """Potential numeric disagreements of identically labeled fields in distinct sources."""
    fields={}
    for row in rows:
        for line in row["content"].splitlines():
            m=re.fullmatch(r"\s*([A-Za-z][A-Za-z0-9 ()%/.-]{2,80})\s*:\s*([+-]?\d[\d,]*(?:\.\d+)?)\s*(INR|USD|EUR|GBP|%|days|units)?\s*",line.strip(),re.I)
            if not m:continue
            key=(normalize(m[1]).casefold(),(m[3] or "").casefold())
            fields.setdefault(key,[]).append((str(row["document_id"]),m[2].replace(",",""),str(row["vector_id"])))
    out=[]
    for (label,unit),values in fields.items():
        if len({x[0] for x in values})>1 and len({x[1] for x in values})>1:
            out.append({"label":label,"unit":unit,"source_ids":list(dict.fromkeys(x[2] for x in values)),
                        "note":"Potential difference; verify time period, units and authority."})
    return out[:10]
