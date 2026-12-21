# Group 3E.2B — sensitive-data detection and privacy

## Scope and design

- Existing authorized parsed sections are processed locally by bounded regex
  rules (email, labelled phone, international + phone, labelled government ID,
  Aadhaar/PAN/SSN-shaped candidates, labelled bank account/IBAN, Luhn-valid
  13–19 digit card candidates, configurable labelled custom IDs), plus the
  existing pinned spaCy en_core_web_sm 3.8.0 PERSON recognizer.
- Every hit has an end-exclusive character span; overlapping spans are merged
  for redaction so partially intersecting evidence is never left exposed by
  overlap resolution. Same-type contained matches are deduplicated. Different
  types may overlap, so counts are detections, not unique people.
- No new dependencies, model downloads, or migration. Privacy preview/export
  are derived on demand. Original files, parsed sections, and retrieval index
  remain independent and unchanged. No destructive replacement.
- POST /api/v1/privacy/{document_id}/preview and /export accept a nonempty
  selected types list; GET /api/v1/privacy/policy advertises supported types,
  rule/model versions, custom labels and outbound policy. Export is a
  downloadable JSON representation of the parsed text (not redacted PDF/XLSX
  bytes). The export omits raw filenames and locators such as sheet names;
  document ID, version and section positions retain provenance. No raw matched
  values or source snippets beyond the masked representation are returned.
- Existing authenticated principal/tenant document ACL required before loading,
  fresh snapshot after inference, lock and fresh ACL/membership checks before
  completion. Read access does not grant write access. A downloaded file
  cannot be recalled by later ACL revocation.
- 240 sections, 120,000 total characters, 24,000 characters per section and 3,000 detected spans maximum; rejects
  oversized requests instead of presenting incomplete scans as complete.
  One process-local nonblocking inference slot prevents model concurrency
  spikes. Backend default ceiling increased from 420 MiB to 650 MiB for the
  lazy local NER pipeline. Observe actual memory usage in deployment; this
  is a limit, not a measured requirement.
- Operator-configurable literal labels via PII_CUSTOM_LABELS, default
  "employee id,medical record id". No arbitrary executable regex from users.
  Type choices apply to the local masked copy only.

## Hosted LLM boundary

Every current provider adapter calls the single outbound check before any
HTTP transport (including Gemini token counting) or daily request reservation.
This applies to query planning, answer generation, HyDE, evidence assessment,
contracts, tool selection and hosted fallback. The check examines decoded
prompt string fields and numeric values, plus structural rules on server-owned
system/schema content. The entire outbound attempt is blocked on detection,
invalid scanner configuration, bounds, scanner contention or failure. Existing
organization consent, explicit request consent, ACL checks, private-document
exclusion and provider quotas remain in force. No privacy-failure fallback.
Local inference endpoints remain within the existing local trust boundary.

This is deliberately a **deny-on-detection policy**, not automatic substitution
in a grounded prompt. Silent replacement would break verbatim quotations,
numeric grounding and source fidelity. The user may inspect or export an
authorized masked copy locally. There is no claim that the exported copy
is safe to reupload or share without review; server-owned citations remain
tied to actual source text.

No audit source values, no provider error bodies in this feature. Disable
Uvicorn raw access-log query strings and hide SQLAlchemy bound parameters
from errors. Audit events store action, actor, tenant and document ID only.
Other logging layers (reverse proxy, host, browser), original data at rest,
conversation storage, and existing entity/search/report views remain governed
by their own permissions/retention. This is not comprehensive DLP, log
scrubbing, anonymization, or a compliance certification.

## Limitations and evaluation

- English statistical names can be missed or overextended; labelled patterns
  are jurisdiction-specific candidates, not proof of valid government ID or
  bank account. Luhn is a checksum, not proof of card validity. Unlabelled,
  obfuscated, non-ASCII or split-across-section/field PII can evade detection.
  OCR/parsing errors and table layout (separate header and row) may obscure
  labels. No visual image redaction, formatting-preserving PDF or Excel
  export, or identity verification is implemented. No Presidio dependency
  is justified at this stage.
- Frozen synthetic evaluation reports exact-span TP/FP/FN, precision, recall,
  F1 (null when undefined), errors by fixture and elapsed time. Contains
  both positive and negative examples, including intentionally difficult
  obfuscation. Not a real-world quality estimate. Default custom labels
  required for comparable benchmark; do not tune against this benchmark.
- A false positive blocks hosted inference even with consent and does not
  weaken source validation. Misses remain possible: use private visibility,
  avoid uploading unnecessary PII, and keep external processing disabled
  for sensitive tenants. Preview/export are not authorization substitutes.

## Acceptance

Run scripts/batch3e2b.sh --generation for the targeted Docker build,
TypeScript validation, privacy and provider gateway tests, synthetic
benchmark, real authorized preview/export and original preservation,
private and foreign denial, grant/revoke/delete, zero-provider-budget
blocked-query and blocked-evidence checks and one harmless live hosted
answer with citations. If hosted inference is disabled/quota-limited,
do not mark the hosted positive check as passed. Check the Privacy workspace
with fictional data only; confirm original view separately and inspect the
downloaded JSON locally. Commit and push only after verified acceptance.
