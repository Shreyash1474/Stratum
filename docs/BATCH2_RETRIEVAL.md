# Group 2C: lexical, dense and hybrid retrieval

## Architecture

POST /api/v1/search (authenticated) accepts query, mode (lexical, dense or hybrid),
top_k, candidate_k, BM25 k1/b, RRF k and positive branch weights. Default is hybrid;
reranking becomes available in Group 2D. The existing /search/dense remains compatible.
The response includes independent lexical and dense rankings, fused results with
component ranks/scores, source metadata, model identity and measured timings.

Okapi BM25 uses Unicode NFKC/casefold normalization and alphanumeric tokenization.
For each unique query term, IDF = ln(1 + (N-df+0.5)/(df+0.5)); score adds
IDF * tf * (k1+1) / (tf + k1*(1-b+b*dl/avgdl)). Defaults: k1=1.5, b=0.75.
Identifiers such as ZXQ-842 tokenize to zxq and 842, so rare identifier terms can
outweigh common business terms. There is no stemming, substring scoring, or
external lexical service.

For the local-scale corpus, the lexical index is an on-demand projection of
authorized, currently indexed child chunks in PostgreSQL. Every query computes its
own document frequencies and average length from that authorized corpus, so
private or cross-tenant text cannot influence scores. Upload, rechunk, deletion
and version changes automatically affect the next query, and there is no separate
lexical index to rebuild. This is exact BM25, but not a persistent inverted index.
It scans the authorized corpus; requests beyond 50,000 chunks or 20 million
characters fail closed and require narrower filters. A production-scale inverted
index is a future optimization, subject to measured need.

Dense retrieval uses the verified BGE-small model and Qdrant cosine/HNSW
collection. Hybrid retrieval fuses independent ranks by stable chunk ID using
weighted reciprocal rank fusion, sum(weight/(k+rank)), k=60 by default.
Ties are broken deterministically by IDs. Raw BM25 and cosine scores are never added.

## Authorization

Both branches use the same SQL scope: membership, tenant, ready parsing/chunking/
index state, current vector mappings, organization visibility or ownership/grant.
The existing Batch 1 ACL has no department-specific role rules: department is a
query filter, not a security boundary. Optional metadata filters include
department, format, document ID, version, inclusive UTC upload dates and model
collection. Explicit history/version requests still require document authorization.
Dense/hybrid requests only use the active model collection. Lexical-only may filter
by collection without invoking inference. Returned evidence and both independent
traces are reloaded from the current authorized generation-specific vector IDs
before fusion, rather than trusting stale candidates.

## Verification

Run bash scripts/batch2c.sh. Three focused mathematical tests precede a single
connected live workflow using a real demo finance PDF, private rare contract
identifier, unrelated shared guidance and an updated contract version. Inspect
actual rankings/timings, RRF arithmetic, ACL and historical filtering. This is
functional acceptance, not a statistically meaningful retrieval benchmark.
Group 2F will measure quality and latency over a larger labeled query set.
No UI changes in this group; ranking inspection is via API and acceptance output.
