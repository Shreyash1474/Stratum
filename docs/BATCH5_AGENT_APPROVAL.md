# Batch 5E — Action-bound approval and execution navigation

Baseline: verified GitHub main 6ea0bcd. Reconciliation of the tracked Group 5E
agent visualization requirement against the existing 5X.5 observatory: preserve
the completed trace path, entry timing, checkpoint state, cancellation,
register filtering and pagination. Add the missing source-workflow approval
experience and direct checkpoint inspection.

## Implemented

- Approval-gated table inspections and financial calculations now present an
  in-page review of the original structured read-only tool action, including
  exact source ID, parameters, tool, source version label and explicit optional
  private report request. The form is locked during the pending request/review.
  No approve or resume call is issued before explicit approval.
- Reject submits the identical action to the existing reject endpoint and never
  resumes. Approve and execute sends the same isolated action snapshot to
  approve and then resume, validating the returned execution ID, tool name and
  expected checkpoint state between transitions. No automatic mutation retries.
- The receipt shows last received server status, approval, attempts, ID and
  expiry, not invented real-time stages. A failed/mismatched response stops
  the chain; inspect the checkpoint to resolve ambiguous outcomes. Replay
  without a retained result body is handled explicitly.
- The originating workflow links a received checkpoint to the existing exact-ID
  inspect route even if the execution is not on the current 20-row register
  page. Manual exact UUID lookup uses the same route; server authorization
  remains authoritative. Refresh rechecks access and clears stale detail.
- Args are kept only in the mounted originating component. Leaving before
  decision discards the action without submitting approve/reject/resume; an
  abandoned checkpoint may be cancelled in the observatory or expire. If a
  request is already sent, aborting the browser wait does not prove it stopped.
  No attempt is made to recreate the original action from checkpoint metadata.
- Under-threshold calls retain existing direct execution. No new backend
  endpoints, schema, hosted generation, provider calls or dependencies.
  Completed trace timing and recorded limitations remain unchanged.

## Acceptance

Local trace and approval data tests, production build, TypeScript, shell and
Python syntax checks. A fictional browser fixture covers approval/rejection,
identical request payloads, no premature resume, exact-ID navigation with an
empty register page, denied refresh and mismatched approval checkpoint.
Full browser execution unavailable locally because Chromium is missing.
WSL build and original data tests passed; core live approval, rejection,
failed checkpoint and completed execution inspection passed. Range-validation
follow-up WSL acceptance and full browser regression remain pending.

## Live check (fictional authorized CSV only)

Financial intelligence: select stratum-workflow-demo.csv (or another authorized
demo CSV with sufficient rows), choose an existing range of 101–500 cells
(e.g. header row 1 through row 40, columns 1–3 on the 51 × 3 demo CSV), click Inspect table. Verify the exact
structured payload, approval state and disabled form. Reject one disposable
checkpoint and verify no calculated output. Repeat with Approve and execute;
verify detected columns, completed checkpoint, then Inspect execution to see
its recorded path and timing. The register may be inspected independently using
the exact execution ID. Do not approve/cancel real work just for a screenshot.

5C successful hosted citation acceptance, 5D history/date browser acceptance
and full browser regressions remain open. Next 5F–5I, then unfinished Batch 4
and Batch 6. No claim of full Batch 5 acceptance.

## Core live acceptance and range-validation follow-up — 2026-12-31

- Original WSL Docker build, HTTP 200, TypeScript and all five data tests passed.
- Structured approval displayed the exact action, awaiting approval and zero attempts.
- Rejection recorded with zero attempts; a later approved out-of-range request failed
  with invalid_data, and exact-ID inspection displayed checkpoint-only state.
- Corrected range 40 × 3 (120 cells including header): completed table inspection,
  approved, one attempt, three detected columns with 39 data rows each and no missing cells.
- Exact-ID handoff showed the recorded four LangGraph entries and one tool call.
  Entry times: 6.69, 10.86, 13.65 and 37.58 ms (not completion duration).
- Follow-up checks selected sheet inventory, integer/ordered bounds, at least one
  data row, worksheet limits (4000 × 150), and maximum 500 cells before submitting
  inspection or calculation. Valid requests still use approval for >100 cells.
- The new range-data unit tests passed locally; fixture now covers out-of-range
  input disabled before creating an execution. Browser fixture execution remains
  pending. Backend checks are unchanged and remain authoritative.


## Final range-validation acceptance

- WSL frontend Docker build passed.
- Frontend HTTP 200 and TypeScript passed.
- All six automated data tests passed.
- Live worksheet column input constrained to the actual
  three-column maximum.
- Successful approved execution and exact-ID inspection
  previously verified.
- Full automated browser regression remains pending.
