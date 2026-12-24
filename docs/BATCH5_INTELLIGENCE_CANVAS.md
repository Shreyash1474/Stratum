# Batch 5X.2 — Intelligence canvas

Status: local production build, TypeScript and fictional browser fixtures passed;
WSL installation and live visual acceptance pending.

## Interaction

The former retrieval studio is now the Intelligence canvas, also reachable from
the overview's Investigate knowledge action. Submit a business question using
the existing authenticated POST /search/context endpoint. Strategy, department,
format and top K remain configurable.

- Inspect lexical and semantic candidate lanes, ranked retrieval/fusion,
  cross-encoder reranking and evidence selection as a connected canvas.
- Connections match document ID, version and chunk ID, not title or rank.
- Click a candidate to highlight its path, compare ranks and inspect the
  returned source excerpt and locator. Isolate a selected path or compact nodes.
- The previous ranking list remains available for detailed inspection.
- Display backend-reported timing, browser request wall time, model identities,
  context budget and omissions. Scores are method-specific, not probabilities.
- Empty/skipped stages, errors and no-candidate responses are explicit.
- Stop waiting cancels the client wait, not necessarily server computation.

## Boundaries

The canvas is a completed retrieval snapshot, not a streaming stage trace.
The idle architectural illustration is not a live graph. Connections represent
matching identities, not inferred semantic relationships or causal explanations.
No fabricated ranking scores, telemetry or document links are introduced.
Candidate and rerank limits remain 20 and 16, with user-selectable top K.
No hosted generation requests, new backend endpoints, model downloads, packages,
or changes to access controls are needed. This work does not generate an answer,
implement a knowledge graph, or complete the deferred Batch 4 benchmarks.

## Verification

Local Next.js production build and TypeScript passed.
Fictional browser fixtures checked stage links, chosen rank paths, excerpt
inspection, path isolation, compact/list modes, skipped stages, empty results,
HTTP failures, theme and responsive layout. Earlier shell and command center
fixture suites also passed. Fixture values are not real benchmark results.

On WSL apply this patch after 5B.1 and 5X.1, then run scripts/batch5x2.sh.
Open Intelligence canvas, use an authorized existing document question, select
a candidate, inspect its path and compare with Ranking list. Review screenshots
before committing the combined frontend changes.


## WSL live checkpoint — 2026-12-24

- Docker frontend build passed.
- HTTP 200 and TypeScript passed.
- Live supplier security audit retrieval inspected.
- Backend latency: 3954.7 ms.
- Browser request latency: 4069.6 ms.
- Evidence tokens: 1422 / 2048.
- Matching stage links: 45.
- Selected evidence passages: 5.
- Selected CSV passage moved from BM25 rank 4
  to reranking rank 16 and was not selected.

These are single-execution observations, not
aggregate benchmark results. Full frontend
acceptance remains pending.
