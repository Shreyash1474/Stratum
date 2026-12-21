# Batch 3 completion — advanced enterprise intelligence

**Checkpoint:** 2026-12-21. User-run core development acceptance verified
through Group 3F2 and separately corrected financial rubric plus two
scoped hosted checks. Git publication of this closeout is pending at
preparation time. This is a verified local development milestone, not
production readiness, a security certification, or general AI accuracy.

## Delivered and verified

| Group | Delivered scope | User-run evidence |
|---|---|---|
| 3A | Business intent and query planning, contextual rewrite, follow-up, validated decomposition | Targeted query tests, real hosted follow-up/decomposition and conversation ACL |
| 3B | Multi-query, adaptive, corrective, decomposition, explicit multi-hop, provider gateway and server-owned excerpt citations | Real local retrieval and hosted evidence/citation acceptance, scope and bounds |
| 3C | Typed bounded LangGraph supervisor, allowlisted tools, durable action approvals, recovery/cancellation, local MCP | Actual graph and MCP calls, source-cell sum, stale lease recovery, idempotency and ACL |
| 3D | Exact CSV/XLSX analytics, source-aware contract/policy comparison, private reports and exports | Real original-source values, typed validation, source versions, report ACL/revocation |
| 3E | Two trained classifiers, local spaCy/rules, privacy detection/masked export, robust statistics and trained Isolation Forest | Actual inference, model benchmarks, review persistence, permission checks, privacy blocking and clean hosted generation |
| 3F1 | Integrated assistant, workflow inspector, ML registry, privacy-safe compound evidence minimization | UI screenshots, real persisted trace, hosted independent contract/policy answer and true linked traversal |
| 3F2 | Versioned advanced benchmark, graph/finance evaluation, integrated acceptance | 80 backend tests, 3 evaluator tests, frontend TypeScript, six integration suites across original and focused rerun |

The existing FastAPI, Next.js, PostgreSQL, Redis, Celery, Qdrant and separate
ONNX inference service remain the runtime. No extra inference service or
dependency was needed for F2. UI is functional, not fully polished.

Technical details and prior focused verification are in
[BATCH3_QUERY_INTELLIGENCE.md](BATCH3_QUERY_INTELLIGENCE.md),
[BATCH3_ADVANCED_RAG.md](BATCH3_ADVANCED_RAG.md),
[BATCH3_PROVIDER_GATEWAY.md](BATCH3_PROVIDER_GATEWAY.md),
[BATCH3_EXCERPT_GROUNDING.md](BATCH3_EXCERPT_GROUNDING.md),
[BATCH3_SUPERVISOR.md](BATCH3_SUPERVISOR.md),
[BATCH3_DURABLE_AGENTS.md](BATCH3_DURABLE_AGENTS.md),
[BATCH3_FINANCIAL_ANALYTICS.md](BATCH3_FINANCIAL_ANALYTICS.md),
[BATCH3_CONTRACT_INTELLIGENCE.md](BATCH3_CONTRACT_INTELLIGENCE.md),
[BATCH3_BUSINESS_REPORTS.md](BATCH3_BUSINESS_REPORTS.md),
[BATCH3_DOCUMENT_CLASSIFICATION.md](BATCH3_DOCUMENT_CLASSIFICATION.md),
[BATCH3_ENTITY_INTELLIGENCE.md](BATCH3_ENTITY_INTELLIGENCE.md),
[BATCH3_PRIVACY.md](BATCH3_PRIVACY.md),
[BATCH3_ANOMALY.md](BATCH3_ANOMALY.md),
[BATCH3_WORKSPACE.md](BATCH3_WORKSPACE.md) and
[BATCH3_COMPOUND_RETRIEVAL.md](BATCH3_COMPOUND_RETRIEVAL.md).
Some earlier documents describe status at their original preparation time;
this consolidated record supersedes their pending-acceptance wording.

## Architecture and scope

- Query plans describe intent, metadata, typed bounded actions/subquestions
  and clarification. Deterministic routing avoids unnecessary generation.
  Untrusted model proposals are validated; they cannot authorize tools.
- Hybrid BM25/dense/RRF and cross-encoder pipeline remains authoritative.
  Multi-query branches, validated decomposition, bounded corrective search,
  adaptive paths and explicit verified document references augment it.
  Source scope is immutable; no association is inferred from co-retrieval.
  Final excerpt selection minimizes irrelevant compound context without
  bypassing privacy checks. Citations are server-resolved and reauthorized.
- LangGraph delegates knowledge and explicit tool requests to validated
  workers. Tools: document_search, document_metadata, document_sections,
  spreadsheet_range, spreadsheet_aggregate, workbook_inventory, table_inspect,
  financial_analysis and the existing structured business analysis routes.
  MCP uses official SDK local stdio with five original read-only tools and
  authenticated local API, not a remote MCP service. Graph max 20 steps,
  max one tool call, default 90 seconds cooperative deadline and bounded
  concurrency. Durable PostgreSQL metadata binds exact action/user/tenant,
  lease, approval or rejection, cancellation, expiry and idempotency.
  It is not arbitrary native LangGraph checkpoint replay or autonomous
  multi-tool planning. Workflow inspector records metadata-only successful
  execution trace and terminal checkpoint status.
- Original immutable CSV/XLSX cell ranges, Decimal arithmetic and SHA-256
  provenance; sums, means, extrema, counts, grouped costs, margins, growth,
  expense ratios, budget variance and distribution. Explicit currencies,
  periods and column selection; no FX conversion, formula execution, guessing
  or unsupported LLM-generated numbers. Large ranges require approval.
- Contract/policy records expose exact source wording, differences, matching
  fields and missing candidates. Not proof a clause is absent or a legal
  compliance determination. Reports have private owner scope, retention,
  source access revalidation and JSON/MD/financial CSV export.
- Local ML inference uses immutable image-built trusted artifacts and
  version-specific human review; category/review never grants permission.
  Privacy detector blocks hosted sensitive payloads; no automatic privacy
  bypass. Masked JSON is not anonymization or visual PDF redaction.

## Measured advanced RAG evaluation

Dataset: meridian-advanced-v1 (13 fictional documents, 36 questions,
30 positive and six negative; 9 development and 27 held-out, including
22 held-out positives). Shared source corpus, not independent document-family
holdout. Document-level P@5/R@5/MRR@5; P@5 uses fixed denominator 5;
labeled evidence coverage is exact substring against reviewed labels.
Not comparable directly to Batch 2 chunk-level metrics. Measured against
the user's running containers, one warmup excluded, no load test.

| Held-out positive workflow (n=22 each) | P@5 | R@5 | MRR@5 | Labeled coverage | Mean ms | P50 ms | P95 ms | Mean evidence tokens | Mean corrections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | .2636 | 1.0000 | .9773 | 1.0000 | 157.10 | 147.27 | 226.27 | 887.95 | 0 |
| Multi-query | .2636 | 1.0000 | .9773 | 1.0000 | 248.95 | 244.60 | 366.60 | 896.64 | .9091 |
| Adaptive | .2636 | 1.0000 | .9773 | 1.0000 | 185.04 | 181.69 | 230.68 | 896.64 | .9091 |
| Corrective | .2636 | 1.0000 | .9773 | 1.0000 | 195.57 | 182.34 | 244.13 | 896.64 | .9091 |

All 30 positive cases had R@5=1 in each of these four modes. On seven
held-out compound questions, baseline and decomposition both had R@5=1,
P@5=.4, MRR=.9286, coverage=1; mean latency 177.94 vs 255.20 ms. Over all ten
compound questions the conservative coverage status was sufficient in 3/10
baseline vs 8/10 decomposition; decomposition used reviewed subquestions,
not automatic model planning. On two held-out linked/unlinked questions:
baseline MRR=.75 and mean context 1022 tokens / 207.39 ms;
decomposition MRR=1, 930 tokens / 278.47 ms; multi-hop MRR=1,
413 tokens / 255.46 ms. Multi-hop marked the unverified relationship partial
while verifying the linked case. This small cohort cannot establish a broad
advantage. Baseline was fastest with identical main-cohort recall.

Negative checks: both denied document scopes returned no evidence in both
tested workflows. No unauthorized candidate/branch or execution-limit
assertion failed. A36 was incorrectly marked sufficient by the retrieval
heuristic in baseline/corrective despite missing the requested clause;
an actual scoped hosted request correctly abstained. Five positive factual
queries and several compound queries received irrelevant heuristic status
despite labeled evidence retrieval. Improve coverage calibration on fresh
development cases, not by tuning this holdout. Do not call the heuristic
a confidence estimate or general entailment check.

### Actual hosted generation

Original three-question rubric: 2/3 passed, preserved unchanged.
A04 (unscoped Q2 revenue) blocked by sensitive-data detection, zero citations;
exact trigger was not verified. A27 answered both contract/policy
requirements with 2 authorized citations, 777 total tokens, 1283.23 ms
wall time; A31 abstained, 0 citations, 278.08 ms wall time. A04 blocked
wall time 495.23 ms. No unverified answer was produced.

Independent targeted follow-up (not a replacement for original rubric):

- A04 explicitly scoped to finance-q2: "Q2 revenue was INR 1000000. [1]";
  answered, 1 authorized citation, 455 input / 76 output / 531 total tokens.
- A36 explicitly scoped to supplier contract B: insufficient_evidence,
  0 citations, 458 input / 47 output / 505 total tokens; provider completed
  despite sufficient retrieval coverage classification. No fabricated notice.
- Both used actual Groq openai/gpt-oss-120b, with unchanged privacy gates.

### Routing, graph and deterministic finance

Ten deterministic intents correct (10/10); nine expected tool families
matched (9/10). The underspecified "Assess policy compliance" returned
policy_compliance intent but no tool because deterministic decomposition
required clarification. Preserve original scoring; not autonomous intent-to-
execution accuracy. Real MCP stdio discovery/aggregation and denied action,
durable action-bound approvals, expiry/rejection/cancellation, stale lease
recovery, double-claim fencing, idempotency and revoked-source denial passed
the existing live suites.

Financial rubric: initial failure was a mislabeled expected CSV row
(the Q3 records are rows 4 and 5, not rows 3 and 5). Corrected only test
expectations, including Q2 denominator rows 2 and 3, not production code.
Focused rerun passed all nine:

| Check | Result | Cells or HTTP status | Wall ms |
|---|---|---|---:|
| Q3 revenue | 360 INR | C4,C5 | 98.35 |
| Q3 expense | 240 INR | D4,D5 | 31.12 |
| Supplier cost | Atlas 72, Nimbus 168 INR | D4,D5 | 27.44 |
| Q2 to Q3 growth | 20% | C4,C5; denominator C2,C3 | 28.36 |
| Gross margin | 33.333…% | C4,C5,D4,D5 | 27.15 |
| Budget variance | -10 INR | D4,D5,E4,E5 | 27.66 |
| Mixed periods | Rejected | 422 | 20.03 |
| Foreign scope | Rejected | 404 | 18.90 |
| Zero denominator | Rejected | 422 | 22.78 |

Each successful test verified four graph steps, one tool call, numeric
result and original source identity/checksum/cells. Existing finance suite
also verified XLSX percent handling, invalid inputs and approved large
range sum 595. This is fixture-level numerical correctness, not validation
of arbitrary accounting policies.

## Model evaluations and identifiers

Runtime: BAAI/bge-small-en-v1.5 revision
aa8f8b060edb00e03bfdd08813a2949946c8ba55; cross-encoder/ms-marco-MiniLM-L6-v2
revision 233902d25c440f23af6f7d6e94d2946bac0bee0a; Groq
openai/gpt-oss-120b. Hosted model revision not returned. Provider gateway
also supports configured Gemini and local OpenAI-compatible generation;
no claim all are simultaneously enabled or equally evaluated.
LangGraph 1.3.4 and MCP 1.29.0 verified in Group 3C.

Classification: meridian-classification-v1, 288 synthetic documents from
72 grouped source families; train/validation/test 144/48/96.

| Model | Validation macro F1 | Test accuracy | Test macro F1 | Warm p95 ms |
|---|---:|---:|---:|---:|
| TF-IDF logistic (selected) | .2972 | .7083 | .6652 | 4.214 |
| TF-IDF linear SVM | .2417 | .7083 | .6697 | 2.774 |

Selection was by validation, not held-out test. Accepted subset coverage
44.79%, accepted accuracy 95.35%; score margin is not probability.
Incident-report recall was zero on this holdout. Initial selected build
ID meridian-classification-v1:tfidf_logistic:8533827d90484240; later
registry screenshot showed rebuilt identifier bcc59c1a5930eaf1.
The actual current ID/metrics are captured in the evaluation JSON and
registry, not assumed constant across rebuilds.

NER: spaCy en_core_web_sm 3.8.0 and stratum-enterprise-ner:1.
Exact-span F1=1 on seven synthetic examples (20 TP, 0 FP/FN).
Live source offsets and persisted review verified. Screenshot showed
overextended organization candidates; tiny benchmark is not real accuracy.
Privacy: stratum-privacy:1 local NER/rules, synthetic F1=.8, recall=.769;
missed obfuscated email/name and false positive government-ID candidate.
Hosted source/query blocks, unchanged original, masked JSON, ACL and
clean hosted generation verified. No complete DLP or anonymization claim.

Anomaly: stratum-financial-synthetic-v1, seed 42, 120 days,
691 scored rows (402 train/136 validation/153 test), 30 warmup rows,
18 positive test rows; stratum-ap-features-v1. Chronological split,
prior-only features and threshold/model selection on validation.

| Model | Validation F1 | Test precision | Recall | F1 | ROC AUC | FPR |
|---|---:|---:|---:|---:|---:|---:|
| Robust statistics (selected) | .8182 | .6250 | .5556 | .5882 | .8809 | .0444 |
| Isolation Forest | .6207 | .4545 | .5556 | .5000 | .8078 | .0889 |

Model IDs stratum-financial-synthetic-v1:robust_statistics:c724c971949b5ad1
and stratum-financial-synthetic-v1:isolation_forest:75098ed2974751f8.
Test scoring latency .0004 and .0483 ms/transaction respectively, excludes
feature construction, I/O and API. Robust TP10/FP6/FN8/TN129; Isolation
Forest TP10/FP12/FN8/TN123. Scores require review, not fraud probabilities.
Actual inference and review isolation verified.

## Resource measurements

Docker snapshots during F2 on 4-CPU WSL development environment (MiB):

| Service | Before | After | Limit |
|---|---:|---:|---:|
| Backend | 273.6 | 276 | 650 |
| PostgreSQL | 46.51 | 49.88 | 320 |
| Frontend | 526 | 529 | 780 |
| Inference | 237.1 | 257.7 | 900 |
| Qdrant | 45.59 | 51.16 | 320 |
| Redis | 11.44 | 11.4 | 100 |
| Worker | 255.9 | 256.1 | 600 |

Totals approximately 1396 and 1431 MiB (1.36 and 1.40 GiB).
Snapshots, not peak load memory or production capacity; no load test.

## Acceptance evidence and security

- 80 backend tests (12.139 s), three evaluator arithmetic/label tests,
  frontend TypeScript passed. Five initial integration suites passed,
  sixth passed targeted corrected-label rerun. No claim all passed in
  the first invocation. No need to rerun unchanged groups.
- Real scopes: tenant/private retrieval candidate exclusion, explicit
  scoped retrieval, branch/correction/context limits, original source
  access checks, model-output/citation validation, workflow owner denial,
  action mutation denial, spreadsheet formula/schema/ACL rejection,
  MCP foreign denial, report export revocation, source deletion,
  synthetic injection distractor and PII blocking. Security checks are
  scenario-based, not exhaustive pentesting; comprehensive adversarial,
  concurrency, secret management and dependency evaluation remains Batch 4.
- User-run original evidence at ignored
  data/evaluation/batch3-20261221T035215Z-ad0fe9/advanced.json and
  data/evaluation/batch3-integration-20261221T035328Z-17f3c6/integration.json.
  Original integration failure record remains intact; financial rerun
  and hosted follow-up are documented above. Do not rewrite raw history
  or commit generated data, credentials, venv, model artifacts or logs.
  Reproduce using scripts/batch3f2.sh --generation; local-only without flag.
  Protocol: [BATCH3_FINAL_EVALUATION.md](BATCH3_FINAL_EVALUATION.md).

## Schema and Git checkpoints

Batch 3 migrations: 0006_provider_budgets, 0007_agent_executions,
0008_business_reports, 0009_document_classification, 0010_document_entities,
0011_anomaly_reviews, 0012_workflow_trace. All applied in user runtime.
F2 adds no migration, model dependency or production code.

Actual remote main feature commits before this closeout:
51970d0 query intelligence; 7a6c9d2 advanced retrieval/provider;
09377c1 citation grounding; e13d776 LangGraph/approvals/MCP;
17fc8f4 finance; 3e61b35 contracts/reports; ecacbcc document classifier;
492438e NER; cbd45eb privacy; 12cba5e anomalies;
161f3a9 integrated workspace/compound retrieval.
The exact closeout commit is assigned by Git after staging and pushing.
See docs/evaluation/BATCH3_FILE_INVENTORY.md for actual staged
name-status inventory from pre-Batch-3 base 21d0b2a.

## Deferred and Batch 4 starting point

Core Batch 3 acceptance completed in the scoped local environment. No core
acceptance blocker remains after the targeted checks; benchmark quality
weaknesses remain open, as documented above. Preserve safe abstention and
privacy denial; do not weaken guardrails to improve apparent accuracy.
Independent labeled datasets, model semantic entailment, general agent
autonomy, comprehensive adversarial testing, end-to-end load/peak memory
tests and richer telemetry are not yet verified. Optional HyDE, transformer
comparison/fine-tuning, LoRA/PEFT/QLoRA, quantization, external A2A and extra
observability stacks are deferred. Some optional capabilities may have
disabled code paths, not benchmarked releases.

Batch 4 starts from the pushed F2 closeout commit on main: comprehensive
evaluation on fresh datasets, observability/correlation and actionable
failure categories, security/injection/tenant regression and performance
optimization. Batch 5 covers full frontend/UX polish; Batch 6 deployment,
release and production readiness. Wait for approved Batch 4 prompt before
starting. Do not silently expand scope or load new heavy models.
