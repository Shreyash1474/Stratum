# Group 3A — Advanced query intelligence

## Continuation checkpoint

GitHub commit 21d0b2a and actual Batch 2 acceptance report inspected.
PROJECT_STATE.md was stale (Batch 1); corrected without redoing Batch 2.
All changed existing backend sources were compared against the remote blobs.
Continue the existing Compose project and database; no migration, new services,
dependencies or model downloads for 3A.

## Architecture

Authenticated request -> NFC/whitespace normalization -> deterministic
intent/metadata detection -> optional one structured LLM planning call ->
Pydantic validation -> server-authored route policy -> authorized Batch 2
retrieval for simple advanced chat requests.

POST /api/v1/intelligence/inspect accepts query, optional conversation_id,
use_history, use_model and allow_external. It returns a typed plan, not an
answer. No arbitrary tool names, generated SQL or tenant identifiers.
Existing /chat and /chat/stream accept advanced_query:true as an opt-in;
the old path remains the default until integrated frontend acceptance in 3F.
Simple factual and exact identifier requests execute the existing authorized
hybrid-rerank or lexical pipeline respectively. Resolved factual follow-ups
use the standalone rewrite for retrieval and grounded generation. Other
advanced workflows emit their plan and an explicit limitation until Groups
3B–3D provide actual execution. No placeholder business result.

## Routing and metadata

Seventeen intent categories cover factual, identifier, semantic, summary,
comparison, multi-hop, calculation, trend, spreadsheet aggregation,
contract, policy, classification, entity extraction, anomaly, follow-up,
ambiguous, unsupported. Rules are priority-ordered and inspectable; they
are heuristics, not a trained classifier or calibrated confidence scores.
Exact identifiers, explicit periods, currencies, monetary amounts,
document types, domains and some entity/role/location patterns are extracted.
NFC and whitespace normalization preserve original numerical notation and
identifiers. No automatic spelling correction or ambiguous acronym expansion.
Metadata is advisory; never implicitly used as an ACL or retrieval filter.
Contextual model entities must be literal input phrases.

## Structured model and limits

Use the already configured provider and JSON schema (Gemini initially).
Simple requests do not invoke the planner LLM. For complex or ambiguous
requests, one logical model planning call (provider's existing bounded
transport retry policy, token count and daily quota apply) returns an
allowlisted intent, standalone query, clarification flag, entity phrases
and ordered subquestions. By default at most four subquestions, configurable
2–4 with QUERY_MAX_SUBQUESTIONS. Dependencies use earlier zero-based indices.
Duplicate, cyclic/forward-dependent, oversized or invented numeric/identifier
proposals are rejected. No model-generated tool name or permission is used.
Planning does not answer questions. Independent/dependent retrieval and
aggregation of subquestions are implemented in 3B, not this group.

## Authorized conversational rewriting

Only explicit use_history on a genuine detected follow-up can use prior
questions. Same tenant AND same user conversation ownership is required.
Up to two most recent prior questions, 400 characters each, at most 60 min
old, with nonempty currently authorized vector IDs. Stop at an expired,
unavailable, ungrounded or revoked turn; do not skip to unrelated old turns.
No prior answer or document excerpt is included in the planner prompt.
Hosted use additionally requires explicit request consent, organization
policy, and all referenced sources to have current organization visibility.
Recheck scope before every hosted request and after planning/generation.
Store the dependent source IDs with the new answer so future history
redacts it when source access changes. Topic-change detection is rule based.
If no usable reference, ask for clarification rather than fabricate history.
Summarization of lengthy history is deferred; bounded recent turns suffice.

## Trade-offs

Rules cost little and provide predictable routing but do not cover arbitrary
natural language. The hosted planner handles ambiguous and compound language
at the cost of additional latency and quota consumption. The validated result
can still misunderstand intent/meaning; numerical and identifier preservation
checks are not a general semantic equivalence proof. No external web search.
Request-level consent is for fictional data only; user-entered query text
itself can be sensitive. Provider processing cannot be undone after send.
Access is revalidated before/after provider requests, not a transactional lock
on the external service. Daily usage protection from Batch 2 remains active.
No tool, SQL, filesystem or HTTP action from an LLM routing choice.

## Run and acceptance

bash scripts/batch3a.sh --generation

This runs a targeted unit suite and actual API checks, including unauthenticated
rejection, cross-user and cross-tenant conversation rejection, policy/consent
gates, deterministic routes, real structured rewrite and grounded follow-up,
real bounded decomposition, and deletion-based invalidation. Generation
uses synthetic finance only; checks remaining existing daily request limit
before live tests. Without --generation, only deterministic checks run.
Do not treat deterministic acceptance alone as full Group 3A acceptance.
If quota insufficient, do not increase limit or enable billing automatically.

## Interview explanation

- Routing: prioritizing rules for easy requests, using a structured model
  only for uncertain/compound ones, and validating against an allowlist.
- Rewriting: replacing conversational references with standalone search
  terms from currently authorized context, without changing factual values.
- Decomposition: splitting a complex information need into independent
  or dependent retrieval questions; topological order is enforced by
  backward-only dependency indices. Execution and fusion follow in 3B.
- Separation of concerns: a planner proposes, retrieval/authorization
  services decide what data can be accessed, and the answer service validates
  citations. A model recommendation is not an access grant.
