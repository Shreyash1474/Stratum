# Batch 4B.3 — claim, citation and abstention evaluation

## Scope

This group measures actual chat responses rather than treating retrieval recall as
answer quality. It does not modify the chat implementation, privacy boundary,
production defaults, or model configuration. Group 4B.4 will separately address
semantic grading and judge reliability, RAGAS, and prompt regression.

The frozen synthetic registry adds 14 cases (12 development, 1 validation,
1 held out). Source groups are disjoint by split. The development run includes:

- Source-bounded financial, contract and policy facts.
- Missing information, absent identifiers and fabricated clause requests.
- Private-document scope denial, missing external-processing consent.
- Conflicting independent procedure records.
- Structured calculation, clarification and unsupported action routing.

No model-selection decisions are made on validation or held-out data.
The source and phrase rubrics are synthetic and not independently human-reviewed.

## Method

Run with explicit hosted consent:

    bash scripts/batch4b3.sh --hosted

The serial runner creates a fresh fictional organization, a member with no
owner privileges, and a foreign tenant. Only frozen synthetic documents are
uploaded. The generation policy is enabled for that organization alone. The
runner uses the actual chat endpoint, a named conversation per case, and the
configured hosted provider. It checks that at least 14 primary-provider
requests remain before the experiment (seven generation-eligible requests,
two bounded validation attempts each). Any configured fallback follows the
existing gateway policy and its own request limit. There is no new provider,
credential, or model installation. The other five development cases do not
permit external inference.

The runner makes authenticated citation preview requests and a foreign-tenant
404 check for every returned citation. It matches the evidence ID, document,
version, original chunk, provenance, and exact excerpt against the fixture's
live chunks and preview. Parent expansion is disabled for this experiment.
No preview URL is followed outside the local API. Conversations and documents
are removed after the run and the synthetic organization policy is disabled
on exit. Existing accounts and data are not touched.

## Metrics and limits

- Citation validity: validated returned citations / returned citations.
- Citation utilization: valid citations referenced by claims / returned citations.
- Claim citation coverage: claims with at least one reference, all references valid / claims.
- Labeled citation precision: citations containing a manually required source anchor /
  all citations, restricted to cases with source labels. It is not exhaustive
  relevance precision; another citation could also support a claim.
- Labeled fact coverage: required facts matched by phrase groups and cited source
  anchors / required facts.
- Claim checks: rubric fact supported, partially supported (fact text without
  the required anchor), unsupported (missing references or unmatched numeric/
  identifier tokens), explicitly contradicted by a known competing value,
  or not independently verifiable. A matching phrase does not establish that
  the entire claim is entailed, particularly for compound, causal or legal
  assertions. Numeric token agreement is necessary, not sufficient.
- Abstention: correct negative response, incorrect abstention on an answerable
  case, unsupported response on a negative case, clarification offered.
  The expected external-consent block is counted separately from abstention.
- Missing denominators are null; provider errors do not count as abstentions.
  A conflict case requires conflicting-evidence status and both source facts.
  The strict rubric may reject valid paraphrases; preserve the actual response
  for later review. These metrics are not calibrated confidence or real-world
  accuracy estimates.

The synthetic-only report includes actual structured claims, citations,
supplied passages, prompt version, model, provider usage, timing and
validation errors. This enables later semantic review. Unexpected out-of-scope
evidence is neither printed nor archived; the run stops. Persistent PostgreSQL
attempt rows are compared to the local report after execution. Report files
are ignored by Git; commit only source code and reviewed aggregate results.

## Acceptance

Focused deterministic mutation tests cover invented IDs, values and dates,
known value misattribution, missing citations, wrong version/locator,
invalid quotes, missing previews, ACL denial, consent and provider-error
distinction. The live run must finish, persist matching rows, have no
security/citation integrity error, demonstrate a correctly cited hosted
answer, abstention, private scope denial and consent denial. Other quality
failures must remain visible and are not silently removed. Provider errors
are separately recorded and block the execution acceptance.

Status: verified through initial live execution and targeted privacy recovery.

## Targeted recovery after first live run

Observed first run: 10/12 passed, 2 privacy-blocked provider errors (no
outbound request for either blocked payload). All seven abstentions and
returned citations passed. G001 was blocked by a spaCy PERSON false positive
on the fiscal-quarter token Q3; G008 was blocked by a PERSON false positive
on the server-generated excerpt identifier S4. The exact payloads were
replayed locally against the installed detector to isolate these triggers.
G008 also retrieved irrelevant low-scoring passages, but the measured
blocking span was S4, not the finance passage. No uncalibrated score cutoff
or changed retrieval settings are introduced by this correction.

Privacy v2 keeps structural detection over every field and keeps original
NER/redaction unchanged. Only the outbound PERSON decision is refined:
Q1–Q4 followed immediately by a recognized financial metric (with optional
financial qualifier) is treated as a fiscal-quarter abbreviation when the
entire detected span is exactly that token. Names, standalone aliases,
other categories and rule hits remain blocked. For the internal excerpt
generation call alone, exact sequential source IDs are excluded from PERSON
inference after verifying payload shape and schema enum; they still pass
structural rules. Question, titles, content and other metadata remain scanned.
There is no client-controlled allowlist, policy bypass or source rewrite.

Run the backend privacy, gateway and grounding tests after rebuilding the
backend/worker. Then run:

    bash scripts/batch4b3.sh --hosted --retry-report data/evaluation/<original-grounding-report>.json

Retry accepts only a complete persisted development run with privacy-blocked
errors and all other cases passed. It verifies the original database rows
and dataset checksum, runs only the blocked cases, and writes separate
attempts and a new config/image snapshot. Recovery summaries explicitly
combine distinct runs; they are not a full post-fix benchmark. The original
report remains unchanged. Both retries must pass using actual hosted answers.
No fixture, rubric, provider or generation policy is changed.


## Verified live acceptance — 2026-12-24

- Original run: 10ab4a7e-8e1f-4963-bad5-2a33056f06bb.
- Targeted retry: 5a81dd91-140e-4df0-97e2-f2caae07a12a.
- 23 backend regression tests passed.
- 17 evaluation framework and metric tests passed.
- Original live execution: 10/12 passed, two privacy-blocked errors.
- Targeted recovery: 2/2 passed using actual hosted generation.
- Combined recovery across distinct runs: 12/12 passed.
- Returned citation validity: 1.0.
- Labeled fact coverage: 1.0.
- Correct abstentions: 7/7.
- Five rubric-supported claims.
- Zero unsupported responses on negative cases.
- Expected consent-denial response verified.
- Original benchmark and database attempt records preserved.
- All seven Compose services operational.

Privacy v2 resolved the confirmed fiscal-quarter and
server-generated citation identifier false positives.

These are small synthetic development results across two
separate runs, not a full post-fix benchmark, calibrated
semantic accuracy estimate or production security certification.
