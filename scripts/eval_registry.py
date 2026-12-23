"""Frozen synthetic dataset catalog; historical source files remain unchanged."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/"evaluation"

def load_registry(root=DIR):
    catalog=json.loads((root/"registry.json").read_text())
    entries={}
    for meta in catalog["datasets"]:
        path=root/meta["path"]
        if path.parent != root or meta["id"] in entries:
            raise ValueError("Invalid registry entry")
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=meta["sha256"]:
            raise ValueError("Frozen checksum mismatch: "+meta["id"])
        data=json.loads(raw)
        cases=data["cases"]
        if (data["version"]!=meta["id"] or len(cases)!=meta["count"]
                or dict(Counter(c["split"] for c in cases))!=meta["splits"]
                or len({c["id"] for c in cases})!=len(cases)):
            raise ValueError("Dataset metadata mismatch")
        if meta["adapter"] in ("enterprise","chunking"):
            validate_enterprise(data)
        if meta["adapter"]=="grounding":
            validate_grounding(data)
        entries[meta["id"]]=(meta,data)
    return entries

def validate_enterprise(data):
    seen=set()
    for c in data["cases"]:
        q=" ".join(c["query"].casefold().split())
        if q in seen:
            raise ValueError("Duplicate question")
        seen.add(q)
        for key in ("dataset_version","optional_evidence","expected_numeric_values","numeric_tolerance","conversation_history","expected_tool_calls","category","difficulty","expected_answer","accepted_variations","expected_abstention","authorization","workflow","rubric","review_status","adapter"):
            if key not in c: raise ValueError("Missing "+key)
        if c["dataset_version"]!=data["version"]: raise ValueError("Case version mismatch")
        for ref in c["relevant"]:
            doc=data["documents"][ref["document"]]
            locator=re.fullmatch(r"Text block ([1-9][0-9]*)",ref.get("locator",""))
            blocks=doc["text"].split("\n\n")
            n=int(locator[1]) if locator else 0
            if not 1<=n<=len(blocks) or doc["split"]!=c["split"] or doc["version"]!=ref["version"] or ref["contains"] not in blocks[n-1] or doc["visibility"]!="organization":
                raise ValueError("Invalid required evidence: "+c["id"])
        if c.get("scope"):
            doc=data["documents"][c["scope"]]
            if doc["split"]!=c["split"] or (c["authorization"]=="denied")!=(doc["visibility"]=="private"):
                raise ValueError("Invalid scope")
        if c["adapter"]=="routing" and not all(c.get(k) for k in ("expected_intent","expected_tool")):
            raise ValueError("Missing routing truth")
        if c["adapter"]=="retrieval" and not c["relevant"] and not c["expected_abstention"]:
            raise ValueError("Missing retrieval truth")

def validate_grounding(data):
    for c in data["cases"]:
        if c["kind"] not in {"answer","abstain","denied","conflict","consent"}:raise ValueError("Invalid grounding case kind")
        if c.get("scope"):
            d=data["documents"][c["scope"]]
            if d["split"]!=c["split"] or (d["visibility"]=="private")!=(c["kind"]=="denied"):
                raise ValueError("Grounding scope mismatch")
        for r in c["relevant"]:
            d=data["documents"][r["document"]]
            if d["split"]!=c["split"] or d["visibility"]!="organization" or r["version"]!=d["version"] or r["locator"]!="Text block 1" or r["contains"] not in d["text"].split("\n\n")[0]:
                raise ValueError("Grounding reference mismatch")
        if (c["kind"] in {"answer","conflict"})!=bool(c["facts"]):
            raise ValueError("Missing or unexpected fact rubric")
        for f in c["facts"]:
            if not 0<=f["reference"]<len(c["relevant"]) or not f["groups"] or any(not g or not all(isinstance(p,str) and p.strip() for p in g) for g in f["groups"]):
                raise ValueError("Invalid fact rubric")

if __name__=="__main__":
    for meta,_ in load_registry().values():
        print(meta["id"],meta["count"],meta["splits"],meta["sha256"])
