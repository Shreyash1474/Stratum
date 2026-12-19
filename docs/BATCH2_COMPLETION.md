# Stratum — Batch 2 Completion

Status: Verified

## Completed capabilities

- Structured and semantic chunking
- BGE-small embedding inference
- Qdrant vector indexing
- Okapi BM25 retrieval
- Semantic retrieval
- Reciprocal Rank Fusion
- Cross-encoder reranking
- Context construction
- Gemini grounded generation
- Validated citations and source previews
- Tenant-aware conversation management
- Knowledge assistant frontend
- Retrieval inspection studio
- Reproducible retrieval evaluation

## Benchmark

Dataset: meridian-sample-v1
49 cases, including 46 positive retrieval questions.

Hybrid with reranking, held-out K=5:
- Precision: 0.226
- Recall: 0.986
- Hit rate: 1.000
- MRR: 0.878
- nDCG: 0.910
- P50 latency: 226.0 ms
- P95 latency: 438.2 ms

See docs/evaluation/ for actual benchmark results.

## Known limitations

- Small synthetic evaluation corpus.
- Separate MiniLM embedding comparison deferred.
- Comprehensive semantic answer evaluation deferred.
- Prompt injection resistance is not a guarantee.
- No production security or scalability certification.

## Final frontend refinement backlog

- Text overflow and responsive metric cards.
- Remove unwanted horizontal scrolling.
- Reduce excessive spacing.
- Improve typography and visual hierarchy.
- Redesign chat and evidence panels.
- Improve retrieval pipeline visualizations.
- Automatic meaningful conversation titles.
- Mobile responsiveness.
- Light and dark themes.
- Distinctive enterprise visual identity.

These refinements are intentionally deferred until the
dedicated final frontend development phase.

## Next milestone

Batch 3 — Awaiting project requirements.
