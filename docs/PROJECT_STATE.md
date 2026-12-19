# Stratum Project State

## Current milestone

Batch 3 — Groups 3A and 3B verified; Group 3C next. Verified continuation checkpoint:
`21d0b2afe160da9325408826ae0369f1f159782b` on main.

## Verified through Batch 2

- Batch 1: isolated Docker architecture, FastAPI, Next.js, PostgreSQL,
  Redis, Celery, authentication, organizations, document ACLs, ingest and
  retry, seven formats, OCR, versioning, source extraction, audit,
  local/S3-compatible storage and 74 fictional documents.
- Batch 2: source-aware chunking, genuine BGE-small ONNX embedding,
  generation-specific Qdrant indexes, BM25, dense retrieval, RRF, cross-encoder
  reranking, evidence construction, opt-in Gemini generation, citations,
  conversation privacy, validated SSE, functional RAG UI.
- Batch 2 evaluation: 49 synthetic questions, 46 positive (39 held out);
  hybrid + reranking held-out Recall@5 0.986, Hit Rate@5 1.000,
  MRR 0.878, nDCG 0.910, P50 226 ms, P95 438.2 ms.
- Actual acceptance evidence: docs/FEATURE_TRACKER.md,
  docs/BATCH2_COMPLETION.md, docs/evaluation/BATCH2_RESULTS.md.

## Environment

WSL Ubuntu, Python 3.12, Docker Compose project stratum.
Frontend http://localhost:47880, backend http://localhost:37880.
Default local storage; optional local S3-compatible service.
Prior resource inspection: 4 logical CPUs, 3.7 GiB WSL RAM; current
resources are checked on the user's machine before Group 3A acceptance.
Do not stop other projects or adjust global WSL configuration.

## Batch 3 continuation

Group 3A: deterministic and structured LLM planning, intent/metadata,
bounded history resolution, decomposition validation and advanced chat opt-in.
Groups 3A and 3B verified. Groups 3C–3F remain pending.
Live verification: 17 intent routes, consent, cross-user/tenant rejection,
Gemini rewrite (1802.5 ms), Q3 operating profit INR 400000 with citation,
bounded decomposition (1187.7 ms), deletion invalidation.
See docs/BATCH3_QUERY_INTELLIGENCE.md and docs/BATCH3_ADVANCED_RAG.md.

## Known limitations

Small synthetic benchmark; MiniLM embedding comparison deferred; no
comprehensive semantic entailment or prompt-injection guarantees.
Full frontend/UX refinement is Batch 5. No production readiness claim.

## Group 3B verification

- Advanced retrieval acceptance passed.
- Live Groq GPT-OSS 120B multi-hop generation passed.
- Authorized contract and cybersecurity policy cited.
- Four paired retrieval questions: Recall@5 and MRR@5 = 1.0.
- Bounded corrective retrieval and access restrictions verified.
- Independent provider budgets implemented.
- Identifier-aware grounding and validation recovery verified.
- Gemini fallback disabled; unit-tested, not live-verified.
- Optional HyDE and model-assisted assessment remain unverified.
