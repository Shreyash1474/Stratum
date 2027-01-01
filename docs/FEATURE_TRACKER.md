# Stratum Feature Tracker

## Batch 1 — Foundation and Document Intelligence

| Feature | Status | Verification |
|---|---|---|
| Environment isolation | Verified | WSL and Docker inspection |
| Docker infrastructure | Verified | Five running services |
| PostgreSQL migrations | Verified | Existing database upgraded |
| Authentication | Verified | API and browser checks |
| Organization invitations | Verified | Single-use invitation tests |
| Tenant isolation | Verified | Cross-tenant access rejection |
| Document parsing | Verified | Seven automated tests passed |
| Seven document formats | Verified | End-to-end ingestion tests |
| Duplicate detection | Verified | Duplicate upload rejected |
| Document deletion | Verified | API integration tests |
| Source provenance | Verified | Page and row-level inspection |
| Enterprise dataset | Verified | 74 fictional documents |
| Failure handling | Verified | Corrupt document acceptance tests |
| Transient recovery | Verified | Content integrity after retry |
| OCR | Verified | Scanned PDF extraction |
| Version management | Verified | Historical content and ordered versions |
| Document permissions | Verified | Private and shared access controls |
| Permission revocation | Verified | Family-level access revocation |
| Audit trail | Verified | Tenant-scoped audit checks |
| Document persistence | Verified | Sign-out and re-login |
| S3-compatible storage | Verified | Live upload, checksum and deletion |
| Local storage restoration | Verified | Default runtime restored |
| Frontend type checking | Verified | TypeScript check passed |
| Browser workflow | Verified | User acceptance confirmation |

## Development Rules

- Verify every major feature before advancing.
- Run targeted tests for changed functionality.
- Run full regression tests at meaningful milestones.
- Maintain reproducible acceptance evidence.
- Never commit secrets, private data or model weights.
- Maintain descriptive, feature-oriented commits.
- Document limitations honestly.
- Update project state before completing each batch.

## Known Limitations

See README.md and docs/BATCH1_UPGRADE.md.

Batch 1 is a verified local development foundation,
not a production deployment or security certification.

## Batch 2 — Core RAG and Retrieval

Awaiting approved Batch 2 development prompt.

## Batch 2 — Core RAG System

| Feature | Status |
|---|---|
| Document chunking | Verified |
| Embedding inference | Verified |
| Qdrant vector indexing | Verified |
| Hybrid retrieval and RRF | Verified |
| Cross-encoder reranking | Verified |
| Grounded LLM generation | Verified |
| Citation authorization | Verified |
| Conversation persistence | Verified |
| Retrieval inspection studio | Verified |
| Knowledge assistant frontend | Verified |
| Retrieval evaluation | Verified |
| Final UI/UX refinement | Deferred |
| Separate MiniLM benchmark | Deferred |

See BATCH2_COMPLETION.md for acceptance results.

## Batch 3 — Advanced Enterprise Intelligence

| Group | Status |
|---|---|
| 3A Advanced query intelligence | Verified |
| 3B Advanced retrieval and grounding | Verified |
| 3C LangGraph, durable approvals and MCP | Verified |
| 3D Financial, contract, policy and reporting intelligence | Verified |
| 3E Classification, NER, privacy and anomaly detection | Verified |
| 3F.1 Integrated workspace and model registry | Verified |
| 3F.2 Consolidated evaluation and acceptance | Verified |

See BATCH3_COMPLETION.md for actual results and limitations.
Batch 4 awaits approval.

## Batch 4 — Evaluation, Hardening and Optimization

| Group | Status |
|---|---|
| 4A Evaluation registry and execution foundation | Live acceptance passed |
| 4B.1 Retrieval metrics and paired experiments | Verified |
| 4B.2 Chunking and embedding optimization | Verified |
| 4B.3 Faithfulness, hallucination and citations | Pending |
| 4B.4 RAGAS, judge and prompt evaluation | Pending |
| 4C Agent, business intelligence and ML evaluation | Pending |
| 4D Observability and tracing | Pending |
| 4E Security hardening and adversarial evaluation | Pending |
| 4F Performance optimization | Pending |
| 4G Model benchmarking and optimization | Pending |
| 4H Dashboards and consolidated acceptance | Pending |

4A limitations: synthetic labels, limited live smoke cohort,
public benchmark and LLM-assisted generation pending.


## Batch 4B.3 — Verified grounding checkpoint

| Feature | Status |
|---|---|
| Claim-level deterministic grounding evaluation | Verified |
| Citation integrity and authorization | Verified |
| Hallucination mutation tests | Verified |
| Abstention and conflicting evidence evaluation | Verified |
| Privacy guardrail v2 | Verified |
| Persistent targeted benchmark recovery | Verified |
| Semantic entailment and LLM-as-a-judge | Next |

See BATCH4_GROUNDING_EVALUATION.md for measured
results and limitations. This checkpoint supersedes
previous pending 4B.3 statuses.


## Batch 4B.4A — Semantic Judge Evaluation

| Feature | Status |
|---|---|
| Structured semantic judge | Verified |
| Claim-level support evaluation | Verified |
| Contradiction and unsupported claim controls | Verified |
| Versioned prompt catalog | Verified |
| Paired prompt comparison | Verified |
| Judge repeatability measurement | Verified |
| Context-order sensitivity measurement | Verified |
| Token and request accounting | Verified |
| Abstention-specific judging | Verified |
| Persistent targeted recovery | Verified |
| Independent human calibration | Deferred |
| Genuine RAGAS integration | Next |

See BATCH4_SEMANTIC_JUDGE.md for measured results and limitations.


## Batch 4B.4B — RAGAS Evaluation

| Feature | Status |
|---|---|
| Genuine RAGAS metric integration | Verified |
| Isolated evaluation environment | Verified |
| Local embedding adapter | Verified |
| Privacy-safe LLM adapter | Verified |
| Rate-limit pause and recovery | Verified |
| Evaluator disagreement analysis | Documented |
| Consolidated benchmark | Partial: 16/20 metrics |
| Remaining G008 evaluation | Pending provider capacity |

## Batch 5 — Enterprise frontend (parallel workstream)

| Group | Status |
|---|---|
| 5A Design system, shell, auth, theme and command palette | Verified — local production build, browser fixtures, WSL build and visual acceptance |
| 5B Dashboard and document workspace | 5B.1 accepted; 5B.2 lifecycle inspector and live API acceptance passed; 5B.3 corpus-wide filters/counts and PDF raster preview implemented; WSL database/API and core visual acceptance passed |
| 5C Knowledge chat and source citation experience | Scope/history controls, conversation search, robust SSE, privacy status and exact-version citation handoff implemented; WSL build, data tests and core visual acceptance passed; successful live citation acceptance pending |
| 5D Retrieval visualization | Advanced retrieval tuning, history/date scope, evidence allocation, omission diagnostics, paired configuration comparison and source navigation implemented; WSL build, data tests and core visual acceptance passed; full browser regression passed (13/13 aggregate suite) |
| 5E Agent visualization | Existing 5X.5 observatory preserved; structured action-bound approval/rejection and exact execution ID navigation core live accepted; range-validation follow-up WSL build, data tests and core visual acceptance passed; full browser regression passed (13/13 aggregate suite) |
| 5F Business and ML interfaces | Source handoffs, financial defaults, contract assessment filters, flagged review queue and model holdout inspection prepared; local and WSL builds, seven data tests and core manual browser acceptance passed; full automated browser regression passed (13/13 aggregate suite) |
| 5G Evaluation, observability and security interfaces | Documented retrieval and partial RAGAS snapshot, dataset lineage, authenticated operational probes and owner audit register prepared; local and WSL builds, eight data tests and core manual browser acceptance passed; full automated browser regression passed; Batch 4 remains open |
| 5H Recruiter demonstration and accessibility | Core live acceptance passed; full browser regression passed (13/13 aggregate suite) |
| 5I Optimization and final acceptance | Accepted — WSL build, TypeScript, ten data suites, complete 13/13 browser regression and nine manual acceptance checks passed |
| 5J Professional interface content refinement | Accepted — eleven data-test suites, complete 13/13 browser regression and nine visual checks passed |

Batch 4 remains open at 4B.4B partial (16/20 metrics); do not
mark completed. See BATCH5_FRONTEND_SHELL.md.


## Batch 5X — Signature Interface

| Feature | Status |
|---|---|
| 5B.1 Command center and document workspace | Build and visual acceptance |
| 5X.1 Obsidian/Copper theme | Build and visual acceptance |
| Interactive knowledge index atlas | Implemented and visually accepted |
| 5X.2 Intelligence Canvas | Live retrieval observed |
| BM25 and dense candidate visualization | Implemented |
| Rank fusion and cross-encoder tracing | Implemented |
| Interactive passage inspection | Live verified |
| Path isolation and compact mode | Browser fixture verified |
| Ranking list fallback | Browser fixture verified |
| Live backend stage streaming | Not implemented |
| 5X.3 Paired evidence delta comparison | Verified — local build, browser fixtures and live comparison |
| Evidence identity/version comparison and source inspection | Local browser fixture verified |
| Graph stage jumps and passage locator navigation | Local browser fixture verified |
| 5X.4 Source-backed Knowledge Graph Explorer | Verified — local build, browser fixtures and live multi-document graph |
| Exact business label grouping and occurrence links | Local browser fixture verified |
| Graph review filters, scope and authorized source navigation | Local browser fixture verified |
| Semantic relationship extraction and entity resolution | Not implemented |
| 5X.5 Workflow Observatory | Core verified — local build, trace tests and live execution inspection; automated browser regression passed |
| Recorded node-entry path and elapsed-time inspector | Implemented — unit-tested data semantics |
| Checkpoint states, pagination and confirmed cancellation | Implemented — browser fixture verified |
| Live trace streaming, failed-node timing and retry sequence | Not implemented |
| 5X.6 Interactive Evidence Investigation | WSL build, TypeScript and data tests passed; partial live acceptance verified |
| Recorded claims, citation identity and supplied passage mapping | Implemented — data tests passed |
| Authorized source preview and query-only canvas handoff | Implemented — automated browser verification passed; successful live citation preview remains pending |
| Semantic entailment verification | Not claimed |
| Remaining Batch 5 acceptance | Defined frontend scope accepted; specialist outstanding checks separately tracked |

Batch 4 evaluation remains incomplete.


### Batch 5X.4 live acceptance

| Feature | Status |
|---|---|
| Source-backed knowledge graph | Verified |
| Multi-document entity connections | Verified |
| Entity provenance inspector | Verified |
| NER boundary quality improvements | Deferred to evaluation |

## Batch 5B.2 — Document lifecycle workspace

| Feature | Status |
|---|---|
| Exact-version source and chunk inspector, metadata and pagination | Verified — build, TypeScript and core visual acceptance passed |
| Version history and latest-accessible version upload navigation | Implemented — live acceptance pending |
| Owner-only explicit grant list and family grant/revoke | Verified — live ACL smoke passed |
| Authenticated exact-version original attachment, byte integrity and no-store | Verified — live ACL smoke passed |
| Read-only management restrictions and access-loss cleanup | Implemented — browser fixture verified in WSL Chromium |
| Existing retry, delete, chunk and index management | Preserved in operations panel — complete browser fixture regression passed; specialist live checks separately tracked |
| Server-side library query/filtering, aggregates and classification filters | 5B.3 verified — WSL PostgreSQL/API acceptance passed |
| PDF page-layout preview | 5B.3 bounded Poppler raster preview prepared instead of PDF.js — WSL API acceptance and browser raster page rendering observed; full browser regression passed; no interactive text layer |

See BATCH5_DOCUMENT_WORKSPACE.md. Batch 4 and Batch 6 remain open.
