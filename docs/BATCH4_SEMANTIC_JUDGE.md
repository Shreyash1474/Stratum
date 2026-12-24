# Batch 4B.4A — Controlled semantic judging and prompt comparison

## Scope and boundaries

This is the first part of 4B.4. RAGAS is a separate follow-on experiment:
inspect the installed pinned package API and resolve dependencies in isolation
before implementing its adapter. This group contains no RAGAS scores and does
not rename custom metrics as RAGAS. Agent-task, contract-extraction specific
judge evaluation belongs to the subsequent business/agent benchmark group.

Five source-checked synthetic development cases are taken from the existing
completed 4B.3 initial and recovery runs, including four substantive answers
(three factual, one conflicting) and one missing-information abstention.
A consent-blocked response is not judged as factual output. No held-out cases
are touched, and no system answer is regenerated.

## Controlled judge

The local Compose operator module is not an HTTP API or tool-enabled agent.
It accepts only a registered synthetic dataset whose exact bytes match its
stored checksum, and completed verified per-case rows. It checks every
archived context against the frozen organization-visible fixture text,
document version, and selected scope, and verifies citations against the
archived supplied evidence. The actual response and actual retrieved contexts
are passed without replacing answers with the reference facts. Only known
synthetic fixture source anchors are supplied as independent reference facts.
No credentials, live documents, tenant identity, UUIDs or model identity
are included in the judge prompt.

Explicit hosted consent is required. Existing Provider configuration,
outbound privacy v2, request reservations, daily budget and model allowlist
behavior apply. No fallback or transport retry is enabled in this operator.
The configured generation model is used by default; optional operator
STRATUM_JUDGE_MODEL overrides the model only within the configured provider
if the backend environment provides it. Same-model / same-family bias is a
limitation, not independence. No tool execution or hidden reasoning output
is required. Strict JSON validation rejects unknown categories, out-of-range
scores, duplicate/missing claim ordinals and invented evidence numbers.

Six independently scored categories (0, 1, 2): correctness, faithfulness,
completeness, relevance, citation support and instruction adherence.
Faithfulness and citation support are not applicable (-1) for no-claim
responses, and excluded rather than treated as perfect. Claim labels:
supported, partially supported, unsupported, contradicted, not independently
verifiable. These are model assessments, not proven truth.

## Experiment

14 judge operations, serial, no answer regeneration:
- Five actual cases with judge-v1, then five with judge-v2.
- Exact repeat of G001 with judge-v1 (one paired repeat).
- G008 with reversed context and citation presentation order (one probe).
  This tests evidence-order sensitivity, not pairwise answer-order bias.
- Two deliberately modified controls derived from G001: known wrong amount
  and unsupported legal conclusion. These are not actual system answers and
  are never aggregated with the actual-answer profiles.

Prompt versions differ only in the second variant's explicit source and
verbosity emphasis. No production prompt changes or automatic winner
selection. The frozen source catalog hashes existing query, generation,
assessment, HyDE, tool and clause-selection templates and their schema
source; dynamic prompt additions are reflected by the module source hash.
The judge versions are separately checksummed with exact output schemas.
The runtime model and prompt version are recorded per evaluation attempt.
Historical source is recoverable via Git, and the original judge variant is
retained; there is no production UI for runtime prompt switching.

Metrics: normalized category scores, distributions, supported/unsupported/
contradicted claim ratios, categorical percentage agreement and Cohen kappa
(null at degenerate chance agreement), paired ordinal score differences,
percentile bootstrap intervals where n>1, token counts, reserved requests,
and latency. Pricing is only calculated if operator-supplied per-million
input/output rates are both provided and usage is complete. No fabricated
price or score. Same-model judging is reported explicitly. Controls are
source-checked synthetic labels, not independent human judgments; the small
cohort cannot establish judge reliability, verbosity bias or family preference
at population scale. The second prompt's wording is not proof of bias reduction.
Deterministic grounding results remain authoritative for structural validity.

Each distinct profile persists in the existing PostgreSQL evaluation store.
Original 4B.3 records remain unchanged. Local report contains separate
profile summaries, paired prompt comparisons, repeat / order probes,
control labels and source-run provenance. Execution acceptance requires
all calls to complete and validate; measured quality is reported separately
and never silently forced to pass. Provider errors block acceptance.

Status: verified through initial hosted execution and targeted recovery.

## Initial live execution — 2026-12-24

Matrix 5c667db8-76bc-442e-93c8-6abdc0ee797b: 12 of 14 hosted
operations validated; both G004 no-claim abstention judgments returned
judge_schema_validation. The exact rejected field is not known because
raw invalid model responses were not retained. The initial acceptance
assertion correctly failed.

Across the four substantive actual-answer cases, both prompt variants
scored 1.0 in each normalized category (five claims labeled supported
per profile). Both altered controls were correctly labeled contradicted
and unsupported, respectively. A one-case repeat had identical claim
labels (n=1; kappa undefined). For G008, reversed context presentation
retained identical claim labels (n=2), but correctness, faithfulness and
completeness each fell from 1.0 to 0.5. This is a sensitivity observation,
not proof of systematic positional bias; stochastic variability is not
ruled out. Same-model judging was true. Fourteen requests were reserved;
cost was not measured.

## Targeted abstention recovery

The versioned abstention variants ask for the four applicable scores only.
The validated zero-claim output receives server-owned empty claims and
-1 for faithfulness and citation support. Applicable scores remain model
judgments, including zero or partial scores. Validation rejects any
attempt to supply inapplicable fields and any use on a substantive answer.
The frozen v1 prompt catalog is retained; v2 records the new variants.
Future matrices select the abstention variants only for G004.

The recovery operator checks the original report against every persisted
profile and verifies its original prompt checksums and source-run
provenance before executing only the two failed operations. Separate
persistent retry runs and a new report preserve all original results.
Combined summaries explicitly mix original successful rows and new
abstention variants; they are not a fresh full paired run. Live recovery verified both operations on 2026-12-24.


## Verified targeted recovery — 2026-12-24

- Recovery report: 417b8282-b656-462e-883b-419714fa7ba9.
- Ten semantic judge tests passed.
- Eleven frozen prompt catalog entries verified.
- Original execution: 12 passed, two schema errors.
- Targeted recovery: both abstention judgments passed.
- All 14 planned operations verified across initial and recovery runs.
- Sixteen total hosted requests, including the original failures.
- Both abstention variants scored 2/2 in all applicable categories.
- Faithfulness and citation support excluded as not applicable.
- Original reports and successful judgments preserved.
- No production prompt changes or held-out model selection.
- Same-model judging and observed context-order sensitivity remain limitations.

These are small synthetic development-cohort results, not independent
human validation or evidence of production-level accuracy.
