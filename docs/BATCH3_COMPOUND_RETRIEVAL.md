# Group 3F.1A — Compound contract/policy query correction

Manual browser trace: contracts A and B and vendor policy were retrieved, but
the compound query scored zero covered groups and no explicit links. The
source documents use "audit required" rather than "audits require", and
neither contract identifies the policy as governing it.

The deterministic planner recognizes two explicit contract/policy clauses,
including the "What ... contract ID ... and what ... policy ID" form. Each
clause receives a bounded retrieval branch and its own coverage group,
keeping exact identifiers intact. Limited inflection normalization handles
common singular/plural and require/required forms without changing the 0.45
coverage threshold. The two group types require an explicit source heading,
not a mere textual mention. Existing authorized filters and link verification
are retained in all branches. Linked target groups also require a policy
heading. The seven-branch cap is unchanged.

If both independent facts are present but the relationship is unverified,
coverage remains partial. Generation is instructed to state requirements
separately and disclose the missing relationship, and the server records
this limitation independently of the model output. This is not a semantic
entailment guarantee, a legal applicability decision, or an exhaustive
catalog of all contracts. Other complex query forms remain subject to the
existing model planner and conservative coverage checks.

Tests replay the two reported query forms; test exact ID mismatch, role
mismatch, missing policy and prior simple identifier handling. Live acceptance
covers independent evidence and explicit links with source-scope and tenant
boundaries; hosted browser confirmation remains separate.

## Group 3F.1B — Evidence minimization

Second browser trace covered two of two groups and correctly showed partial
relationship coverage. Hosted generation then failed closed with
privacy_sensitive_data_detected. The retrieval context contained unrelated
privacy-demo excerpts with strongly negative reranking scores. The detector
does not disclose matching values; the exact triggering span is unverified.

For compound contract/policy questions, the context candidate selector now
retains only passages meeting an existing role and lexical coverage group,
rather than filling the top-k budget with unrelated candidates. The same
check applies after optional parent expansion. Rejected rows are recorded as
context omissions; actual token counts are recalculated. All retrieval
branches remain authorized and revalidated. No PII exemptions, redaction of
grounding sources, or automatic privacy retries are added. Relevant evidence
containing sensitive values still fails closed at the existing provider gate.
The behavior of noncompound retrieval is unchanged.

The focused live fixture includes an organization-visible synthetic PII
distractor, a same-tenant private policy and a foreign policy. Optional
--generation requires real hosted citations to both independent contracts
and the policy, no distractor in selected evidence, and partial relationship
status. Synthetic fixture success does not guarantee that arbitrary real
documents are safe for hosted processing.
