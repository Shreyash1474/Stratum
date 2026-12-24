# Batch 5B.1 — Command center and document operations

Status: local frontend production build and browser fixtures; user-machine live
acceptance pending. This is the first checkpoint of Group 5B, not completion of
the group or Batch 5. Batch 4 remains paused at its recorded partial checkpoint.

## Functionality
- A readiness ring and mutually exclusive current ingestion, chunking, index,
  ready and failed stage counts derived from actual accessible document metadata.
  Clicking a stage opens a filtered library. Index readiness is not a claim
  that every version is eligible for retrieval.
- Recent documents, actual personal conversation and durable workflow summaries,
  model configuration, accessible chunk/vector counts, and department/file-type
  distribution. No hosted generation is triggered by the dashboard. Configuration
  is distinguished from provider connectivity; unavailable API data is labeled.
- Table/grid library, filename search, stage, file type, access, department,
  version, minimum upload date, sorting, and ten-row local pagination. Existing
  list API supports 100-record server batches. Filters apply within the current
  batch only, and counts are scoped accordingly; no unrestricted corpus load.
- Validated file selection and drag/drop, explicit ten-file and 10 MiB limits,
  submission progress by file (not invented percentages), failed file retention,
  backend duplicate errors, and existing ingestion/chunk/index status monitoring.
- File size, date, department and visibility in source inspector. Existing
  authorization, management/retry/version/rebuild/grant routes remain unchanged.
  No new external data transfers, model changes, or backend migrations.

## Verification
- Build/typecheck: local production Next.js build and TypeScript.
- Browser: fictional API fixtures via scripts/frontend_command_browser.py,
  including pipeline counts and navigation, filters, pagination, validation,
  actual HTTP 409 handling, read-only controls, theme and mobile layout.
- Existing shell test remains an auth, session, palette and navigation regression.
- User WSL: scripts/batch5b1.sh builds only frontend, waits for HTTP 200 and
  runs TypeScript. Inspect real dashboard and library manually before commit.

## Remaining Group 5B work
Full library server-side query/filtering and aggregate counts, classification
filtering, versions list/permissions detail and document preview/download.
PDF.js preview requires an authenticated original-file route and verified
authorization; currently source inspection displays extracted sections only.
Evaluation/security summaries and detailed usage/health await authorized data
surfaces (Batch 4 is not complete). No fictitious charts or activity.
