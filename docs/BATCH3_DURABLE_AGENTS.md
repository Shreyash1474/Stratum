# Group 3C2 — durable secure tool workflows

Status: live acceptance passed.

## Checkpoint design

```mermaid
flowchart TD
    A[Authorized caller] --> B[Validate exact action]
    B --> C[PostgreSQL checkpoint]
    C --> D{Approval required?}
    D -->|yes| E[Await approval]
    E -->|approve exact action| F[Ready]
    D -->|no| F
    E -->|reject or expire| X[Terminal]
    F --> G[Claim fenced lease]
    G --> H[LangGraph read-only tool]
    H --> I[Revalidate permissions and output]
    I --> J[Commit completion metadata]
    G -->|worker lost| K[Lease expiry]
    K -->|same action, bounded replay| G
    G -->|cancel| X
```

The PostgreSQL checkpoint is an application-owned boundary around the existing
LangGraph execution. It is not a claim that the native LangGraph checkpointer
or arbitrary in-node state replay is implemented. Exact call arguments are
resubmitted on approval and resume. Each checkpoint is bound to canonical
arguments, the execution ID and authenticated user/tenant in the database.
Only metadata and a salted action hash are retained; no raw prompt, argument
values, tool result bodies, credentials or retrieved evidence are persisted
by this layer. Hashing is not encryption (low-entropy arguments could be
guessed offline). Existing conversation persistence is unchanged.

A result is returned once with the successful run. Repeated completion requests
return metadata with replayed=true and no cached confidential result. If the
client loses the successful response, it must create a new authorized action
rather than retrieve a stale result. Interrupted read-only computations can
be replayed after a 180-second lease, at most three claims per execution;
an expired/cancelled/stale worker cannot commit completion. The checkpoint
expires after 15 minutes. User-scoped cleanup occurs on access and on new
creation; historical rows older than seven days are pruned on creation,
not by a background worker. Twenty active checkpoints per user maximum.

## API

All endpoints share the existing session principal. A user-supplied tenant or
user ID in an argument is rejected. All calls use /api/v1/agent.

- POST /executions: create with tool, optional request_key and require_approval.
  A repeated key with exactly the same action returns the original checkpoint.
- GET /executions/{id}: owned execution metadata only.
- POST /executions/{id}/approve or /reject: original ToolCall body.
- POST /executions/{id}/resume: original ToolCall body, runs the existing graph.
- POST /executions/{id}/cancel: request cancellation and fence active lease.
- POST /plan: user query, 2–5 unique allowlisted candidate ToolCalls and explicit
  allow_external consent; returns a selected tool/checkpoint, not tool output.

Large cell ranges (>100 cells), section reads (>5 sections) and search result
counts (>5) require an approval checkpoint, including when requested through
the existing direct API or MCP. Approved calls still obey the original limits,
ACLs, schema validation, storage integrity and current result checks. MCP does
not expose approval endpoints.

The hosted selection uses the existing provider gateway, authorized
organization policy, explicit request consent and provider quota reservation.
Only the user-entered query, tool names and descriptions are sent. Candidate
arguments and document IDs are not included by the service (users must not
put confidential data in the query itself). The model can select one candidate
or none. It cannot create tool arguments, authorize itself, use arbitrary
operations or execute a write. Every model-selected action requires approval,
regardless of size. One bounded model-selection operation, no recursive
agent loop. Model selection is not a free-form multi-tool planner.

Independent retrieval query variants now run through a process-wide two-worker
pool; branch publication remains in original order and retains the exact ACL
and metadata filters. Linked hops and other dependent operations remain
ordered. The pool bounds variant workers, not concurrency across all legacy
direct retrieval routes.

## Operational limitations

Cancellation and timeout are cooperative; blocking provider/storage calls
may complete after cancellation. A cancelled or expired lease cannot publish
a successful durable result. This is not hard process termination, a
distributed exactly-once guarantee, or a durable checkpoint for hosted RAG
conversation generation. No autonomous write tools; no export bypass. Native
LangGraph checkpoint saver, background expiry sweep, broad multi-tool
orchestration, domain analytics/ML tools and final UI are not implemented in
this checkpoint. Add actual domain workers with Groups 3D/3E and integrate
their interfaces in 3F; do not register decorative placeholders. Optional
A2A remains unimplemented.

## Verification

`bash scripts/batch3c2.sh --generation` installs migration 0007 and runs focused
graph/tool/policy tests. A real synthetic 101-cell CSV aggregation (expected
5151), approval binding, tenant and user denial, duplicate request handling,
rejection, cancellation, expiry, stale lease recovery, permission revocation
and parallel retrieval are exercised against PostgreSQL and the API. The
hosted option makes one tool-selection operation on fictional data and
requires a validated action and explicit approval before computing the result.
The acceptance includes a privileged test-only simulated interrupted lease,
not an actual process crash. Record actual results only after running.
