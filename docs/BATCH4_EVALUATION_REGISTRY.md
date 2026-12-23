# Batch 4A — evaluation registry and execution foundation

## Scope and evidence

Three frozen, synthetic dataset entries (49 legacy retrieval, 36 advanced,
77 supplemental) contain 162 cases. The 77 additional cases contain 60
source-authored factual/identifier checks, 6 cross-document comparisons,
4 missing-data probes, 3 authorization probes, and 4 routing probes. The
new cases are source-checked synthetic labels, not independently human-reviewed
or real enterprise data. Historical labels are unchanged. No measured quality
is claimed here until live acceptance runs.

The new cases use disjoint source groups across development (25), validation
(25), and held-out (27). Historical datasets keep their original splits.
The public benchmark and LLM-assisted proposal generator are not delivered
in this checkpoint. The legacy retrieval evaluator remains a separate
executable because it has chunk-level labels and a generated file corpus.
The unified runner supports advanced and supplemental datasets; subsequent
groups integrate generation, business-tool and ML adapters, richer metrics
and adversarial cases. Registry size is not equivalent to coverage of all
requested capabilities or a completed benchmark.

## Design

- evaluation/registry.json: immutable version metadata, counts, split
  assignments, SHA-256 of exact files, provenance designation, limitations.
- evaluation/enterprise_v1.json: supplemental fictional operational records
  with explicit questions, evidence strings, source versions, expected values,
  authorization, adapter, and rubric. Reference values are source-derived
  labels; evidence metrics are not semantic answer grading.
- scripts/eval_registry.py: fail-closed checksum, ID/count/split, duplicate
  question and source-reference validation.
- scripts/evaluation_run.py: single-host operator runner, sequential calls,
  explicit workflow and retrieval mode, timeout, durable case attempts,
  cancellation at safe boundaries, pause/resume and failed-case reruns.
- Migration 0013: dataset, run, attempt and experiment tables. Operator
  commands run inside the backend container, not via a tenant-accessible
  API. No new services or dependencies. No private documents or prompts
  from the user's account are used by this harness.
- scripts/evaluation_registry_smoke.py: live development-only cohort;
  no hosted generation. Tests matched comparison without requiring one
  algorithm to win, and verifies no unauthorized result in the retrieval trace.

## Operator usage

    python3 scripts/eval_registry.py
    python3 scripts/evaluation_run.py registry
    python3 scripts/evaluation_run.py run --split development --max-cases 2
    # Copy RUN_ID and repeat the exact original configuration:
    python3 scripts/evaluation_run.py run --split development --resume RUN_ID
    python3 scripts/evaluation_run.py run --split development --resume RUN_ID --rerun-failed
    python3 scripts/evaluation_run.py report RUN_ID
    python3 scripts/evaluation_run.py compare BASELINE_ID CANDIDATE_ID --name "Comparison"

Use --case E001 (repeatable), --category factual, --mode lexical,
--workflow baseline, or --dataset meridian-advanced-v1.
All configuration except pause/rerun controls must match exactly on resume,
including running backend/inference images and git commit. Ctrl+C requests
cooperative cancellation after the current operation; a request already
accepted by the server may still finish after the client times out.
The single host file lock prevents two operator runners in this checkout;
do not run the CLI concurrently from another checkout. Synthetic accounts
remain locally, as with existing smoke tests; created documents are cleaned
up in finally. Abrupt machine termination may leave synthetic fixtures
requiring operator cleanup. Resume recreates an isolated synthetic collection
with the same labels, not the same document UUIDs. Local container memory
snapshots are point-in-time observations, not peak usage.

The case attempt log stores metrics and outcomes (not raw document text).
Missing-data retrieval checks are diagnostic, not an assertion of generation
abstention. A run may complete with failures; its quality is separate from
execution status. The comparison persists paired cohorts and differences,
does not automatically select a configuration, and rejects incomplete cohorts.
The CLI persists per-case results; full report artifacts, historical aggregate
metrics and dashboards will be expanded in subsequent groups.

## Split discipline

Tune on development, choose candidates on validation, perform final acceptance
once on held-out. Do not optimize to held-out results. If test cases inform
a change, record contamination and version the held-out set. Frozen checksums
prevent accidental edits, not a malicious repository owner changing both
the file and its hash; registry persistence adds a second version check.
Synthetic evaluation can be overfit, has selection bias and does not establish
real-world accuracy. Optional source fields (pages, sheets/cells, conversation
history, numeric tolerances and tool traces) need populated ground truth from
the corresponding later specialized adapters, not invented values.

## Acceptance

Run bash scripts/batch4a.sh in the project's WSL checkout. It performs
focused local checks, a cached backend-only build, migration, then real
development-case retrieval, denial, routing, resume and paired persistence.
Do not run the whole benchmark or send hosted requests yet. Update project
state and feature tracker only after live evidence; commit and push to main.
