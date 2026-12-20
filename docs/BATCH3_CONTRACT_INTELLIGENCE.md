# Group 3D.2A — contract and policy evidence comparison

Group 3D.1 automated acceptance passed; browser confirmation showed 20% Q2–Q3
growth and department costs HR 72 / IT 168. Cell inspection controls displayed
but their contents were not independently observed in the browser screenshots.
Backend already verified exact cell provenance. This patch also prevents
submitting blank/equal growth period inputs.

The new authenticated POST /api/v1/business/clauses endpoint operates on one
to four explicitly selected ready document versions (policy mode: exactly two,
policy first). It authorizes all documents before reading any source content,
limits each to 240 parsed sections and 60,000 characters, refuses unsupported
formats, and revalidates membership, version, checksum, visibility and parsed
section snapshots before returning. No persistent report content is stored.
No arbitrary query or model-generated execution. It shares the existing
agent process semaphore and a cooperative deadline.

Twenty-one explicit clause fields cover headings such as payment, governing
law, audit, renewal, liability, notice, effective/expiration dates and parties.
Evidence is verbatim from parsed source lines with version, checksum, section
locator and line offset; no guessed dates or numbers. Bare headings can bind
the immediately following line within the same parsed section. Complex
multi-paragraph clauses, unlabeled clauses, OCR errors, exceptions, annexes and
cross-references are not fully understood. Named-party extraction is the
explicit parties field, not a separate trained NER model. Missing candidates
are not proof of absence.

Optional model-assisted classification uses existing Config/Gateway, schema
validated candidate IDs only, no fabricated quotes, bounded 16 unmatched
lines. Model candidates are labeled for review, never treated as confirmed
semantic matches. Model config and actual usage are returned. Hosted use
requires explicit consent, current organization policy and organization-visible
sources; no private snippets are sent. Model inference is not required for
the deterministic heading workflow. No legal advice or compliance verdict.

Policy statuses: exact normalized clause wording supports requirement;
overlapping exact clause values partially support; missing candidate or human
review (including differing terms and potential conflicts). Exact wording
cannot establish legal compliance. Conflict detection and paraphrase-level
entailment are deliberately not claimed. Metadata (effective date, policy ID)
is preserved but not treated as a compliance requirement.

Contract comparisons distinguish matching wording, different wording for review,
missing or model-review candidates. The UI shows status and expandable quote
with version / locator. It hides empty rows by default; toggle to expose them.
Report persistence/export is implemented separately in Group 3D.2B; deeper
clause segmentation and richer charts remain limitations. Anomaly report work
depends on Group 3E. No new models or runtime dependencies.

Group 3D.2A live acceptance passed including GPT-OSS-120B candidate classification,
access controls and source deletion. Browser screenshots confirmed differing payment,
audit and notice wording, and policy security missing / audit review. Source
expansion controls were visible; expanded quotes not independently observed.

Local tests check explicit headings and exact source references, deterministic
comparison, strict candidate IDs and bounded requests. Run
scripts/batch3d2a.sh --generation for live uploads, cross-tenant rejection,
deleted-source rejection, real hosted classification and consent policy gates.
Browser validation remains separate. The original live script has passed; no need to repeat it merely for reporting.
