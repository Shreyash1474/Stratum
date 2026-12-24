# Batch 5A — Design foundation and application shell

## Continuation and baseline

Remote main inspected at `76f217ed1222424f35595d7e9b96e900ad7974c1`
(2026-12-24). The existing frontend page, knowledge workspace and stylesheet
were matched to their remote blob hashes. Batch 4B.4B is partial (16/20 RAGAS
metrics); four G008 metrics await quota. Batch 4C–4H remain pending. Do not
close or reset this checkpoint. No hosted requests are needed for this group.

The supplied Stitch export contains 15 design screens: authentication, overview,
assistant, library, retrieval, financial, contract/policy, agent, ML, entity,
privacy, anomaly, reports, observability/evaluation and administration. The
original implementation offered a horizontal tab bar and mostly functional
single-page panels, with dark-only CSS, fixed widths, duplicated API fetch
configuration, and no command search. Current WSL runtime was not accessible
from the preparation workspace; use the user's existing Compose installation.

## Implementation

- `frontend/app/ui/shell.tsx`: responsive navigation rail (232/64 px),
  top bar, breadcrumb, mobile native dialog, account and real workspace
  connection state. Hash-based navigation preserves the existing single-page
  architecture. It never treats navigation as an authorization mechanism.
- `ui/api.ts`: same-origin cookie requests, shared session cancellation,
  no-store, JSON error normalization for typed calls, bounded non-stream
  requests, expired-session signaling. Existing endpoint-specific behavior
  (including streaming, blob exports, and contract error messages) retained.
- `page.tsx`: authenticated workspace is keyed by user and organization;
  sign-out and session expiry unmount all sensitive child state. Cross-tab
  session-change events contain no identity, only a random invalidation marker.
  Document list remains in memory, refreshed while visible, with in-flight
  background deduplication and mutation-triggered refresh. Access denial
  clears the selected preview. No document payloads are persisted in storage.
- `ui/auth.tsx`: real login, registration and invitation acceptance; no
  invented identity providers. Password visibility control and error states.
- `ui/theme.tsx`, `ui/theme-bootstrap.ts`, `globals.css`: Stitch graphite/jade
  palette and light parity, semantic status colors, persistent system/light/dark
  choice with early initialization. System font and monospace fallback instead
  of a runtime Google Fonts dependency. No new application dependencies.
- `ui/icons.tsx`, `icon.svg`: original stacked-strata logomark, navigation
  icons and favicon. SVG as requested by the design prompt.
- Command palette: Ctrl/Cmd+K, navigation, new conversation, theme changes,
  first 100 currently authorized documents and recent conversation records
  from real endpoints. Re-fetch on open, clear on close, keyboard selection,
  native dialog focus behavior. No external search or stored search index.
- Overview starter: real accessible-document counts (limited to listed
  documents), indexed/processing/failed, recent document rows and department
  distribution. No invented growth or health metrics. Richer overview in 5B.
- Organization settings: current account context and existing owner invite
  function, moved from the document library. No multi-organization switching
  endpoint exists, so no fake selector.
- Existing analytical studios are loaded on demand and retain their verified
  backend operations. Design-specific screens and deeper previews continue in
  following groups. No new backend endpoint, model or Docker service.

## Verification and limitations

Preparation workspace: Next.js 16.5.3 resolved from the existing declared
dependencies. TypeScript and optimized production build succeeded. The
optional `scripts/frontend_shell_browser.py` uses explicit fictional intercepted
API responses, never the user's backend. Covers shell, auth variants, password
visibility, navigating authorized fixture documents and conversations, owner
settings, keyboard palette, persistence, expired-session cleanup and mobile
overview/document overflow. It is not proof of backend ACL or actual auth.
No screenshot from the synthetic test should be represented as a live result.
Full accessibility audit, all-route responsive verification and performance
measurements are not complete. The user-machine Docker build and visual/live
acceptance are required before calling 5A verified.

Run `bash scripts/batch5a.sh` from the Stratum repo (only frontend is rebuilt).
Optional browser fixture suite: start a local frontend, install Playwright in
an independent test environment if available, run
`python scripts/frontend_shell_browser.py --base http://127.0.0.1:47880`.
Set CHROMIUM_EXECUTABLE to a local Chromium executable when necessary. This
suite intercepts every API call in its own browser session.

Pending follow-up: 5B full document library and source previews; 5C assistant;
5D retrieval trace; 5E agent; 5F analytical workspaces; 5G evaluation,
observability, security and performance surfaces (dependent on Batch 4 data);
5H guided demonstration and accessibility; 5I consolidated frontend
acceptance. Do not start Batch 6.


## Live acceptance — 2026-12-24

- Frontend Docker build and TypeScript checks passed.
- Frontend returned HTTP 200.
- Eleven accessible documents and eleven indexed documents displayed.
- Dark and light themes verified visually.
- Command palette and existing workspace navigation verified visually.
- Developer attribution and generation model labeling corrected.
- Development indicator disabled.
- No backend changes or hosted generation requests.
- Full accessibility and performance audits remain pending.
