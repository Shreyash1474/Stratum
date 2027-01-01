# Batch 5I — Frontend optimization and final acceptance

## Scope and changes

- Load the document library, upload controls and exact-version inspector
  on demand, like the other studios. The initial shell and overview remain
  available without loading these document-specific modules.
- Preserve the identity of exactly equal JSON snapshots in the document
  list, aggregate and detail polling paths to avoid redundant state
  changes. Changed permissions, ordering, versions or metadata still
  replace the snapshot. Errors still clear affected data.
- Preserve the five-second visible refresh cadence and immediate focus
  refresh; also refresh when a tab becomes visible. No new periodic
  requests while hidden. Existing in-flight request guards and abort
  cleanup remain in place.
- Check the API session again after JSON body parsing, so a response whose
  body completes after session teardown cannot be returned to its caller.
  Streaming and download paths retain their existing controls.
- Isolate render failures within the active workspace. The shell remains
  usable, and reload is explicit. A submitted operation may still complete
  server-side; check its status before trying again. This is not an
  asynchronous request error handler or a new security boundary.

No backend schemas, access-control policies, model configuration,
retrieval algorithms or hosted inference behavior are changed.

## Verification

Run `bash scripts/batch5i.sh` in the WSL checkout. It rebuilds only the
frontend, checks HTTP, TypeScript, snapshot integrity, ten automated data
suites and browser test syntax. It does not run inference or claim that
browser tests executed. The local Docker development configuration remains
unchanged; production deployment and dependency pinning are Batch 6 work.

### Browser fixtures

Use the Python environment with Playwright and its Chromium installed.
If Chromium is absent, install it explicitly in that environment with
`python -m playwright install chromium`; Linux system dependencies may
also be required. With an already installed compatible Chromium, set
`CHROMIUM_EXECUTABLE` to its executable path instead.

From the repository root, run:

```sh
python scripts/frontend_regression.py --base http://localhost:47880
```

For the Next.js Docker development server, use localhost; the observed
127.0.0.1 development-origin restriction blocked HMR and frontend startup.
The development security policy is unchanged.

The runner preflights Chromium, invokes all thirteen existing fictional
intercepted-API browser fixtures in isolated subprocesses, and reports
every nonzero exit or timeout. It exits 2 if the browser preflight is
blocked, 1 if a suite failed and 0 only if every suite exited successfully.
Do not treat a blocked or partial run as successful regression. Fixtures
are not live backend or provider acceptance, and may expose stale test
selectors. Fix and rerun any failure rather than suppressing it.

### Real-workspace acceptance (no generation required)

- Sign in; navigate overview, document library, demo, intelligence canvas
  and assurance. Check that each workspace loads and the shell stays usable.
- Open a ready fictional document and inspect sections, chunks and its
  exact source version. Refresh and switch away from the browser tab, then
  return; confirm the latest authorized state appears.
- Check the library filters and aggregate counts, and test a permission
  change using only a dedicated fictional test organization if available.
- Confirm Demo guide prepares a query without starting retrieval.
- Check mobile/tablet/desktop and keyboard navigation; verify no regression
  in light or dark themes.
- Sign out and ensure workspace data is no longer displayed. Only test
  cross-tab session expiry using a controlled demo account.

### Acceptance boundaries

The prior groups have core manual acceptance; a complete automated browser
regression, successful live claim citation, remaining document lifecycle
checks and full accessibility/assistive-technology audit are not certified.
A browser-blocked environment does not justify marking those checks passed.

Batch 4 remains open, including four G008 RAGAS metric evaluations,
additional assurance/observability and security work. Production
deployment is Batch 6; codebase mastery is Batch 7. Do not claim global
production readiness, comprehensive WCAG compliance or improved live
latency merely from code splitting.

## Local production build measurement

Same local Next.js 16.5.3 webpack toolchain, comparison to the Batch 5H
mirror production build. The measure counts unique static JavaScript
files referenced by root prerendered HTML, not all dynamic chunks,
browser transfer, interaction latency or runtime memory.

| Metric | 5H | 5I | Change |
|---|---:|---:|---:|
| Initial referenced JavaScript files | 6 | 6 | 0 |
| Raw bytes | 643045 | 618085 | -24960 |
| Estimated gzip bytes (per file) | 193599 | 187786 | -5813 |

Local production build, TypeScript, ten data suites, evaluation snapshot
integrity and Python fixture syntax passed. Chromium preflight was blocked
in the local execution environment; no browser fixtures ran here.

Reproduce the measurement after a production build using
`python3 scripts/frontend_bundle_report.py frontend/.next`. To compare
two separately built versions, supply `--baseline /path/to/old/.next`.
The values above are environment-specific and are not a runtime SLA.

## Browser regression follow-up — 2027-01-02

- WSL Chromium and Playwright installation succeeded in an isolated environment.
- Initial 127.0.0.1 run: 0/13; Next development-origin restriction observed.
- Localhost full run: 5/13 passed (shell, document workspace, retrieval
  comparison, knowledge graph and demo).
- Reported selector ambiguity and exact nested-select labels corrected in
  fixtures. Retrieval canvas 503 stale-node assertion remains in force;
  explicit response assertion and diagnostics added for investigation.
- No product code or origin policy changed in this follow-up.
- Corrected fixtures remain unverified until rerun. The runner defaults to
  localhost and accepts repeatable --suite arguments for focused reruns.

## Second browser regression follow-up — 2027-01-02

- Focused WSL rerun: six of eight suites passed, giving eleven of thirteen
  distinct suites passed across the two runs (not a full clean run).
- ML inspection failed because the transaction summary and a table cell
  both matched the same text locator. Scope the assertion to the summary.
- Retrieval canvas received HTTP 503 but previously displayed graph nodes
  were observed again; the underlying cause is not yet confirmed.
- Use one request-scoped lifecycle for the active retrieval result, rejecting
  obsolete completions and clearing current results on start, failure and
  cancellation. Retain the zero-node failure assertion and recheck it after
  a short observation window; verify the subsequent recovery request.
- New lifecycle unit assertions and TypeScript passed locally.
- A focused browser rerun followed by the entire browser regression and
  live acceptance is still required. No final acceptance is claimed.

## Third browser regression follow-up — 2027-01-02

- WSL build, TypeScript, all ten data suites and request lifecycle assertions
  passed; ML inspection fixture passed. Twelve of thirteen distinct browser
  suites have passed across runs, not one uninterrupted run.
- Retrieval canvas failure reproduced in an isolated optimized Next.js
  production build, excluding a development-only HMR explanation.
- Code inspection identified duplicate React sibling keys: the graph and
  diagnostics used the same numeric run ID. React's reconciliation requires
  distinct keys and may omit removal of a sibling when keys collide.
  Prefix keys with their component identities; retain per-run remounting.
- Add strict graph/node counts before and after view switches, lexical,
  empty, failed and recovered runs; detect duplicate-key console warnings.
- A focused browser rerun is required to confirm the fix, then the full
  regression and live acceptance. No final acceptance is claimed.


## Final Batch 5 acceptance — 2027-01-02

Status: ACCEPTED — defined Batch 5 frontend scope.

### Automated verification

- WSL Docker frontend build: PASS.
- Frontend HTTP 200: PASS.
- TypeScript compilation: PASS.
- Ten automated data-test suites: PASS.
- Evaluation snapshot integrity: PASS.
- Python browser fixture syntax: PASS.
- Complete uninterrupted browser regression: 13/13 PASS.

Browser suites passed:

1. Application shell and authentication.
2. Command center.
3. Document workspace.
4. Retrieval canvas.
5. Retrieval comparison.
6. Retrieval diagnostics.
7. Answer evidence.
8. Knowledge graph.
9. Workflow observatory.
10. Workflow approval.
11. ML inspection.
12. Assurance.
13. Demo guide.

### Retrieval canvas defect resolution

- Reproduced stale graph nodes following retrieval failure.
- Reproduced the failure in an optimized production build,
  excluding a development-only hot-reload explanation.
- Identified duplicate React sibling keys.
- Introduced distinct component-specific execution keys.
- Preserved request-scoped lifecycle protection.
- Verified graph removal, view switching, lexical retrieval,
  empty responses, HTTP 503 handling and successful recovery.
- Corrected fixture passed in the complete WSL browser regression.

### Manual acceptance

All nine checks confirmed by the project operator:

- Authentication and workspace loading.
- Primary workspace navigation.
- Exact-version document and source inspection.
- Tab switching and workspace-state retention.
- Document filtering and aggregate counts.
- Query-only demo guide handoff.
- Light and dark themes.
- Mobile, tablet and desktop layouts.
- Sign-out and authenticated workspace-data removal.

### Acceptance boundaries

Batch 5 frontend development is accepted within its defined scope.

Browser regression uses fictional intercepted API fixtures.
It does not independently certify production security,
backend availability or hosted inference quality.

Outstanding specialist live citation and document lifecycle
checks remain separately tracked where applicable.

A full accessibility compliance audit is not claimed.

Batch 4 evaluation remains incomplete: 16 of 20 recorded
RAGAS metric evaluations, with four G008 metrics pending.

Production deployment and infrastructure hardening remain
Batch 6 work. Codebase mastery and independent implementation
exercises remain Batch 7 work.
