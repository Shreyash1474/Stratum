"""Fictional response adapter for browser tests; never used by production."""
from collections import Counter
def fixture_library(docs,q):
    def value(k,default=""):return q.get(k,[default])[0]
    def stage(d):
        if "failed" in [d["status"],d["chunk_status"],d["index_status"]]:return "failed"
        if d["status"]!="ready":return "ingestion"
        if d["chunk_status"]!="ready":return "chunking"
        if d["index_status"]!="ready":return "indexing"
        return "ready"
    counts=Counter(map(stage,docs))
    summary={"total":len(docs),**{k:counts[k] for k in ("ready","failed","ingestion","chunking","indexing")},
             "chunk_count":sum(d["chunk_count"] for d in docs),"index_count":sum(d["index_count"] for d in docs),
             "department":dict(Counter(d["department"] for d in docs)),"format":dict(Counter(d["format"] for d in docs))}
    filtered=[d for d in docs if value("q").lower() in d["filename"].lower()
              and all(not value(k) or str(d.get(field))==value(k) for k,field in [("format","format"),("department","department"),("scope","visibility"),("version","version")])
              and (value("stage","all")=="all" or stage(d)==value("stage") or (value("stage")=="in_progress" and stage(d) not in ("ready","failed")))
              and (not value("category") or (d.get("effective_category") or "unclassified")==value("category"))
              and (not value("uploaded_from") or d.get("created_at","")[:10]>=value("uploaded_from"))]
    order=value("sort","recent")
    if order=="name":filtered.sort(key=lambda d:(d["filename"].lower(),d["id"]))
    elif order=="size":filtered.sort(key=lambda d:-d.get("size_bytes",0))
    elif order=="version":filtered.sort(key=lambda d:-d["version"])
    elif order=="oldest":filtered.sort(key=lambda d:d.get("created_at",""))
    offset=int(value("offset",0));limit=int(value("limit",10))
    return {"items":filtered[offset:offset+limit],"total":len(filtered),"summary":summary}
