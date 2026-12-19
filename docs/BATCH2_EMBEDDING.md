# Batch 2B — Embeddings and vector indexing

## Runtime
The default is BAAI/bge-small-en-v1.5, using the CPU ONNX artifact
Qdrant/bge-small-en-v1.5-onnx-Q (model_optimized.onnx). It produces 384-dimensional
L2-normalized CLS embeddings and accepts up to 512 actual tokenizer tokens.
The model revision is resolved on first load, stored in a persistent volume, and
reported with each index. Explicit EMBEDDING_REVISION pins an artifact revision.
No document content is sent to a model provider; the model download is from Hugging Face.

| Model | Dim. | Max tokens | Role |
| --- | ---: | ---: | --- |
| BAAI/bge-small-en-v1.5 | 384 | 512 | Default English CPU |
| sentence-transformers/all-MiniLM-L6-v2 | 384 | 256 | Optional mean-pooling baseline |
| BAAI/bge-base-en-v1.5 | 768 | 512 | Optional quality experiment |
| BAAI/bge-m3 | 1024 | 8192 | Optional multilingual dense experiment |

Only one model is loaded, with a 700 MiB container cap. The two larger models require
explicit opt-in and a larger approved memory allocation; they are not validated on
the current laptop. M3 sparse output is not implemented. Alternative model configs
are candidates, not measured results. CPU is the only enabled execution provider.
Model licenses: upstream BGE MIT; MiniLM Apache-2.0. Consult artifact repository
metadata for redistributions. Weight artifacts are never tracked in Git.
A lexical chunk budget is not a model token budget; exact tokenizer counts (including
special tokens and query instruction) are enforced. Oversized input fails explicitly;
re-chunk smaller and retry. Semantic chunking uses adjacent sentence cosine scores
and is slower than structural chunking.

## Storage and security
Qdrant persists vectors in a collection keyed by complete model identity (including
artifact revision, dimensions, pooling, preprocessing). Cosine HNSW and indexed
tenant/document/generation payloads are used. PostgreSQL remains the source of
truth for text, provenance, current document versions and ACLs. Retrieval first
builds an authorized vector-ID allowlist and then checks authorization again
before returning text. Qdrant has no published host port. The allowlist is limited
to 50,000 authorized chunks per query; this is a local-scale design, not an
unbounded production ACL solution.

The tenant-local content/model cache avoids repeated inference. Reindexing creates
generation-specific point IDs, verifies count, publishes mapping atomically in
PostgreSQL, then removes obsolete generations from the same collection. Different
model collections are retained for experiments; only the active collection is
searched. Document deletion immediately removes SQL authorization, queues durable
vector cleanup for all known collections, and prunes unused cached vectors.
Failed index operations are not searchable. The operator backfill retries
pending/failed indexing and stale jobs after ten minutes. Run
`docker compose exec -T backend python -m app.index_cli` to resume backfill.
A process crash can leave abandoned points pending cleanup; retrieval remains
fail-closed. Model volume and vector volume persist across ordinary restarts.

## Verification
Run `bash scripts/batch2b.sh` to initialize the model, backfill existing chunks,
exercise the live finance question, authorization, exact token rejection, reindex,
semantic chunking and deletion, and record container resource use. No model benchmark
or acceptance result is asserted before live output. Dense retrieval is a baseline;
BM25, fusion, cross-encoder, generation and evaluation belong to subsequent groups.
