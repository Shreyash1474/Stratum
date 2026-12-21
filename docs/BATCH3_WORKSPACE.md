# Group 3F.1 — Integrated workspace and inspection

Baseline: user checkpoint 12cba5e, Group 3E verified and pushed.
Reuse authorized chat SSE, existing agent execution endpoints, model registry
and business workspaces; no second inference service or duplicated execution API.

- Assistant defaults to advanced planning and offers baseline retrieval for
  comparison. Existing consent, history, source scope and citation validation
  remain mandatory. Shows actual plan and conservative retrieval coverage
  returned by the API. Structured calculations and comparisons still require
  explicit source/column selection in the business workspaces, not invented
  model arguments. Existing cancellation is cooperative.
- Workflow inspector uses paginated GET /api/v1/agent/executions and
  GET /api/v1/agent/executions/{id}/inspect. Both scoped to authenticated
  organization AND user; even another organization owner cannot inspect
  a member's personal executions. Cancel delegates to existing fencing.
  Completion persists only allowlisted graph node names, elapsed time from
  start, steps, tool count and budget limits in migration 0012. Atomic with
  lease-fenced completion; not an audit record of raw input or evidence.
  Old executions and failed/cancelled runs show checkpoint status, no
  fabricated nodes. Trace remains readable after document deletion because
  it contains no source IDs or content. Resume requires the original
  structured arguments and existing approval policy. No arbitrary JSON
  execution controls. Existing retention cleanup remains in create().
- Model registry reads existing image-built classifier and anomaly metadata.
  Includes real confusion matrices and anomaly metric bars. Classifier
  artifact metadata does not include a training date; no date is invented.
  Alternative classifier is benchmarked, not enabled for live classification.
  Anomaly operator config retains existing model selection/rollback.
- Local unit verification tests trace sanitization and invalid timings.
  Live script uses a real CSV aggregate, checkpoint lifecycle, list scope,
  pagination, registry auth and cancellation. Browser checks remain required.
- No new LLM requests in the automated acceptance script. User can test
  advanced assistant using consent and existing fictional linked documents.

Remaining Group 3F work: fuller integrated business routes/UX as needed,
advanced dataset and evaluation, agent/financial evaluation, adversarial
acceptance, resource measurements, final consolidated integration/report.
Full redesign, observability platform, deployment belong to later batches.
