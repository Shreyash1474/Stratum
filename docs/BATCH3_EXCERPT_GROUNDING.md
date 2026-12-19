# Group 3B — Server-owned excerpt references

The explicit linked-query router passed, but repeated Groq calls produced
invalid free-form verbatim quotes. Do not accept paraphrased model quotes
or keep repeating prompt-only repairs. For Groq answer generation the model
now selects short server-issued source IDs from a closed dynamic JSON
schema. The server maps those references onto unchanged, authorized,
bounded text slices of the exact evidence supplied to the model.
GPT-OSS 20B/120B uses strict schema decoding for this closed schema;
local validation still rejects unknown IDs, invalid numbers/identifiers,
malformed claims and unsupported conflicts. Existing stored citation
format, preview endpoints, access revalidation, and legacy Gemini path
are preserved. Hosted fallback with this new schema is not live-verified.
Full semantic entailment is not guaranteed by exact text selection.
The live acceptance checks actual Groq generation, deterministic planning,
both real linked sources cited, and preview access. Local tests cover
mapping, invented references, numbers, identifiers, forged quotes and
strict schema construction. Do not report success until actual repeated
acceptance passes.
