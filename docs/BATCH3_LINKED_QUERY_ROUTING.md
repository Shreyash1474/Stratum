# Group 3B — Explicit linked-question routing

A repeated live chat failed before retrieval and generation because an
unnecessary upstream model plan did not supply the required subquestions.
The linked-document executor does not consume model subquestions: it starts
from the query and follows actual policy declarations/identifiers in authorized
evidence. For explicit two-part contract/policy questions with a clear link
and target requirement, deterministic routing now bypasses hosted planning.
No synthetic subquestion list is fabricated; query analysis reports
deterministic planning, not_needed model status and additional evidence
required. Ambiguous requests, unresolved follow-ups, comparisons and
other complex intents retain their original planning and clarification
rules. Permission predicates, linked traversal and grounding remain unchanged.
Unit tests cover representative paraphrases and negatives. Live acceptance
requires the same authorized linked documents in evidence and citations,
and asserts the deterministic planning path. Hosted answer generation is
still real and may abstain or fail validation if insufficiently grounded.
