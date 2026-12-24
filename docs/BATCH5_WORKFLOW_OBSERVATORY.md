# Batch 5X.5 — Workflow Observatory

Baseline: c43ed53. Status: local TypeScript, optimized production build and
trace-data unit checks passed. Browser fixture authored and syntax-checked;
execution blocked by missing local Chromium executable. WSL build/browser
core live acceptance passed.

## Implemented interface

- Agent workflows now opens the Workflow observatory. The existing bounded
  execution list is an interactive register: 20 records per page, page-local
  tool/ID search, status filter, refresh and page counts (not global totals).
- The selected execution uses the existing authenticated inspect endpoint.
  Creation, update, approval and expiry timestamps, status, approval state,
  attempts and recorded error code are shown without reconstructing history.
- A completed durable tool trace contains recorded entries for authorize,
  validate_tool, execute_tool and finalize. The selectable ordered path and
  proportional timing tracks use those entries only; a node inspector shows
  exact elapsed entry time, gap from preceding entry and selected tool.
  Only the four existing recorded execution limits are displayed.
- Entry gaps include overhead and intervening work. Finalize entry is not
  workflow completion time. No per-node durations, failure node, inferred
  retry sequence, real-time streaming, or source-backed result contents are
  claimed. Invalid traces, pending, failed, cancelled, expired and legacy
  checkpoint-only executions do not show a fabricated graph.
- Existing cancellation is retained with explicit confirmation. Approval,
  rejection and resume still require the original structured action in the
  source workflow. No new mutation endpoints or action reconstruction.
- Requests use the existing cookie-authenticated API, session expiration,
  cancellation and no-store behavior. Refresh clears inspected data, and
  denied/mismatched responses do not display a prior trace. List and inspect
  requests abort when selection/scope changes. These are manual snapshots,
  not continuous ownership revalidation.
- Obsidian/Copper theme, light mode and responsive internal path scrolling.
  No new dependencies, backend models, routes, or hosted generation calls.

## Verification

Run scripts/batch5x5.sh for WSL Docker frontend build, HTTP 200, TypeScript and
trace data unit test in the frontend container. Unit checks include malformed
trace, non-finite and decreasing timestamps, zero-time trace, exact entry gap,
step/call counts and allowlisted limits. Browser fixture script covers status
filters and pagination, selection and timing values, checkpoint-only states,
cancellation confirmation/conflict, denied and failed refresh, invalid trace,
themes and mobile. Chromium launch failed before the fixture could execute in
the preparation environment; no browser pass claimed for this batch.

Live: open Agent workflows. Select a completed durable tool execution if
available; verify four recorded nodes and select Execute tool. Inspect the
checkpoint timestamps. Select an older/failed checkpoint if available and
verify no invented graph. Test status filters and refresh. If no completed
durable execution exists, use Financial intelligence on an authorized demo
CSV, inspect a valid table range of 101–500 cells, approve the existing
read-only action, then return to Agent workflows. Do not cancel real work for
a screenshot; use a disposable checkpoint only if testing cancellation.
No hosted inference is needed. Prior verification remains preserved; full
Batch 5 and Batch 4 evaluation/hardening are not complete.


## Verified live acceptance — 2026-12-25

- WSL Docker frontend build and HTTP 200 passed.
- TypeScript and trace-data unit tests passed.
- Two persisted completed executions inspected.
- Four recorded LangGraph nodes per execution.
- One tool call and approved checkpoint per execution.
- Financial analysis finalize entry: 43.34 ms.
- Table inspection finalize entry: 37.61 ms.
- Interactive node selection and execution switching verified.
- Automated browser regression remains pending.
- Live filter and light-theme checks not independently observed.
- No hosted generation required.
