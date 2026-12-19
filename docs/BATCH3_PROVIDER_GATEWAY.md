# Group 3B.1 — Hosted provider gateway

Primary Groq generation acceptance passed. Groq GPT-OSS 120B
uses its JSON schema response mode, low reasoning effort, no extra hosted
token-count request, and bounded input/output. Server-side grounding
validation and scope checks remain mandatory. No new model or service is
loaded locally. The configured local request ceiling is 80/day for Groq;
the provider may impose lower request or token limits. Usage is counted
per provider across the server; it does not represent the provider's actual
remaining quota, and billable account status must be checked separately.

Migration 0006 retains the old ledger and copies the historical aggregate
into the Gemini bucket (the verified deployment used Gemini), with a
separate Groq bucket. No existing document or vector data changes.
The old ledger is historical; new checks use used_requests(Config()).
Retries and health checks reserve budget before each actual request.

Run scripts/configure_groq.py interactively with an ignored .env. It
preserves the previous Gemini key without printing it, and keeps fallback
disabled initially. The optional Groq-to-Gemini fallback must be explicitly
enabled by the operator, after informing users that consent covers both
hosted providers. It is bounded to quota, rate-limit and availability
failures; no fallback for auth, invalid inputs, schema or ACL errors.
Same existing external-sharing policy and per-request consent apply.
Actual provider/model and attempt outcomes accompany successful generation.
Provider switching is not a guarantee of availability or zero cost.

Run bash scripts/batch3b1.sh for local unit checks and primary provider
multi-hop acceptance using fictional documents. These tests deliberately
require Groq as the actual answer provider. Fallback is unit-tested without
network calls, not yet live-verified. No frontend changes.

## Identifier-aware citation completion

The live Groq diagnostic correctly described POL-SEC-009 but cited only
the policy requirements, omitting its numeric identifier from the quote.
Prompt-only guidance did not resolve the failure reliably. The server
now can append a verbatim short identifier declaration from the same
already-cited evidence, after confirming the original quotation is
valid. It never searches uncited documents, changes claim text, repairs
ordinary numeric values, or accepts an invented identifier. Each repair
is marked on the citation and counted; all citation/number validation
still runs on the completed references. A bounded failed generation
exposes only safe validation categories, not raw model output. The
observed omission and negative cases are covered by local regression
tests. Live hosted acceptance passed; bounded validation recovery observed.
