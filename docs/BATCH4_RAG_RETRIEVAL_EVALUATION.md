# Batch 4B.1 — paired retrieval quality and uncertainty

This checkpoint extends the 4A operator registry and persistent run/attempt
store without any backend image change or third-party packages. It does not
replace the historical Batch 2 or 3 metrics or claim generation faithfulness.

## Live experiment

Run bash scripts/batch4b1.sh from the existing WSL repository. This invokes
seven focused metric/adapter tests and a matched development-only smoke
matrix on eight source-labeled cases (four factual, two compound, one
missing information and one unauthorized scope). Ten general configurations
evaluate all eight cases and decomposition evaluates the two applicable
compound cases, 82 requests total plus four unrecorded warm-ups.

The profiles are lexical BM25, dense BGE, hybrid RRF, hybrid reranking,
multi-query, adaptive, corrective, reranking with candidate depths 10 and 30,
RRF k=20 (compared with k=60), and explicit two-question decomposition.
The baseline reranker uses depth 16 of 20 candidates. All profiles use the
same current document collection, fixed evidence budget (1024 tokens), top-k
10, one operator, no hosted model calls, and the same synthetic account.
The underlying advanced workflow may fan out retrieval branches internally.
Order rotates per case after warming the four base modes. The corpus is
uploaded and indexed once in a new synthetic organization. Private source
denial is checked across every retrieval branch. Cleanup deletes uploaded
documents, not the existing user's documents, and leaves synthetic accounts
as with prior tests.

The report is under data/evaluation/rag-matrix-<uuid>.json and each profile
has its own durable run ID and attempt rows. The experiment comparison
records same-case differences; decomposition compares against only its
two matched baseline cases. No configuration is automatically selected.
Technical failures or access violations are fatal. Quality misses are
reported as failures without altering the labels to obtain a passing score.
Missing-data retrieval is diagnostic, not a generated-answer abstention
test. The smoke acceptance additionally checks persisted rows, positive
source/chunk recall, negative scope denial and matched decomposition.

A full development matrix is available via python3 scripts/rag_matrix.py;
use --split validation for independent candidate selection. The matrix
requires explicit --final-held-out for held-out acceptance. Do not use
that for tuning. The advanced corpus has only held-out linked-pair cases,
so multi-hop is supported by --profile multi_hop only on its applicable
A27/A28 cohort in a final acceptance run. HyDE requires a hosted model
and is explicitly not evaluated by this local-only harness.

## Metric definitions

Ranking uses reranked_results from the real retrieval response, or the
unreranked candidates when the mode does not rerank. Document metrics
deduplicate document IDs in ranked order; chunk metrics deduplicate chunk
IDs. Selected-context metrics are reported separately. A label is
matched to a currently indexed child using source identity, reviewed
substring, version and locator where available. If any required reference
has no exact child match, chunk metrics are N/A and the label gap is exposed;
do not mark all chunks irrelevant. Parent-expanded evidence may cover
references even where a split child did not. Unknown items are zero-gain
under the known-label convention, not independently judged irrelevant.
The fixture is small and binary; the scoring function supports graded
relevance 0–4 and is tested on it. No positive labels => N/A.

- Precision@K: number of known relevant items in first K distinct ranks / K,
  even when fewer than K returned.
- Recall@K: number of known relevant items retrieved / total known positives.
- Hit rate: 1 if any known relevant item is returned, else 0.
- RR: reciprocal of first relevant rank, or 0; MRR is its mean.
- AP@K: sum precision at each relevant rank <= K divided by min(K, known
  positive count); MAP@K is the mean of case AP@K values.
- DCG: sum (2^grade-1)/log2(rank+1); nDCG divides by ideal DCG at cutoff.
- Retrieval failure rate: 1 - hit rate per case, averaged across answerable
  cases. Execution errors are separately counted, not silently called zero.
- Judged@K: fraction of K positions with an explicit relevance label.
- Evidence coverage: fraction of reviewed references appearing in actual
  selected excerpts with matching source and provenance.

Cutoffs 1, 3, 5, 10 apply to ranked documents and chunks; the document
ranking may be shorter because only four accessible documents are in this
smoke split. Values are known-label scores on an intentionally tiny corpus,
not realistic top-10 saturation. A larger candidate pool is not necessarily
useful here. The next chunking experiment must use sufficiently long
multi-section documents to investigate index size and candidate depth.

## Uncertainty

Summary includes sample counts, mean, median, sample standard deviation
and P95. Comparisons use paired differences across the identical case subset,
relative changes when baseline mean is nonzero and reproducible 2,000-resample
paired percentile bootstrap intervals (seed 42). A single pair has no
interval. Incomplete/error cases are identified, not quietly imputed.
Bootstrap intervals assume exchangeable cases and do not account for
shared-source dependence, so these are descriptive only. The small,
source-correlated synthetic smoke cannot establish generalization or a
meaningful statistical winner. No hosted tokens were consumed. Memory
captures are point-in-time whole-service snapshots, not peak memory,
and matrix wall time includes storage operations.

## Model configuration and retrieval trade-offs

The bi-encoder maps query and passage separately to comparable normalized
vectors. A cross-encoder jointly processes each pair and is generally
slower but may improve candidate ordering; actual scores decide. RRF sums
1/(k+rank) contributions (with stream weights), avoiding directly mixing
incomparable BM25 and cosine scores. The API already supports weights,
metadata filters and candidate depths; advanced retrieval uses coverage-first
MMR and source diversity in the current implementation. This checkpoint
compares existing workflows rather than modifying production retrieval defaults.

The runner snapshots model/revision, effective modes, branch timings,
candidate depth, returned evidence count, context tokens, embedding/index
setup wall time and available model metadata. It does not measure standalone
CPU time per query or exact Qdrant storage bytes. Embedding model alternatives,
larger-corpus chunking, public benchmark, hosted grounding/citation/abstention,
RAGAS/judge and prompt regression remain separate work in Batch 4; no
claim of complete 4B acceptance yet.
