# Batch 4B.4B — RAGAS evaluation

Status: implementation and user-machine dependency/API preflight; live
adapter and actual metric evaluation pending.

RAGAS 0.2.15 was installed in a dedicated Python 3.12 environment outside
the repository. User-machine preflight imported all five metric classes,
reported no broken requirements, and measured 576 MB environment size.
No GPU or PyTorch dependency was installed. The exact resolved dependencies
are captured from the environment for each run. No application requirements
or production prompts are changed.

## Execution design

The actual RAGAS Faithfulness, ResponseRelevancy,
LLMContextPrecisionWithReference, LLMContextRecall and AnswerCorrectness
classes compute the scores using their own algorithms. The source cohort is
G001, G002, G003 and G008 from verified original/retry grounding runs.
The independently source-checked reference facts are joined as the reference;
the response and retrieved context are the archived actual values.
G004 is excluded: no reference answer or substantive claims. No held-out
tuning, new answer generation, or private document evaluation.

RAGAS runs outside the backend. A trusted local Compose operator (not HTTP)
uses the existing archive validation, source hash, local BGE ONNX embedding
inference and hosted provider gateway. The host operator is privileged and
responsible for constructing RAGAS prompts from the verified fixture; this
is not a sandbox for arbitrary untrusted host code. Provider credentials
stay in the backend. Privacy detection, daily request reservation, context
budget, provider model check, no retries/fallback and explicit hosted
consent are retained. The executor additionally bounds requests and stops
on unknown accounting. The embedding adapter is local and distinguishes
query from passage encoding. No direct third-party client or telemetry
is used by the adapters.

RAGAS metric instructions and output models are preserved, but upstream
few-shot examples are removed because they include person names which
would conflict with the production privacy gate. This is an explicit
no-example prompt variant (not stock default prompt settings). The
resolved prompt/schema hashes, package versions, model revision, code
hashes and image identity are recorded. The judge uses fixed zero
temperature; answer relevancy requests three completions, obtained
serially, potentially identical. JSON repair prompts outside the known
metric instructions are refused rather than silently inventing data.
If the privacy filter blocks any prompt, the failure is recorded; there
is no special privacy bypass.

Each case result records actual metric values, latency, provider request
counts and available token usage, plus a descriptive comparison with
the persisted custom baseline judge. RAGAS metrics and custom ordinal
scores have different definitions and are not interchangeable.
No fabricated numeric score substitutes for errors or NaN values.
The report excludes errors from score distributions, preserving them
in individual rows. Same-model judging remains a limitation.

Begin with a no-hosted-request live adapter preflight and one substantive
case before extending the cohort. The remaining daily budget must cover
the explicit cap. Completion requires every selected metric to produce
a valid numeric result, not to achieve a chosen quality threshold.

## Initial live case and targeted structural recovery

G002 run a47579cc-7fbc-4080-a41f-bb677c86ee04 executed
all five metrics. Answer relevancy returned 0.9528945319856686. The other
four metrics were privacy-blocked, not zero scores. Six provider requests,
2245 input and 613 output tokens were reported. The original run and
its errors remain preserved.

A zero-hosted-request diagnostic identified PERSON false positives on
RAGAS template/schema terms (defs, ref, Verdict, Fp) and the fixed input
key ground_truth, not on the synthetic document facts. The new structured
transport version round-trips the actual RAGAS rendering through its
input model and rejects non-matching renderings. The backend allowlists
exact installed prompt and output-schema checksums and fixed input-field
names. Only those static template elements become system instructions;
every dynamic input value, including generated intermediate statements,
remains in a JSON array passed through the existing privacy detector.
Dynamic nested mappings are rejected rather than promoted to instructions.
No change to the general outbound privacy policy, NER or rule detector.

The updated adapter tests check the installed prompt round-trip and
backend allowlist; a live privacy smoke test rejects sensitive dynamic
values and unknown field names without making a hosted request.
The recovery command verifies the original report and its persistent rows
and retries only privacy-blocked metrics. The successful old relevance
score is kept, not recomputed. Combined results explicitly identify
the original and recovery run IDs and different transport variants.
Live recovery is pending.

## Live recovery and provider throttling — 2026-12-24

G002 recovery 3cc084d7-a4ee-4b18-bfec-6e272550ccec succeeded
on all four privacy-blocked metrics; the original relevance score
was preserved. The dynamic email/person regression and static-key
check passed without hosted requests. The combined G002 results are
faithfulness 1.0, relevance 0.9528945319856686, context precision
0.9999999999, context recall 1.0, correctness 0.9776875457461427.
The recovery used 7 reserved requests and 3074 reported tokens.

The next live run 6609f879-e0a2-4d79-8e39-722b7561ea62
completed all five G001 scores (1.0, 0.9280110596330796,
0.9999999999, 1.0, 0.99159306858821 in metric order).
G003 context recall passed at 1.0. Nine other metric attempts
were rate-limited by the provider. The run reserved 28 requests;
18 calls reported token usage, totaling 7632 tokens. The exact
provider-side rate-limit window is unknown. No quality score is
assigned to throttled attempts.

The operator now stops transport on the first rate-limit or daily
quota error, including retries from inside an individual metric.
It persists the partial rows, records a stop reason, exits with a
temporary-failure status and can resume just the explicitly retryable
or not-yet-executed planned metrics after the provider permits requests.
Recovery verifies the persistent report, model, embedding, source and
prompt inventory. Existing successes remain unchanged. No provider
fallback, request-limit increase or automatic retry storm is introduced.


## Partial benchmark checkpoint — 2026-12-24

- Genuine RAGAS 0.2.15 integration operational.
- Sixteen of twenty planned metric evaluations completed.
- Privacy-safe structured prompt transport verified.
- Provider rate-limit pause and targeted recovery verified.
- Four G008 metrics remain pending provider capacity.
- Final benchmark completion not yet claimed.
- Total hosted request reservations: 54.
- All original attempts and recovery reports retained.

| Case | Metric | Actual score |
|---|---|---:|
| G001 | faithfulness | 1.000000 |
| G001 | answer_relevancy | 0.928011 |
| G001 | llm_context_precision_with_reference | 1.000000 |
| G001 | context_recall | 1.000000 |
| G001 | answer_correctness | 0.991593 |
| G002 | answer_relevancy | 0.952895 |
| G002 | faithfulness | 1.000000 |
| G002 | llm_context_precision_with_reference | 1.000000 |
| G002 | context_recall | 1.000000 |
| G002 | answer_correctness | 0.977688 |
| G003 | context_recall | 1.000000 |
| G003 | faithfulness | 1.000000 |
| G003 | answer_relevancy | 0.882994 |
| G003 | llm_context_precision_with_reference | 1.000000 |
| G003 | answer_correctness | 0.212768 |
| G008 | faithfulness | 1.000000 |

### Evaluator disagreement

G003 asks for the encryption requirement under POL-SEC-084.
The reference requires encryption at rest, and the actual answer
correctly states that same requirement with a source citation.

The custom judge returned correctness 1.0, while RAGAS returned
answer correctness 0.2127683490898168. RAGAS faithfulness was 1.0.
The discrepancy demonstrates evaluator sensitivity. Intermediate
classifier outputs were not retained, so the precise cause is not known.
The low score remains preserved without adjustment.

Four outstanding evaluations will resume from report
778f0994-3db3-4ce5-bb77-b45c5bed6a3f after provider capacity returns.
