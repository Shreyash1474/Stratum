# Group 3B — Advanced RAG

Status: local retrieval and hosted multi-hop generation acceptance passed.

## Interfaces

POST /api/v1/intelligence/retrieve uses the existing authenticated context
query fields (filters, top_k, candidate_k, rerank_k, context_budget).
Set workflow to baseline, adaptive, multi_query, decomposition, corrective,
multi_hop, or hyde. Decomposition accepts 2–4 standalone subquestions with
backward-only depends_on indices. Without these, an authorized model plan is
required. Existing /chat uses the appropriate workflow when advanced_query
is enabled; legacy chat and Batch 2 search endpoints remain unchanged.

- Multi-query: original plus up to three deterministic synonym/keyword
  variants, each independently retrieved. RRF merges branch rankings; true
  cross-encoder scores the bounded candidate pool against the original query.
- Decomposition: ordered bounded subqueries, separate rankings, aggregate
  coverage; dependencies do not authorize arbitrary generated queries.
- Adaptive/corrective: use candidate coverage to retry up to two distinct
  lexical/dense strategies with a bounded wider pool. Never weaken scope.
- Multi-hop: extract explicitly referenced policy IDs from actual source
  chunks, retrieve the corresponding policy definition, verify distinct
  source document and exact ID, and prioritize both in the final evidence.
  Maximum two linked hops beyond initial retrieval. Unsupported relationships
  remain partial/missing; this is not a general knowledge graph.
- Evidence: lexically anchored coverage, potential numeric conflict detection,
  optional advisory structured model assessment (model_assessment=true).
  No claim of semantic entailment. Irrelevant/missing supplied evidence
  prevents model generation; partial/conflicting evidence is flagged.
- Selection: coverage-first token-Jaccard MMR, existing source caps,
  duplicate detection, optional parent expansion and real token budget.
  Baseline keeps Batch 2 ordering. Traces include branch ranks, timing,
  corrections, coverage and selected verified links. Chat persists only
  summary counts and supplied authorized source references.
- HyDE: opt-in ADVANCED_HYDE_ENABLED=true, explicit provider consent;
  hypothetical text is embedded with document-mode encoder, never returned
  or used as evidence. Disabled by default; not part of default acceptance.

All retrievals use the original ACL, tenant, version and metadata scope.
Candidate and selected evidence scope is revalidated before returning;
hosted generation retains Batch 2 consent/private-document exclusion.

## Acceptance

Run bash scripts/batch3b.sh on the existing WSL stack. It builds only the
backend image and restarts backend/worker. The paired local run uses actual
BM25, Qdrant, ONNX embeddings, reranker and source chunks; compares baseline
with four advanced strategies on small labeled synthetic fixtures, reports
document-level Precision@5, Recall@5, MRR@5, latency, coverage and branch
count, saves comparison.json under ignored data/evaluation. It tests scope,
correction limits and linked evidence. It makes no claim that every advanced
strategy improves retrieval. The larger advanced held-out comparison is 3F.

Optional: python3 scripts/advanced_retrieval_smoke.py --generation-only
runs one actual hosted multi-hop chat with synthetic data, checks supplied
sources and citation previews. Requires at least four remaining provider
requests (planning and generation); bounded retry may need more. No quota
increase, no automatic external consent outside the isolated demo tenant.
The optional model assessment and HyDE paths need separate opt-in acceptance.

## Limitations

The deterministic lexical diagnostic is deliberately conservative; it
can misjudge paraphrases and does not prove answer support. Numeric
disagreement detection covers matching labels, not arbitrary semantics.
Linked retrieval is limited to explicit policy identifier relationships.
Correction operates on candidate coverage before final token selection;
the final selected coverage is independently reported. Advanced UI and
held-out evaluation are deferred to the integration/polish groups.
