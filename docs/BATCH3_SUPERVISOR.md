# Group 3C1 — bounded supervisor, source-aware tools and MCP

Status: live acceptance passed. Installed LangGraph 1.3.4 and MCP 1.29.0; six targeted tests, real source-backed aggregation, five authorized tools, tenant/grant isolation, MCP stdio and live annual leave answer (24 days with a citation) verified.

## Architecture

```mermaid
flowchart TD
    A[Cookie-authenticated API] --> B[LangGraph authorize]
    B --> C{Validated route}
    C -->|knowledge| D[Existing advanced RAG worker]
    D --> E[Existing retrieval, grounding, citations and conversation persistence]
    C -->|tool| F[Registry input validation]
    F --> G[Read-only worker execution]
    G --> H[Typed output and current source authorization]
    E --> I[Finalize]
    H --> I
    J[Optional MCP stdio client] --> K[Local MCP server]
    K --> A
```

One supervisor, no extra model, service or distributed agent. Explicit routes
are deterministic. The knowledge node delegates to the real existing query
analysis, retrieval, evidence and grounded generation pipeline, not mock
nodes. Stage names are recorded as they execute; no raw prompts or document
content in the execution trace. The existing /chat path is unchanged.
A tool route executes one validated call; outputs are deterministic and not
sent to any LLM. The registry is the only execution allowlist.

The registry provides document search, section and metadata read, spreadsheet
range and aggregation. Every tool uses authenticated tenant membership and
document ACL checks at execution and output validation. Spreadsheet tools
verify object SHA-256 and read original CSV or XLSX cells rather than guessing
from parsed text. A result includes exact range/version/checksum, numeric
cell references, blank count and numeric count. Decimal arithmetic rejects
unsupported numbers, formula cells, nonnumeric text and oversized ranges.
Sum, count, min, max and mean are supported; nonterminating means are rounded
at 100 decimal digits. Currency or unit semantics are not inferred. Explicit
document ID means an explicit version; search remains latest by default.

The MCP official SDK uses local stdio only. The adapter forwards the caller's
normal session cookie to the fixed local API and never needs database access.
A real SDK client performs capability discovery, structured aggregation, and
a foreign document denial. Resources and prompts are static, nonconfidential
descriptions. It does not expose a remote HTTP endpoint.

## Limits and decisions

- 20 graph steps maximum; default 90-second cooperative execution budget,
  two simultaneous graph requests per backend process, one tool per request.
  Existing retrieval branch and LLM token/request limits still apply.
- Blocking I/O is not preempted by cooperative cancellation. A deadline prevents
  subsequent work and unvalidated returns; existing provider/socket timeouts
  still bound waits. This is not a hard real-time SLA.
- The API remains synchronous. Graph traces are request-local, not durable.
  No autonomous model-selected tool execution, persistent checkpoints,
  approval/resume API or external cancellation is claimed in C1.
- Financial ratios and trends, structured clause/policy comparison, classifier,
  entity and anomaly workers are not registered as placeholder tools.
  They will be introduced with their actual analytics/ML implementations.
- The next C2 acceptance will cover durable execution ownership, approvals,
  resume/cancel, and bounded structured tool selection. Group 3C as a whole
  is not complete.
- MCP is tool interoperability, not distributed agent control. LangGraph
  coordinates internal workers; A2A would be a separate external agent protocol
  and is not implemented.
- Existing Groq primary and Gemini alternative remain unchanged. No new model
  is necessary for deterministic numerical tools; no claim of local LLM use.
- Direct SDK requirements are pinned (LangGraph 1.3.4, MCP 1.29.0); the acceptance
  prints installed versions and checks dependency compatibility. LangGraph is not
  installed in the patch-authoring environment, so live graph execution is pending.

## Verification

Run `bash scripts/batch3c1.sh --generation` once. It rebuilds only the backend
and recreates backend/worker, validates dependency resolution, verifies
focused calculation/graph tests, runs real authorized and forbidden API
calls, real MCP client exchange, and one live hosted RAG request via the graph.
The hosted step uses only fictional fixtures and explicit consent.
