# Batch 5B.2 — Document lifecycle workspace

Baseline: GitHub main 4d5c8d3 (Batch 5X.6 committed with partial live
acceptance). This is a scoped Group 5B checkpoint, not completion of Batch 5.

## Implementation

- Exact-version inspector loads by document ID through the existing
  authorized detail API, independently of the current 100-record library
  batch. No assumption that a historical version is present in that batch.
  The detail response has an additive created_at field. The selected
  document's access is rechecked every five seconds while visible and on
  window focus. Failed reads clear the selected content; requests are
  cancelled on selection changes, navigation, or session change.
- Source preview uses actual parser sections, locators, whitespace and
  server counts. Retrieval/parent chunk inspection retains lexical/model
  token counts, provenance and existing bounded pagination.
- Versions tab uses the existing authorized family-version list. Selecting
  a historical record opens that exact version. Add-version control is
  available to managers only on the latest accessible version; the backend
  remains authoritative and rejects conflicts. No inline editing of previous
  versions.
- Access tab shows visibility and explicit grants on the selected version.
  New GET /documents/{id}/grants applies the same owner-only check as grant
  mutations and returns current organization members. Existing grants and
  revokes apply across the family. Revocation of an explicit grant does not
  remove organization-wide access. Read-only users do not request grant lists.
- New GET /documents/{id}/download uses the existing read ACL and the version's
  recorded storage driver, bounded storage read, actual SHA-256 and file
  size verification. Returns a no-store, nosniff octet-stream attachment
  with encoded filename. No storage URLs, inline HTML execution, or hosted
  transfers. The browser requests the original attachment via the same-origin
  API and releases its temporary object URL. Downloads already saved to
  disk cannot be recalled by later access revocation.
- Existing management actions use unchanged APIs under a dedicated operations
  tab (retry, re-chunk, index rebuild and confirmed deletion).
- Existing Obsidian/Copper tokens and responsive conventions retained.
  No change to retrieval, generation, graph, workflows, ML, or data schemas.

## Verification

- Local optimized Next.js production build and TypeScript passed.
- Python syntax and shell syntax checks passed.
- New fictional browser fixture covers paged sections, chunks, navigation
  to a version absent from the list, exact attachment bytes, duplicate
  version handling, grant and revoke, owner/read-only controls, reindex,
  revoked access, light/mobile. Existing shell, command-center and graph
  fixtures updated for the authorized detail API. Execution remains pending:
  installed Chromium launcher cannot find its executable.
- WSL: scripts/batch5b2.sh builds backend/frontend only, probes readiness,
  runs TypeScript, and runs a real same-origin API smoke (three new isolated
  synthetic accounts, two private revisions and one organization document,
  no hosted generation). Tests anonymous/outsider/member denial, grant
  inheritance and revoke, exact original bytes, headers and read-only grant
  boundaries. Test documents are removed; synthetic accounts remain.
  WSL API and core visual acceptance passed.
- Optional storage-driver-specific S3 live testing is pending; this route
  uses existing driver routing. No production security certification.

## Remaining Group 5B scope

The library still uses its verified bounded 100-record batches; existing
local filters/counts are scoped to that batch. Server-side corpus filtering,
accessible aggregate counts, classification filtering and actual PDF.js
layout preview remain separate pending requirements. The extracted source
preview is not a PDF rendering engine. No fictitious activity or benchmark
data has been added. Batch 4 remains partial (16/20 RAGAS metrics).


## Live acceptance checkpoint — 2026-12-31

- Backend and frontend Docker builds passed.
- Backend readiness and frontend HTTP 200 passed.
- TypeScript passed.
- Exact original-file byte identity verified.
- Attachment, no-store and nosniff headers verified.
- Session and tenant authorization boundaries verified.
- Owner-only grant inspection verified.
- Historical downloads and family grant inheritance verified.
- Family-wide explicit access revocation verified.
- Organization visibility and management rights distinguished.
- Source section and chunk inspection visually verified.
- Access and operations interfaces visually verified.
- Existing Obsidian/Copper design preserved.
- No hosted generation requests used.

Remaining browser checks:
- Historical version selection through the frontend.
- Original attachment download through the frontend.
- Management-action and access-loss browser regression.
- Automated Chromium fixture execution.
