# Stratum Project State

## Batch 5G core acceptance checkpoint — 2027-01-01

Baseline GitHub main 36461fa (5F core acceptance). Versioned synthetic
evaluation snapshot, dataset lineage, authenticated operational probes and
owner-scoped audit register prepared. See docs/BATCH5_ASSURANCE.md.
Local and WSL checks and core manual browser acceptance passed. Full automated browser acceptance pending. RAGAS remains
16/20; no evaluator DB exposure, hosted requests or backend changes.
Next after acceptance: 5H–5I, then remaining Batch 4 and Batch 6.

## Batch 5F core acceptance checkpoint — 2027-01-01

Baseline GitHub main 132022f (5E core acceptance). Existing business and ML
engines preserved; source-version handoffs, financial numeric defaults, contract
assessment filters, anomaly review and score diagnostics, and interactive
classifier holdout and anomaly model comparisons prepared. See
docs/BATCH5_BUSINESS_ML_INTERFACES.md. Local production build, TypeScript and
seven data tests, WSL build and core manual browser acceptance passed. Full automated browser acceptance pending.
No backend or hosted inference change. Next after acceptance: 5G–5I, then
remaining Batch 4 and Batch 6.

## Batch 5E core acceptance checkpoint — 2026-12-31

Baseline GitHub main 6ea0bcd. Existing 5X.5 Workflow Observatory preserved.
Structured in-page approval and rejection for financial tool actions,
exact-action checkpoint validation and exact-ID handoff/lookup prepared.
No new backend routes, data retention or hosted inference. See
docs/BATCH5_AGENT_APPROVAL.md. Original WSL build, data tests, approval/rejection,
failed checkpoint inspection and successful exact-ID trace acceptance passed.
Range validation follow-up WSL build, data tests and core input-bound acceptance passed.
Next: 5F–5I, then remaining Batch 4 and Batch 6. Existing outstanding
browser and successful citation acceptance remain tracked.

## Batch 5D core acceptance checkpoint — 2026-12-31

Baseline GitHub main 507b346 (Batch 5C core acceptance). Reconciles existing
5X.2/5X.3 visualization with bounded retrieval configuration, historical/date
scope, evidence allocation and recorded omission diagnostics, paired settings
comparison and exact-version source handoff. No backend change or hosted
generation. See docs/BATCH5_RETRIEVAL_DIAGNOSTICS.md. WSL build, TypeScript, data tests and core visual acceptance passed; prior full browser regression and live successful citation
acceptance remain open. Next: 5E then 5F–5I, before Batch 4 and Batch 6.

## Batch 5C core acceptance checkpoint — 2026-12-31

Baseline GitHub main 44092e6. Screenshot confirms browser PDF raster preview
rendered for the exact document version in 5B.3; full browser regression remains
pending. 5C adds chat retrieval scope, explicit history control, conversation
search, robust SSE framing, privacy-block status and exact-version handoff from
an authorized citation. Existing consent, claims, evidence and execution views
preserved. See docs/BATCH5_KNOWLEDGE_ASSISTANT.md. WSL build, TypeScript, data tests and core visual acceptance passed. Successful live citation navigation and full browser regression pending.

## Batch 5B.3 core acceptance checkpoint — 2026-12-31

Baseline GitHub main 5ca1d51. Corpus-wide ACL-scoped library query and
aggregate counts, effective classification filtering, deterministic pagination,
and bounded exact-version PDF raster preview prepared. Existing list API and
Obsidian/Copper interface preserved. PDF raster preview substitutes for PDF.js;
no text-layer or interactive annotations. WSL database and API acceptance passed; table/grid and source inspection visually verified. Full browser acceptance pending. See docs/BATCH5_LIBRARY_SCALE.md. After acceptance, reconcile 5C–5E
and finish 5F–5I before resuming Batch 4 and Batch 6.

## Batch 5B.2 core acceptance checkpoint — 2026-12-31

Baseline: verified GitHub main 4d5c8d3 (Batch 5X.6 partial acceptance).
Document workspace now has exact-version source/chunk inspection, version
history, owner-only explicit grant inspection and family revocation, and
authenticated original-file attachment download with storage integrity checks.
Existing ingestion, retry, re-chunk, index rebuild, delete and grant semantics
are preserved. Two narrowly scoped authorized GET routes and one additive
detail field; no migration, model change or hosted-generation requests.
Local optimized frontend build and TypeScript passed; Python syntax and shell
checks passed. Browser fixture could not launch (Chromium binary missing).
WSL build, live API security smoke and core visual acceptance passed. Remaining browser checks documented.
See docs/BATCH5_DOCUMENT_WORKSPACE.md.

Next after acceptance: remaining Group 5B server-side library filtering,
classification filtering, accessible aggregate counts and PDF layout preview.
Then reconcile existing 5C–5E signature implementations against original
requirements, complete 5F–5I, and resume Batch 4 (4B.4B 16/20 metrics).
Batch 6 deployment remains pending. No production-readiness claim.


## Batch 5X.6 partial live acceptance checkpoint — 2026-12-25

Knowledge Assistant evidence investigation implemented: recorded claim maps,
source previews, supplied passage links, actual execution metadata and an
explicit query-only handoff to Intelligence Canvas. Local production build,
TypeScript and data checks passed; browser fixture execution blocked by
missing Chromium; WSL build and partial live acceptance passed. See docs/BATCH5_ANSWER_EVIDENCE.md.
No backend changes or hosted generation. Batch 4 remains partial (16/20 RAGAS
metrics); complete original Batch 5 requirements before Batch 6.

## Batch 5X.5 verified core checkpoint — 2026-12-25

Workflow Observatory implemented using existing durable checkpoints and
recorded LangGraph node-entry timing. Local TypeScript, optimized production
build and trace-data tests passed. Browser fixture execution blocked by missing
Chromium; WSL build and core live browser acceptance passed.
See docs/BATCH5_WORKFLOW_OBSERVATORY.md. No backend changes or hosted generation.
Batch 4B.4B remains partial (16/20 metrics); remaining Batch 5 and deployment open.

## Batch 5X.4 verified checkpoint — 2026-12-25

Source-backed Knowledge Graph Explorer implemented. Exact business-label
grouping, document occurrence links, bounded authorized document scope,
review/type filters and source inspector. Local build and browser fixtures
passed; live WSL multi-document acceptance passed. See docs/BATCH5_KNOWLEDGE_GRAPH.md.

No backend changes, hosted generation or inferred semantic relationships.
Batch 4B.4B remains incomplete (16/20 RAGAS metrics).
Batch 5B.2 and remaining frontend work remain open. No deployment claim.


## Batch 5X.3 verified checkpoint — 2026-12-25

Evidence delta comparison and retrieval canvas navigation implemented.
Local optimized production build, TypeScript and four fictional browser
fixture suites passed. Live WSL retrieval comparison and visual acceptance passed.
See docs/BATCH5_EVIDENCE_DELTA.md for behavior and limitations.

Batch 4B.4B remains partial (16/20 RAGAS metrics). No hosted generation
used. Batch 5B.2 and remaining frontend work remain open.
Batch 6 deployment has not started.



## Batch 5X.2 checkpoint — 2026-12-24

Frontend signature-interface workstream checkpoint.

- Batch 5A: verified enterprise frontend shell.
- Batch 5B.1: command center and document workspace.
- Batch 5X.1: Obsidian/Copper signature interface
  and interactive knowledge index atlas.
- Batch 5X.2: interactive retrieval intelligence canvas.
- Frontend production build and TypeScript passed.
- Local browser fixture and regression tests passed.
- WSL HTTP 200 and TypeScript passed.
- Live retrieval canvas and passage inspection observed.
- Actual retrieval evidence and ranking stages visualized.
- No hosted generation requests required.

The Intelligence Canvas represents completed retrieval
snapshots, not live backend stage streaming.

Remaining work:
- Continue the signature interface from Batch 5X.3.
- Improve canvas navigation and visual presentation.
- Complete deferred Batch 5B.2 document functionality.
- Complete remaining Batch 5 frontend work.

Batch 4 remains incomplete at 4B.4B:
16/20 RAGAS metrics completed.
Resume G008 and then Groups 4C through 4H
when returning to the evaluation workstream.

Batch 6 deployment has not started.
No production readiness claim.


## Batch 5 parallel frontend workstream — 2026-12-24

Group 5A shell and design foundation prepared against verified remote
main 76f217e. Local build and fictional browser checks cover the
shared frontend; WSL build, HTTP 200, TypeScript and visual acceptance passed.
No hosted generation or backend changes. Full Batch 5 remains open.

Batch 4B.4B remains partial: 16/20 RAGAS metrics; resume G008
after provider capacity returns. Then continue 4C–4H. Do not
claim Batch 4 completion or begin deployment. See
docs/BATCH5_FRONTEND_SHELL.md.



## Batch 4B.4B partial checkpoint — 2026-12-24

Genuine RAGAS integration, privacy-safe evaluation and rate-limit
recovery verified. Sixteen of twenty planned metric evaluations
completed. Four G008 metrics remain pending provider capacity.

See docs/BATCH4_RAGAS.md for measured scores, evaluator disagreement,
limitations and recovery provenance.



## Batch 4B.4A verified checkpoint — 2026-12-24

Controlled semantic judge and prompt evaluation verified.

- Six semantic evaluation categories.
- Five archived synthetic development cases.
- Two versioned judge variants.
- Eleven frozen prompt catalog entries.
- Claim-level support and contradiction evaluation.
- Repeatability and context-order sensitivity measurements.
- Both deliberately incorrect controls correctly identified.
- Ten focused tests passed.
- Fourteen operations verified across initial and recovery runs.
- Sixteen hosted requests in total.
- Original errors and separate recovery preserved.
- Same-model judging limitation documented.

Next: Batch 4B.4B — genuine RAGAS evaluation using an isolated,
pinned and inspected package environment.



## Batch 4B.3 verified checkpoint — 2026-12-24

- 188 registered synthetic benchmark cases.
- 40 focused automated tests passed.
- 12/12 live development cases passed across initial
  execution and targeted recovery.
- 100% returned citation validity.
- 100% labeled fact coverage.
- 7/7 correct abstentions.
- Privacy guardrail v2 verified.
- Original and recovery benchmark records preserved.
- No privacy bypass, model change or held-out tuning.

Next milestone: Batch 4B.4 — semantic evaluation,
RAGAS, LLM-as-a-judge and prompt regression.

See docs/BATCH4_GROUNDING_EVALUATION.md.


## Batch 4B.2 verified checkpoint — 2026-12-24

Chunking and embedding experiments completed live acceptance.

- 174 registered synthetic benchmark cases.
- Five chunking configurations evaluated.
- 40 live retrieval executions: 39 passes, one quality failure,
  zero execution errors.
- Chunk boundary information loss reproduced without overlap.
- Overlap restored complete labeled evidence recovery.
- Fixed 128/24 achieved 100% evidence coverage and 449.98 ms
  observed P95 latency.
- BGE-small and all-MiniLM-L6-v2 genuine ONNX embeddings evaluated.
- Both models achieved Recall@5 of 1.0 across six scorable cases.
- Model revisions and paired experiment results persisted.
- No hosted generation requests or held-out tuning.
- Existing BGE runtime preserved.

Synthetic development results only. No production configuration
selected or changed. E5 and alternate physical ANN index benchmarking
remain deferred.

Next: Batch 4B.3 — faithfulness, hallucination, citations and abstention.



## Batch 4B.1 verified checkpoint — 2026-12-24

Paired live retrieval evaluation passed acceptance.

- Seven focused evaluation tests passed.
- Eleven retrieval configurations evaluated.
- 82 live executions: 72 passed, 10 diagnostic, zero failures or errors.
- All ten unauthorized-access checks passed.
- Recall@5 of 1.0 across all measured configurations.
- Persistent per-profile results and paired comparisons verified.
- No hosted generation calls or held-out tuning.

Measured P95 wall latency:
- Lexical: 115.8 ms.
- Dense: 112.5 ms.
- Hybrid: 142.7 ms.
- Hybrid with reranking: 220.2 ms.
- Multi-query: 1701.7 ms.
- Adaptive: 424.9 ms.
- Corrective: 433.2 ms.

Small synthetic development cohort; no production configuration
selected or changed. Larger-corpus evaluation remains necessary.

Next: Batch 4B.2 — chunking and embedding optimization.



## Batch 4A verified checkpoint — 2026-12-24

Evaluation registry and execution foundation passed live acceptance.

- 162 registered synthetic benchmark cases across three datasets.
- 77 additional source-checked cases.
- Five evaluation framework tests passed.
- Six live case executions passed across two configurations.
- PostgreSQL migration 0013_evaluation_registry verified.
- Persistent pause, resume and experiment comparison verified.
- Source recovery, authorization denial and tool routing verified.
- No hosted generation requests used.
- No held-out model selection performed.

Public benchmark integration, LLM-assisted evaluation generation,
specialized adapters and comprehensive metrics remain pending.

Next checkpoint: Batch 4B — advanced RAG evaluation metrics.




## Batch 3 verified completion — 2026-12-21

Batches 1, 2 and 3 are verified in the local development environment.

Batch 3 consolidated acceptance:
- 80 backend tests passed.
- 3 evaluation framework tests passed.
- Frontend TypeScript passed.
- 6 integration suites passed across initial and targeted runs.
- 9/9 financial evaluation cases passed.
- 36-question advanced retrieval evaluation completed.
- Final targeted hosted finance and abstention checks passed.

See docs/BATCH3_COMPLETION.md for measured results, architecture,
security evidence, limitations and deferred experiments.

Next milestone: Batch 4 — comprehensive evaluation, observability,
security hardening and performance optimization.

Await the approved Batch 4 development prompt.
Batch 5 is frontend polish. Batch 6 is deployment.
No production readiness claim.

## Historical checkpoint notes

The following previous project-state notes are retained for context.
The verified completion section above supersedes older pending statuses.


## Current milestone

Batch 3 — Groups 3A, 3B and 3C orchestration checkpoints verified. Group 3D next.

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
Groups 3A, 3B and 3C orchestration verified. Groups 3D–3F remain pending.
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


## Batch 5X.4 live acceptance

Knowledge Graph Explorer verified in WSL with three documents,
21 loaded occurrences, seven visible labels and nine links.
Next signature feature: Batch 5X.5 Workflow Observatory.

Batch 5X.6 remaining checks: successful citation navigation,
quotation highlighting, query-only handoff verification and
automated browser regression. Preserve privacy enforcement.

Next: resume original Batch 5 frontend requirements,
starting with remaining document workspace functionality.

## Batch 5H demonstration and accessibility

Authenticated guide with six real-workspace handoffs, query-only retrieval preparation, code map and targeted keyboard/responsive improvements. No automatic inference or simulated results. See docs/BATCH5_DEMO_ACCESSIBILITY.md. WSL build, nine automated data-test suites and core live acceptance passed. Full browser regression remains pending.

## Batch 5I frontend optimization and acceptance

Lazy document-specific modules, unchanged-snapshot reuse, visible refresh, session-body race guard and workspace render recovery implemented. Unified thirteen-suite browser runner and ten data suites prepared. See docs/BATCH5_FINAL_ACCEPTANCE.md. WSL build, TypeScript, ten data suites, complete 13/13 browser regression and nine manual acceptance checks passed. Batch 5 defined frontend scope accepted; Batch 4 and deployment remain open.


## Final Batch 5 acceptance — 2027-01-02

Batch 5A through 5I and the Batch 5X signature-interface
workstream are accepted within the defined frontend scope.

- Automated data suites: 10/10 passed.
- Complete browser regression: 13/13 passed.
- Manual frontend acceptance: 9/9 passed.
- Retrieval canvas duplicate-key defect corrected and verified.
- Existing authentication, privacy and authorization boundaries
  remain preserved by the tested frontend workflows.

Remaining roadmap:

- Batch 4: complete outstanding evaluation and assurance work.
- Batch 6: production deployment and infrastructure hardening.
- Batch 7: codebase mastery, independent coding and interview preparation.

Successful specialist live citation and remaining document
lifecycle checks are tracked separately where applicable.


## Final Batch 5J acceptance — 2027-01-02

Professional interface content refinement completed.

- Readable model and algorithm names.
- Structured source and result metadata.
- Collapsible technical details and methodology.
- Reduced internal development terminology.
- Preserved security disclosures, model limitations
  and operational traceability.

Verification:

- Eleven automated data-test suites passed.
- Complete browser regression: 13/13 passed.
- Manual visual acceptance: 9/9 passed.

Batch 5 frontend scope and subsequent content refinement
are accepted.

Next: remaining Batch 4 evaluation and assurance,
followed by Batch 6 deployment and Batch 7 codebase mastery.
