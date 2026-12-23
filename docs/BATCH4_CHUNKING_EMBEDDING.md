# Batch 4B.2 — chunking and embedding optimization

## Longer evaluation corpus

A new frozen registry entry meridian-chunking-v1 adds twelve source-checked
synthetic cases (8 development, 2 validation, 2 held-out) to the 162 earlier
cases. Source text is newly authored fiction, not human-independent ground
truth or production data. Development has three accessible multi-section
documents of roughly 500–560 words each plus one private fixture. Validation
and held-out each contain two disjoint document groups. Citations use actual
Text block N provenance. The validator matches the exact referenced section,
not merely the whole document. No previous registry metadata is changed.

## Live chunking matrix

Default: structural256/32, fixed128/0, fixed128/24, recursive192/24,
parent-child128/16. Optional semantic128 with threshold .55. Structural
and recursive are the existing algorithm (for this text format both use
recursive boundaries, but different token/overlap configuration). No
separate heading chunker is invented. Sizes use lexical planning tokens,
not model tokens; every indexed child records actual tokenizer counts.
Avoid 512–1024 lexical-token chunks for BGE-small because its actual model
token limit is 512 and lexical counts are not guaranteed portable.
Table-aware chunking is already implemented; this text-only experiment
does not characterize table/OCR/PDF quality.

Every profile uploads the same split into a fresh synthetic organization.
The existing worker first indexes using server defaults, then the owner
explicitly rebuilds each synthetic document with the requested profile.
The current generation is read by the member; old generations are not
searched. Existing production documents and global environment variables
are NOT changed. Vectors use the existing model-specific physical Qdrant
collection with strict tenant and generation isolation, not a new
physical collection per chunking variant. Deletion and logout occur in
finally. Only current child chunks are embedded. Parent chunks enlarge
retrieved context, not the indexed vector count.

The benchmark stores per-case actual ranking, evidence coverage, version/
locator checks, ACL, timing and context tokens. It reports true source
reference gaps when exact passages straddle chunk boundaries instead of
marking unmatched chunks irrelevant. Paired comparisons use identical
source references, not the different candidate chunk IDs. Quality misses
remain visible; no configuration is automatically selected. Security
failures and execution errors stop the run. Results are persisted to the
4A registry and data/evaluation/chunk-matrix-<uuid>.json.

Resources: child/parent counts, actual model token counts, UTF-8 content
bytes, provenance spans, theoretical raw float32 vector bytes, upload and
rebuild to-index wall duration, memory snapshots. The vector byte
estimate excludes storage/index overhead. Rebuild wall time includes
queue, chunking, embedding, and indexing, not pure embedding latency.
The baseline rebuild may reuse default cached vectors; other variants
may also reuse overlapping segments in their own tenant. Timing is
therefore observational, not a cache-controlled throughput comparison.
Five profiles times eight development cases = 40 recorded retrieval
executions plus five warmups, with separate paired comparisons.

## Embedding comparison

Fixed128/0 accessible child chunks are frozen in memory and the same
passage strings and query strings are sent to each model. BGE-small uses
the running inference HTTP service and its genuine query prefix and
normalization. MiniLM uses the already implemented ONNX encoder, mean
pooling, no query prefix and the model's own token limit. Both models'
outputs are validated for dimensions, finite values, normalization and
actual token counts. The comparison uses an exact in-memory cosine
matrix per model, NOT a Qdrant ANN or production end-to-end comparison.
No alternative model vectors are written to the live collection; model
spaces are separated by process and local vector matrix. It records
model/revision, artifact byte size when available, encode time,
passages per second, query time, ranking time, raw vector bytes,
embedding token counts and worker peak RSS (existing BGE worker RSS
is the calling client, not server RSS). Both model runs and paired
scores persist through the registry, with explicit diagnostic cases if
the fixed128 child labels straddle boundaries.

MiniLM is executed in a unique disposable, size-limited compose
container, using the existing model cache. By default it is offline
and skips if its cached revision/artifacts are absent. No silent
downloads. The running BGE service is never restarted. Opt in to
download the supported MiniLM artifact only if disk/network/RAM are
acceptable. The existing candidate model artifacts are not bundled
with the patch. E5 is not implemented in this runtime; do not claim
a result for it. A physical alternate Qdrant index/ANN quality comparison
is deferred, as are model size/latency optimization of additional
candidates and full validation selection.

## Operator commands

    bash scripts/batch4b2.sh
    # If candidate cache is absent and you approve the download:
    python3 scripts/chunk_matrix.py --embedding-only --allow-model-download
    # Optional semantic chunking:
    python3 scripts/chunk_matrix.py --profile structural256 --profile semantic128 --skip-embedding
    # Independent validation (do not tune on held-out):
    python3 scripts/chunk_matrix.py --split validation --skip-embedding

The default run tests real configuration changes, source and chunk metrics,
scope denial, durable matched comparisons, and actual fixed-passage BGE
embedding measurements. MiniLM is reported completed/skipped/error
separately; a skipped candidate is not a verified comparison.
No hosted LLM requests or new dependencies. Do not claim full 4B or real-world
accuracy solely from this small synthetic run.

## Verified live embedding benchmark

Both models completed identical-passage exact cosine evaluation.

### BAAI/bge-small-en-v1.5
- Revision: aa8f8b060edb00e03bfdd08813a2949946c8ba55
- Scorable cases: 6
- Recall@5: 1.0000
- Artifact bytes: 67176520
- Passages per second: 14.424249089806926
- Query encoding seconds: 0.0939359809999587
- Raw vector bytes: 27648

### sentence-transformers/all-MiniLM-L6-v2
- Revision: 1110a243fdf4706b3f48f1d95db1a4f5529b4d41
- Scorable cases: 6
- Recall@5: 1.0000
- Artifact bytes: 90871461
- Passages per second: 13.089677404619046
- Query encoding seconds: 0.043500732999746106
- Raw vector bytes: 27648
