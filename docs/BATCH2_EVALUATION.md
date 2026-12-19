# Batch 2F — RAG interface and initial evaluation

## Local acceptance

`bash scripts/batch2f.sh` rebuilds only the Stratum frontend, checks the
same-origin proxy and TypeScript, then benchmarks the already running backend.
Add `--generation` to opt into two additional real provider questions using
fictional data. Free-tier data may be used by the provider to improve its
products. Never use real confidential records in this demo.

The benchmark creates isolated temporary test accounts, uploads seven base
documents (one per department and format) plus the remote work policy version
family, indexes them, and cleans up documents/conversations at the end.
Account/audit rows remain for traceability. Actual benchmark artifacts
are written to ignored `data/evaluation/<run-id>/`: `run.json`,
`queries.csv`, `summary.csv`, `REPORT.md`. No results are pre-populated.
If hosted generation fails after retrieval, the retrieval report is still
saved. Inspect the report before running anything again.

## Dataset and metrics

49 authored cases in `evaluation/questions.json`, including 46 positive
questions (7 development, 39 held out), 3 negative/scope cases.
Source labels are metric/value/locator triples checked against real generated
documents and the indexed chunks. Relevance is binary at chunk level.
Only authorized labeled chunks form the denominator. Scope and unanswerable
cases are not mixed into positive retrieval metrics. Historical/latest
questions use explicit document scopes; other positive questions use the
same authorized corpus without document filters. The development and held-out
results are reported separately; no tuning on held-out results.

For each positive question, query all four modes through the same
`/search/context` endpoint (BM25, active dense model, RRF, RRF + cross-encoder).
Ranked chunks before evidence selection are scored, at K=1,3,5,10:

- Precision@K: relevant items returned in first K divided by K.
- Recall@K: relevant items returned in first K divided by all judged relevant chunks.
- Hit rate@K: whether at least one relevant chunk was returned.
- MRR@K: reciprocal of first relevant rank, zero if none.
- nDCG@K: sum of binary gains discounted by log2(rank+1), divided by ideal DCG.
- P50/P95: interpolated latency percentiles; total includes context construction.
- Reranking latency: actual backend stage time; includes model HTTP/batch overhead.

Results capture model IDs/revisions, observed chunk strategies, warmup time,
candidate limit, runtime, and scoped Docker memory snapshot. This is a small
synthetic benchmark, not a representative production benchmark. Report results
even when hybrid or reranking performs worse than a baseline.

Active BGE-small is the baseline used on the current resource-limited machine.
The optional dense MiniLM model is supported by the earlier inference adapter,
but comparing it requires a separate model/index configuration. Do not switch
the active model or rebuild the user's live indexes automatically. MiniLM
comparison and comprehensive semantic evaluation are deferred to a controlled
separate run. The initial benchmark runs are local files, not a tenant-facing
evaluation dashboard/API. Broader observability and evaluation UI are deferred.

## Browser verification

1. Open http://localhost:47880 and sign in to your demonstration workspace.
2. Upload the fictional `tenant-1/Finance/tenant-1-finance-01.pdf` from
   `datasets/generated/`, unless already indexed. Wait for ready chunk and
   vector counts. Inspect source sections and chunks.
3. Open Retrieval studio, enter "What was Q3 revenue in INR?", choose Hybrid +
   reranker, K=5. Inspect BM25, Semantic, RRF, Reranked and Evidence tabs and
   actual stage timing/model IDs. Try a department/format filter.
4. Open Knowledge assistant. For a fictional-data workspace only, an owner may
   enable hosted generation and explicitly consent for each request. Ask the
   same question. Expect a cited INR 1200000 answer when the appropriate
   document is the evidence; other indexed documents may create ambiguity.
   Click the citation and inspect the live authorized preview. See actual
   evidence supplied, generation tokens and timings.
5. Reopen conversation; verify answer and citation; test rename and copy.
   Cancel a new request if desired; a request can have already completed on
   the server, so reopen history before retrying. Validated SSE deltas are
   emitted after complete model-output validation, not raw provider tokens.
6. Disable external generation if no longer needed and sign out.
   Test UI is not the premium Batch 5 design; Markdown is a safe subset
   (paragraphs, bold, inline code, citation buttons) with no raw HTML.

No external provider secrets enter the browser bundle. Authorization remains
server-side, including citation previews and redacted history on reopening.
Previously displayed content cannot be undisplayed if access changes until
the user refreshes or reopens; never rely on client-side filtering.
