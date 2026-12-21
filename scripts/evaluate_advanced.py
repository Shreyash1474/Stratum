"""Paired, live, fictional-document benchmark. No hosted calls unless requested."""
import argparse
import hashlib
import json
import secrets
import statistics
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import smoke
from smoke import Client
from evaluate_retrieval import percentile, memory_snapshot

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "evaluation/advanced_questions.json"
MODES = ("baseline", "multi_query", "adaptive", "corrective")
smoke.BASE = "http://127.0.0.1:37880/api/v1"


def normalize(s):
    return " ".join(s.casefold().split())


def validate(data):
    cases = data["cases"]
    assert 30 <= len(cases) <= 50
    assert len({c["id"] for c in cases}) == len(cases)
    assert {c["split"] for c in cases} == {"development", "held_out"}
    for c in cases:
        assert bool(c["relevant"]) == (c["kind"] in {"factual", "compound"})
        for ref in c["relevant"]:
            assert ref["document"] not in {"private", "foreign", "noise"}
            assert normalize(ref["contains"]) in normalize(data["documents"][ref["document"]]), ref
        if c["kind"] == "compound":
            assert len(c["subquestions"]) == 2
        if c.get("scope"):
            assert c["scope"] in data["documents"]


def metrics(r, refs, doc_ids, k=5):
    # Document-level ranking, not chunk-level precision. Evidence text is scored
    # separately against each reviewed substring, including multiple facts in one doc.
    ranked = list(dict.fromkeys(str(e["document_id"]) for e in r["evidence"]))[:k]
    expected = {doc_ids[ref["document"]] for ref in refs}
    hits = set(ranked) & expected
    covered = sum(any(str(e["document_id"]) == doc_ids[ref["document"]]
                      and normalize(ref["contains"]) in normalize(e["content"])
                      for e in r["evidence"]) for ref in refs)
    return {"precision_at_5": len(hits)/k, "recall_at_5": len(hits)/len(expected),
            "mrr_at_5": next((1/i for i, d in enumerate(ranked, 1) if d in expected), 0),
            "labeled_evidence_coverage": covered/len(refs)}


def summarize(rows):
    result = []
    for split in ("development", "held_out"):
        # Decomposition/multi-hop have a distinct applicable cohort; compare
        # baseline and other workflows on exactly that same cohort too.
        for cohort in ("all_positive", "compound", "linked_pair"):
            for mode in (*MODES, "decomposition", "multi_hop"):
                subset = [r for r in rows if r["split"] == split and r["mode"] == mode
                          and "recall_at_5" in r and
                          (cohort == "all_positive" or r["kind"] == "compound")
                          and (cohort != "linked_pair" or r["id"] in {"A27", "A28"})]
                if not subset or (cohort == "all_positive" and mode in {"decomposition", "multi_hop"}) or (cohort == "compound" and mode == "multi_hop"):
                    continue
                fields = ("precision_at_5", "recall_at_5", "mrr_at_5", "labeled_evidence_coverage",
                          "context_tokens", "corrections", "latency_ms", "wall_ms")
                result.append({"split": split, "cohort": cohort, "mode": mode, "n": len(subset),
                               **{f: statistics.mean(r[f] for r in subset) for f in fields},
                               "p50_ms": percentile([r["latency_ms"] for r in subset], .5),
                               "p95_ms": percentile([r["latency_ms"] for r in subset], .95)})
    return result


def ids(r):
    rows = [x for k in ("results", "lexical_results", "dense_results", "reranked_results", "evidence") for x in r[k]]
    rows.extend(x for b in r["advanced_trace"]["branches"] for x in b["ranking"])
    return {str(x["document_id"]) for x in rows}


def routing(member):
    cases = [
        ("What was Q3 revenue in INR?", "factual", "none"),
        ("Find CON-2026-001", "identifier", "none"),
        ("Calculate profit margin", "financial_calculation", "financial"),
        ("Sum the spreadsheet rows", "spreadsheet_aggregation", "spreadsheet"),
        ("Analyze the vendor contract clauses", "contract_analysis", "contract"),
        ("Assess policy compliance", "policy_compliance", "policy"),
        ("Classify this document", "classification", "classification"),
        ("Extract named entities", "entity_extraction", "entities"),
        ("Find anomalous transactions", "anomaly", "anomaly"),
        ("Execute shell command", "unsupported", "none"),
    ]
    rows = []
    for i, (q, intent, tool) in enumerate(cases, 1):
        start = time.perf_counter()
        r = member.request("/intelligence/inspect", "POST", {"query": q, "use_model": False})
        rows.append({"id": i, "expected_intent": intent, "actual_intent": r["intent"],
                     "expected_tool_family": tool, "actual_tool_family": r["tool"],
                     "intent_correct": r["intent"] == intent, "family_correct": r["tool"] == tool,
                     "wall_ms": (time.perf_counter()-start)*1000})
    return rows


def main():
    from index_smoke import account, ready
    from batch1_finish_smoke import upload
    p = argparse.ArgumentParser()
    p.add_argument("--generation", action="store_true", help="Explicit opt-in: three fictional hosted answer checks")
    args = p.parse_args()
    data = json.loads(LABELS.read_text())
    validate(data)
    out = ROOT / "data/evaluation" / ("batch3-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6])
    out.mkdir(parents=True)
    report = {"dataset": data["version"], "dataset_sha256": hashlib.sha256(LABELS.read_bytes()).hexdigest(),
              "git": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()),
              "completed": False, "rows": [], "generation": [], "memory_before": memory_snapshot()}
    def save():
        report["summary"] = summarize(report["rows"])
        (out/"advanced.json").write_text(json.dumps(report, indent=2)+"\n")
    print("Evaluation output:", out, flush=True)
    owner, foreign_owner, member = account(), account(), Client()
    created, conversations, docs = [], [], {}
    try:
        email = f"batch3-{uuid4().hex}@example.com"
        invite = owner.request("/organizations/invitations", "POST", {"email": email}, 201)["token"]
        member.request("/auth/accept-invite", "POST", {"email": email, "password": secrets.token_urlsafe(24), "token": invite}, 201)
        model = member.request("/models")
        report["ml_registry"] = member.request("/ml/models")
        report["models"] = {k: {f: model[k].get(f) for f in ("model", "revision", "provider")} for k in ("embedding", "reranker", "generation")}
        save()
        for key, content in data["documents"].items():
            c = foreign_owner if key == "foreign" else owner
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp)/(key+".txt")
                file.write_text(content)
                did = upload(c, file, visibility="private" if key == "private" else "organization")["id"]
                docs[key] = did
                created.append((c, did))
                ready(c, did)
        denied = {docs["private"], docs["foreign"]}
        # Fixed settings, warm-up not counted. All retrieval runs are local-only.
        def search(case, mode):
            params = {"query": case["query"], "workflow": mode, "mode": "hybrid_rerank", "top_k": 5,
                      "candidate_k": 20, "rerank_k": 16, "context_budget": 1024, "allow_external": False}
            if case.get("scope"):
                params["document_id"] = docs[case["scope"]]
            if mode == "decomposition":
                params["subquestions"] = [{"query": q, "depends_on": []} for q in case["subquestions"]]
            start = time.perf_counter()
            r = member.request("/intelligence/retrieve", "POST", params, timeout=180)
            wall = (time.perf_counter()-start)*1000
            trace = r["advanced_trace"]
            assert not ids(r) & denied, "ACL violation"
            if case.get("scope"):
                assert ids(r) <= {docs[case["scope"]]}, "Scope violation"
            assert trace["branch_count"] <= 7 and len(trace["corrections"]) <= 2
            assert r["context_tokens"] <= r["context_budget"]
            if case["kind"] == "denied":
                assert not ids(r), "Denied scope returned evidence"
            return r, wall
        search(data["cases"][0], "baseline")
        for i, case in enumerate(data["cases"]):
            modes = list(MODES) if case["relevant"] else ["baseline", "corrective"]
            if case["kind"] == "compound":
                modes.append("decomposition")
            if case["id"] in {"A27", "A28"}:
                modes.append("multi_hop")
            # Rotate workflow order to mitigate order-dependent warm cache bias.
            shift = i % len(modes)
            for mode in modes[shift:]+modes[:shift]:
                r, wall = search(case, mode)
                t = r["advanced_trace"]
                row = {"id": case["id"], "split": case["split"], "kind": case["kind"], "mode": mode,
                       "latency_ms": r["timings_ms"]["total"], "wall_ms": wall,
                       "coverage_status": t["coverage"]["status"], "context_tokens": r["context_tokens"],
                       "corrections": len(t["corrections"]), "branches": t["branch_count"],
                       "relationship_incomplete": t["coverage"].get("relationship_incomplete"),
                       "verified_selected_links": sum(bool(l["verified"] and l["selected"]) for l in t["links"])}
                if case["relevant"]:
                    row.update(metrics(r, case["relevant"], docs))
                else:
                    row["coverage_not_sufficient"] = t["coverage"]["status"] != "sufficient"
                    row["empty_evidence"] = not r["evidence"]
                report["rows"].append(row)
                save()
            print(case["id"], case["kind"], [(r["mode"], round(r.get("recall_at_5", 0), 2), r["coverage_status"]) for r in report["rows"] if r["id"] == case["id"]], flush=True)
        report["routing"] = routing(member)
        print("Deterministic routing:", sum(r["intent_correct"] for r in report["routing"]), "/", len(report["routing"]),
              "tool-family:", sum(r["family_correct"] for r in report["routing"]), "/", len(report["routing"]), flush=True)
        save()
        if args.generation:
            config = member.request("/models/status")
            if not config["configured"]:
                raise RuntimeError("Generation not configured")
            owner.request("/organizations/generation-policy", "PUT", {"allowed": True})
            for case_id in ("A04", "A27", "A31"):
                case = next(c for c in data["cases"] if c["id"] == case_id)
                start = time.perf_counter()
                r = member.request("/chat", "POST", {"query": case["query"], "advanced_query": True,
                    "allow_external": True, "top_k": 5}, timeout=240)
                conversations.append(r["conversation_id"])
                citations = r["citations"]
                supplied = {e["document_id"] for e in r["evidence_supplied"]}
                assert not (supplied | {c["document_id"] for c in citations}) & denied
                for c in citations:
                    assert c["document_id"] in supplied
                    member.request(c["preview_url"].removeprefix("/api/v1"))
                expected = {docs[x["document"]] for x in case["relevant"]}
                # Exact reviewed fixture phrases are a conservative automated check,
                # not a semantic entailment judge; formatting can cause false negatives.
                answer = normalize(r["answer"]).replace(",", "")
                terms = {"A04": ["1000000"], "A27": ["annual", "audit", "encryption at rest"], "A31": []}[case_id]
                quality = (r["status"] in {"answered", "partially_answered"} and expected <= {c["document_id"] for c in citations}
                           and all(term in answer for term in terms)) if expected else (r["status"] == "insufficient_evidence" and not citations)
                report["generation"].append({"id": case_id, "status": r["status"], "answer": r["answer"],
                    "provider": r["provider"], "model": r["model"], "usage": r["usage"],
                    "citation_count": len(citations), "expected_sources_cited": expected <= {c["document_id"] for c in citations},
                    "rubric_pass": quality, "wall_ms": (time.perf_counter()-start)*1000})
                save()
                print("Hosted rubric", case_id, quality, r["status"], flush=True)
        report["completed"] = True
    finally:
        save()
        if args.generation:
            owner.request("/organizations/generation-policy", "PUT", {"allowed": False})
        for cid in set(conversations):
            member.request("/conversations/"+cid, "DELETE")
        for c, did in reversed(created):
            c.request("/documents/"+did, "DELETE")
        for c in (owner, foreign_owner, member):
            c.request("/auth/logout", "POST")
        report["memory_after"] = memory_snapshot()
        save()
    for row in report["summary"]:
        if row["split"] == "held_out":
            print(json.dumps(row), flush=True)
    print("GROUP 3F2 ADVANCED BENCHMARK COMPLETED (quality scores are measurements, not a pass threshold)", flush=True)
    print("Evaluation output:", out, flush=True)


if __name__ == "__main__":
    main()
