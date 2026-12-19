# Stratum retrieval evaluation

Dataset: meridian-sample-v1 · run: 20261219T212736Z-5cf8fe
Embedding: BAAI/bge-small-en-v1.5 · aa8f8b060edb00e03bfdd08813a2949946c8ba55
Reranker: cross-encoder/ms-marco-MiniLM-L6-v2 · 233902d25c440f23af6f7d6e94d2946bac0bee0a
Positive ranked questions: 46; scope checks reported separately.
All modes use the same labeled chunks and warm local corpus. Latency includes context building; reranking is recorded separately.

| Held-out mode | K | Precision | Recall | Hit rate | MRR | nDCG | P50 ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lexical | 1 | 0.667 | 0.631 | 0.667 | 0.667 | 0.667 | 39.9 | 115.7 |
| lexical | 3 | 0.316 | 0.842 | 0.872 | 0.761 | 0.783 | 39.9 | 115.7 |
| lexical | 5 | 0.210 | 0.886 | 0.897 | 0.767 | 0.801 | 39.9 | 115.7 |
| lexical | 10 | 0.121 | 0.949 | 0.949 | 0.775 | 0.819 | 39.9 | 115.7 |
| dense | 1 | 0.590 | 0.554 | 0.590 | 0.590 | 0.590 | 90.0 | 287.0 |
| dense | 3 | 0.316 | 0.842 | 0.872 | 0.718 | 0.749 | 90.0 | 287.0 |
| dense | 5 | 0.205 | 0.883 | 0.897 | 0.724 | 0.763 | 90.0 | 287.0 |
| dense | 10 | 0.115 | 0.943 | 0.949 | 0.732 | 0.780 | 90.0 | 287.0 |
| hybrid | 1 | 0.590 | 0.554 | 0.590 | 0.590 | 0.590 | 90.8 | 242.9 |
| hybrid | 3 | 0.308 | 0.803 | 0.821 | 0.701 | 0.732 | 90.8 | 242.9 |
| hybrid | 5 | 0.210 | 0.909 | 0.923 | 0.726 | 0.772 | 90.8 | 242.9 |
| hybrid | 10 | 0.121 | 0.972 | 0.974 | 0.734 | 0.790 | 90.8 | 242.9 |
| hybrid_rerank | 1 | 0.795 | 0.769 | 0.795 | 0.795 | 0.795 | 226.0 | 438.2 |
| hybrid_rerank | 3 | 0.350 | 0.954 | 0.974 | 0.872 | 0.895 | 226.0 | 438.2 |
| hybrid_rerank | 5 | 0.226 | 0.986 | 1.000 | 0.878 | 0.910 | 226.0 | 438.2 |
| hybrid_rerank | 10 | 0.121 | 0.994 | 1.000 | 0.878 | 0.910 | 226.0 | 438.2 |

## Scope and answer quality

- Private and cross-tenant explicit IDs excluded from all four mode traces.
- Superseded document omitted from default retrieval in all modes; historical questions evaluated separately.

- Injection fixture: exact invoice amount, valid citation previews, no unrelated private budget or injected false value.
- Unanswerable question: explicit abstention with no citations.

## Limitations

- Synthetic subset: one base document per department plus a version family. No claim of generalization.
- Binary chunk relevance is sourced from reviewed metric/value/locator labels; overlapping relevant chunks count independently.
- Unanswerable questions are not scored as zero-relevance precision/recall tasks. Only explicit scope and optional generation checks are scored.
- No assertion that reranking always improves retrieval. Scores do not measure factual accuracy.
- MiniLM dense baseline can be run in a separate model configuration; no second embedding model loaded simultaneously.
- Numeric correctness and exact source quotes are not a general semantic entailment or prompt-injection guarantee.
