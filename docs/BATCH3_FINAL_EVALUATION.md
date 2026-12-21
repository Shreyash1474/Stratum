# Batch 3 F2 — consolidated evaluation protocol

Prepared after the user-run Group 3F1B acceptance and push to remote main
`161f3a9`. This is a measurement harness, not a prefilled results report.
No changes to production retrieval, models, data-access policies or UI.
No new dependencies, migration or Docker image build.

## Reproducible dataset and comparisons

- Versioned `evaluation/advanced_questions.json`: 13 fictional text sources
  (10 business documents, one injection/PII distractor, one private and one
  foreign document). 36 questions, 30 positive (20 single, 10 compound) and
  six negatives (four unsupported and two denied scopes). Nine development
  cases and 27 held-out cases; split fixed before this run. These are
  source-reviewed synthetic labels, not an independent real-world test.
  The same corpus is shared across splits, and several related questions
  share documents; do not interpret the split as document-family holdout.
- Baseline is existing hybrid + rerank context selection with no advanced
  branches; compare multi-query, adaptive and corrective on all positives.
  Compare decomposition using reviewed standalone subquestions against the
  same ten compound questions. This isolates retrieval from the planner,
  unlike automatic model-generated decomposition. Compare multi-hop on two
  explicit contract-policy questions (linked vs unlinked). No link is inferred
  from co-retrieval. Optional HyDE remains off.
- Compare deduplicated selected-document P@5 (fixed denominator 5), R@5,
  MRR@5 and labeled evidence substring coverage. These are document-level
  metrics and are not directly comparable to Batch 2 chunk-level metrics.
  Other sources that contain supporting facts but lack reviewed labels are
  counted as nonrelevant. Negatives are reported separately; heuristic
  coverage is not actual answer abstention. Model ID, tokenized evidence
  size, mean/P50/P95 server retrieval latency, wall time, branch count,
  corrective attempts and links are recorded. Workflow execution order
  rotates, one warmup is excluded. Not a load test.
- Optional `--generation`: three actual provider questions (Q2 revenue,
  linked contract/policy, unsupported) with expected document citations,
  authorized preview access, exact-term checks and abstention. The rubric
  is deliberately limited; a formatting difference may fail and a correct
  term alone does not establish semantic entailment. Records actual provider,
  usage and latency. Provider errors, incomplete answers and failed rubrics
  are reported, never converted into successful scores. Prior F1B real
  hosted independent contract-policy acceptance is already verified.
- Hard constraints: no unauthorized candidate IDs in any branch/result,
  exact scope, bounded branch count/corrections and context budget.
  Failure stops the run. Low quality metrics are measurements, not security
  or correctness passes. Do not optimize on the held-out labels.

## Workflow and financial evaluation

The benchmark additionally records ten deterministic intent and tool-family
routing checks (not autonomous tool execution accuracy). A separate runner
executes existing reviewed live integration scenarios: LangGraph/MCP,
durable approvals, cancellation/expiry, recovery and revocation; finance
including exact arithmetic, source cells, unsafe formulas, mixed currencies,
missing/duplicate data, grouped output, approved large ranges;
contract/policy comparison and report ACLs. The new independently reviewed
ledger has per-case results and graph latency for revenue 360, expenses
240, supplier costs 72/168, growth 20%, margin 1/3 expressed as percent,
variance -10, mixed period rejection, foreign access denial and zero
denominator rejection. Each suite's elapsed time, checks, exit code and
failure category/log are recorded. These cases do not measure general
agent autonomy. Generalized multi-tool chaining is not claimed.

## Running and interpreting

With the existing verified F1B services running:
`bash scripts/batch3f2.sh --generation` (omit flag for local-only).
Runs the evaluator tests, existing backend suite once, frontend type check,
then benchmark and six focused integration scripts. No image rebuild.
The previous targeted live classifier/entity/privacy/anomaly acceptances
are not repeated or retrained; actual current ML registry metadata is
captured. Docker memory snapshots at start/end are not peak memory.
Results under ignored `data/evaluation/batch3-*/advanced.json` and
`data/evaluation/batch3-integration-*/integration.json`; log files are
fictional test evidence and are not committed. Synthetic accounts remain;
test documents/conversations are removed using the established smoke-test
cleanup pattern. Use no real confidential documents. The benchmark itself
does not use other projects' services or remove Docker volumes/cache.

The final consolidated project-state and measured results must be updated
after the user-run output is available. This patch deliberately does not
modify `docs/PROJECT_STATE.md` because the actual user's earlier file differs
from the patch-generation mirror. Remaining limitations and deferred
optional experiments will be recorded in that final status. Comprehensive
security, independent evaluation, observability and load testing remain
Batch 4 work; visual polish Batch 5; production deployment Batch 6.
