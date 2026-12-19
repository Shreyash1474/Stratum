# Group 2E — Grounded generation and citations

## Configuration

The planned gemini-2.5-flash was deprecated on December 1, 2026; Google
automatically routes it to gemini-3.5-flash-lite. Use the explicit replacement.
The model is listed with a free tier, but account quota/access must be checked
in AI Studio. Free-tier API input may be used to improve Google's products.
Use an independent free-tier project with billing disabled and fictional
documents only. Do not use personal, customer, employer or confidential data.

Sources:
- https://aistudio.google.com/docs/deprecations#gemini-2.5-flash-models
- https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite
- https://aistudio.google.com/docs/whats-new-gemini-3.6
- https://aistudio.google.com/api-reference/generate-content
- https://aistudio.google.com/api-reference/tokens/count-tokens

Run python3 scripts/configure_generation.py from the project root. It prompts
for opt-in and a hidden key, stores it only in ignored .env with mode 0600.
No key is required for retrieval. The default is disabled. Do not paste keys
into chat, Git, browser console, terminal commands or shared logs.
No provider fallback is automatic. Configuration supports Gemini (default
configured model 3.5 Flash-Lite) and optional Anthropic/OpenAI-compatible
adapters. Optional Qwen2.5-1.5B-Instruct and Qwen2.5-7B-Instruct can be served
by a separately configured compatible endpoint. No local generation weights
are downloaded or loaded on the laptop. The 1.5B Q4_K_M weights alone are about
1.12 GB before runtime overhead; the 7B is not appropriate for this laptop.
These optional adapters/models are not live verified.

Gemini has a provider-side countTokens preflight with output/schema headroom.
For other endpoints, a deliberately conservative UTF-8 byte budget is used
because there is no universal token-count API. Gemini 3.5 deprecates custom
sampling parameters; temperature/top-p are configured for compatible other
providers, not sent to Gemini. Low temperature does not ensure factuality.
Timeout, bounded retry/backoff, daily deployment-wide provider request budget
(including token counts, health checks and retries) and actual usage telemetry
are implemented. Provider error bodies, keys and thought tokens are not returned.
No tools or external search are supplied to the model.

## Privacy and authorization

Both organization-owner opt-in (PUT /api/v1/organizations/generation-policy)
and per-request allow_external=true are required for hosted generation.
Private documents are never sent to hosted providers even if granted to the
requesting user. Organization-visible documents are not necessarily public;
only explicitly approved synthetic data should be used on the free tier.
Questions themselves also leave the machine when opted in. Local-compatible
endpoints must be explicitly configured with LLM_EXTERNAL=false and use an
allowlisted local hostname. No provider redirects are followed.
Before token counting, each generation request/retry, and after generation,
the server revalidates all source IDs, generation, content, provenance,
permissions and external policy. If scope changes, fail closed.

## Grounded answer and citations

The versioned prompt enterprise-grounded-v1 treats document content as
untrusted JSON data and asks for claims and exact supporting quotes. Pydantic
validates shape/length. The server checks evidence IDs, whitespace-normalized
source excerpts, numerical claims, and constructs citation numbers and IDs.
The final answer is assembled only from validated claims. Invalid outputs
get at most one bounded validation retry; no fabricated fallback answer.
Evidence IDs/provenance are never trusted from model-generated URL fields.
A valid quote does not prove semantic entailment; qualitative hallucinations
remain possible, and evaluation will address this. Status covers answered,
partial, conflict, insufficient evidence and provider unavailable. No
calibrated confidence score is invented.

Citation preview uses the conversation owner/tenant, current authorized child
generation, parent mapping, version, provenance and exact source excerpt.
Deletion, permission revocation or reindexing invalidates stored response
access if any generation-specific source ID is no longer accessible. Stored
responses are redacted rather than returned from stale history. This is
intentional conservative behavior. History is bounded; follow-up retrieval
optionally prepends one prior authorized user question locally, never passes
previous model answers or old document passages to the LLM.

## APIs and streaming

- POST /api/v1/chat and /api/v1/chat/stream
- POST/GET /api/v1/conversations, GET/PATCH/DELETE /api/v1/conversations/{id}
- GET /api/v1/citations/{id}
- GET /api/v1/models, GET /api/v1/models/status, POST /api/v1/models/generation/check
- GET/PUT /api/v1/organizations/generation-policy

SSE exposes real retrieval/reranking/context/generation stages and emits
answer deltas only after full citation validation; it deliberately does not
stream unverified text to the browser. Optional Gemini provider SSE can be
enabled with LLM_PROVIDER_STREAM=true (buffered and validated server-side).
Cancellation prevents subsequent generation requests/persistence where
possible; blocking upstream I/O may continue until timeout and cannot be
guaranteed to stop instantly. Nonstreaming cancellation is not guaranteed.
Frontend integration and broad evaluation are Group 2F.

## Acceptance

bash scripts/batch2e.sh builds only backend and runs three local grounding
checks plus one connected real-provider workflow over synthetic docs:
policy, cited quarterly revenue, unauthorized/insufficient requests, privacy,
SSE, conversation access and citation invalidation. The script opts in only
its temporary synthetic organization and disables it on cleanup.
No actual provider result is claimed until the user's live acceptance passes.
