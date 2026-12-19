# Group 2D — Cross-encoder reranking and evidence construction

## Models and deployment

The default cross-encoder is cross-encoder/ms-marco-MiniLM-L6-v2 (Apache-2.0),
official onnx/model_quint8_avx2.onnx. The existing Intel CPU supports the intended
AVX2 architecture. Model files:
https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/main/onnx

The optional BAAI/bge-reranker-base (MIT) uses onnx/model.onnx:
https://huggingface.co/BAAI/bge-reranker-base/tree/main/onnx
It is a large experimental model (1.11 GB ONNX artifact), disabled unless opted in.
It is not validated on the current laptop and would require a larger approved
memory budget. Do not enable it for ordinary development.

The existing private CPU inference service lazy-loads one reranker, retaining
the existing embedding model. No second inference container, no PyTorch, no
external document disclosure. Downloads use the persistent /models volume;
revision markers pin the resolved artifact. The container memory ceiling is
configurable, initially 900 MiB (not measured usage), with batch size 4.
The live script warms the models sequentially and prints actual resource usage.

The cross-encoder jointly tokenizes query and passage and returns a raw scalar
logit. It scores at most 512 pair tokens, preserving the query and reporting
passage-only truncation. Context construction always uses the original source
content, not the truncated model input. Logits are not calibrated probabilities.

## API

POST /api/v1/search/context defaults to hybrid_rerank (20 candidates/branch,
up to 16 fused candidates scored, up to 6 evidence blocks selected).
All Group 2C metadata/authorization filters remain supported. Other modes:
lexical, dense, hybrid. POST /api/v1/search additionally accepts hybrid_rerank;
its existing hybrid default remains unchanged for backward compatibility.
GET /api/v1/models/reranker inspects the loaded model revision.
allow_fallback defaults false; explicit true permits hybrid-only ranking if
the reranker is unavailable, with effective_mode and fallback_reason reported.
An invalid/oversized query is not silently downgraded.

## Context construction

Revalidate all generation-specific candidate IDs before scoring and again after
reranking and evidence selection; scope changes fail closed. Parent expansion
joins the authorized child to a parent in the same document/version. Source
metadata and full provenance are retained, including table row header context.
Deduplication removes exact/near-duplicate same-document evidence, but preserves
different versions, independent documents, differing numeric values and units,
and does not fuzzy-deduplicate table records. Contained child passages already
covered by an expanded parent are redundant. A configurable per-source cap
provides diversity without a separate MMR embedding pass.

The default context budget is 2048 tokens, counted using the actual active
embedding tokenizer over canonical serialized evidence blocks, including citation
metadata and per-block special tokens. This is a real tokenizer measurement,
not a generation-model token count; group 2E must separately enforce its LLM
prompt budget. Evidence is selected intact; an oversized parent falls back to
its child where possible. No cutting of numbers, headers or arbitrary paragraphs.
The response records evidence IDs, authorization scope, retrieval and rerank
scores, evidence order, budget, omissions, token-count model, and timings.
Document text is untrusted data, not instructions, and is not executed.
No generated answer is claimed here.

## Acceptance

Run bash scripts/batch2d.sh. It rebuilds inference and backend, warms the actual
models, checks pair-length reporting, tests budget/dedup rules, retrieves the
finance PDF with real cross-encoder logits, checks revoked/private access,
parent expansion, small budget handling and table header retention. Cross-encoder
quality improvement over the full corpus is not yet established; group 2F will
benchmark it. The optional large model is not downloaded or tested automatically.
