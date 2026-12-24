# Batch 5X.3 — Evidence delta and graph navigation

Status: local production build, TypeScript and four fictional browser fixture
suites passed. WSL build and live retrieval comparison acceptance pending.
Baseline: user remote main ef4ebd2.

## Paired retrieval snapshots

From Intelligence canvas, run a query, pin the completed result as baseline A,
then run the same question and filters again with a different strategy. A
successful matching-scope run is current B and opens Compare. Users may inspect
the graph or ranking list independently. Clearing or replacing the baseline
requires an explicit action.

- The requested query, department, document format, strategy and Top K are
  captured when the request starts (not inferred from subsequent form edits).
- Comparison requires an exact matching trimmed query, department and format.
  Top K may differ, but the panel flags it. Different strategies are not required
  (repeat runs can be inspected). Restore scope copies the baseline question,
  filters and Top K into the form, leaving the selected strategy intact.
- Passage identity is the tuple (document_id, version, chunk_id). Retained,
  added and removed counts describe selected evidence sets. Evidence order is
  displayed for both runs, not a cross-method normalized relevance score.
- Evidence overlap is the intersection divided by the union, rounded to a
  percentage; empty union is not assigned a numeric score.
- Changes shows additions, removals, evidence-order changes and changed
  returned excerpts. Source excerpts and provenance are inspected separately
  for each snapshot. Not selected does not imply not retrieved.
- Model names, candidate counts, backend timing, browser latency and context
  usage come from the completed responses and captured request duration.

## Navigation and privacy

Graph stage jumps scroll the internal board, including the semantic branch
below a long lexical list. Rank-path buttons jump to matching passage nodes.
Visible noncompact nodes show source locators in addition to title and score.
The existing graph, isolate/compact mode and ranking list remain available.

All retrieval uses the existing authenticated /search/context API. There are
no server changes, extra dependencies, answer generation, hosted LLM calls or
automatic requests. Baseline lives only in the mounted workspace component;
not persisted in storage or exported. Failed run results are cleared; a
temporary error preserves the last successful baseline, whereas 401/403 clears
it. Existing session/tenant controls remain in force. Snapshots reflect access
at the time of retrieval, not continuously revalidated permissions.

Comparison is descriptive, not a controlled benchmark or a causal explanation.
Retrieval data may change between requests and single-run latency is not a
benchmark. No claims about correctness, faithfulness or improved retrieval
quality follow from overlap alone.

## Verified local checks

- Next.js optimized production build and TypeScript.
- Paired browser fixture: same filename with changed version, shared passage
  with changed evidence order and excerpt, added/removed identity, overlap,
  filter, scope guard, Top K warning, error and authorization handling,
  empty evidence, stage navigation, themes, responsive layout.
- Existing retrieval canvas, command center, and shell browser regression
  fixtures passed. All API data was fictional and intercepted in tests.

Live WSL acceptance: run scripts/batch5x3.sh, pin BM25 retrieval for a
supplier-security-audit question, switch to hybrid + reranker, rerun,
inspect Compare, change filter or scope, check the graph stage jump.
No model quota is needed. Do not mark Batch 4, full Batch 5 or deployment
complete. Preserve the pinned 4B.4B partial RAGAS checkpoint.


## Live acceptance — 2026-12-25

- Hybrid + reranker baseline compared against BM25.
- Five evidence passages selected by each strategy.
- Three retained, two added and two removed.
- Jaccard evidence overlap: 3/7 (42.86%).
- Hybrid backend latency: 588.4 ms.
- BM25 backend latency: 72.1 ms.
- Passage rank changes and side-by-side excerpts verified.
- Single-execution observations, not aggregate benchmarks.
- No hosted generation required.

Remaining frontend work and Batch 4 evaluation remain open.
