# Batch 5D — Retrieval investigation and evidence allocation

Baseline: GitHub main 507b346. Original Group 5D is tracked as retrieval
visualization; this incremental reconciliation extends, rather than rebuilds,
the verified 5X.2 candidate flow and 5X.3 evidence delta.

## Capabilities

- Existing four strategies, candidate identity paths, passage inspection,
  ranking list, selected rank navigation and comparison remain available.
- Advanced settings expose existing authenticated POST /search/context fields:
  candidate_k, rerank_k, context_budget, max_per_document, expand_parents,
  include_history, created_after and created_before. Defaults are unchanged.
  Dates are inclusive UTC upload dates. Candidate limits must cover Top K;
  reranking uses the smaller of candidate and rerank limits. These controls
  are bounded subsets of the existing backend ranges, not new algorithms.
- The completed run retains its own settings, independent of edits to the
  next request. Baseline comparison requires matching question, department,
  format, version-history scope and dates. Changed tuning/Top K is labeled:
  it is not a strategy-only comparison. Timings remain single observations.
- Evidence allocation shows the actual backend count of serialized evidence
  tokens, remaining budget, reported tokenizer, selected passage/version
  counts and expanded parents. The meter is not an LLM context window.
- Recorded omission events are filterable by reason; combined duplicate/token
  reasons remain one event, and skipped parent expansion does not imply that
  its child was rejected. Missing/ambiguous chunk IDs remain unresolved.
- Exact document ID links from flow, ranking, comparison and resolved omission
  rows open the existing ACL-revalidated source inspector, including historical
  versions. No document data is copied to storage or sent to an LLM. Leaving
  the retrieval screen discards its in-memory snapshots and baseline, as before.

## Acceptance

- Local request, scope, budget and omission data unit tests.
- Existing evidence mapping and chat-stream unit tests.
- Local frontend production build / TypeScript.
- Fixture browser test added (scope/pool bounds, actual meter, omission reason
  filter, comparison guard, mobile/light theme and denied exact ID handoff).
  Local Chromium is unavailable; run browser fixtures on a capable environment.
- WSL Docker build, TypeScript, data tests and core visual acceptance passed.

## WSL visual check

Use a fictional authorized corpus. Intelligence canvas → enter
"Which supplier contracts require security audits?" → expand Retrieval settings
& scope → run with defaults. Pin baseline; then set Token budget to 512,
Per-document cap to 1, rerun the same query. Compare should show changed
settings and evidence delta; changes are not guaranteed for a small corpus.
On Canvas or Ranking list, scroll to Evidence allocation, inspect actual
tokens, select an available omission reason and open a source version.
Try Include historical versions or a date filter with a pinned baseline:
scope mismatch should be shown and Restore scope should restore those filters.
Verify invalid ranges/pool limits do not submit. Reset settings restores
existing defaults. Check light theme, narrow layout and previous functionality.

No changes to retrieval engine, database, models or hosted-generation policy.
Batch 5C successful live answer/citation flow and full regression remain open.
Batch 4 evaluation is still partial; Batch 6 is not started here.


## Live acceptance checkpoint — 2026-12-31

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- Existing citation and SSE data tests passed.
- Retrieval request, comparison, budget and omission tests passed.
- Live evidence allocation displayed 1422 of 2048 tokens.
- Five evidence passages and eleven recorded omission events observed.
- Constrained retrieval used 492 of 512 tokens.
- Two evidence passages retained and three removed.
- Evidence overlap was 40 percent.
- Token consumption decreased by 930 tokens (65.4 percent).
- Configuration difference warning visually confirmed.
- Authorized document source inspection observed.
- Backend latency observations: 3036.4 ms and 521.7 ms.
- Individual timings are not controlled performance benchmarks.
- Full automated browser regression remains pending.
- Historical and date scope browser acceptance remains pending.
