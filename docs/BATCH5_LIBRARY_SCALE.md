# Batch 5B.3 — Corpus-wide library and PDF page preview

Baseline: GitHub main 5ca1d51. Prepared for WSL acceptance.

- Added an authenticated, paginated catalog endpoint, leaving the existing
  document-list contract unchanged. A single PostgreSQL statement applies
  tenant and document ACLs before filtering, pagination and aggregation.
- Filename search is a literal case-insensitive substring; department, file
  type, stage, scope, version, UTC upload date and effective classification
  are queryable across all accessible document versions. Manual reviews take
  precedence over machine predictions; missing category is unclassified.
- Overview and library totals describe the accessible corpus, not the current
  page. The index atlas and other existing document selectors retain their
  explicitly bounded list. Counts represent versions, not unique families.
- PDF preview renders exact-version pages to bounded PNGs on the backend using
  the Poppler binaries already installed for parsing/OCR. This intentionally
  substitutes raster preview for the proposed PDF.js viewer; no PDF.js
  text selection/zoom/search or interactive annotations. Original downloads
  and parsed source/chunk tabs remain separate. Maximum 500 preview pages,
  1400 pixels per dimension, one concurrent render per backend process,
  subprocess timeouts, no-store and ACL/byte-integrity checks.
- No model/provider calls, new dependencies or migrations; Obsidian/Copper
  preserved. Rendering is on demand, not precomputed or persisted.

## Acceptance

Local: TypeScript, optimized frontend build, Python syntax, shell syntax and
actual two-page Poppler raster test. PostgreSQL and live API acceptance passed in WSL; full browser acceptance remains pending; Chromium unavailable in local executor.
The rollback-only PostgreSQL test seeds 101+ synthetic documents and checks
pagination, classification, counts, literal search and tenant/grant isolation.
The HTTP smoke uploads an original fictional PDF and verifies distinct images,
page validation, no-store/nosniff, cross-tenant and revoked access denial.
Fictional HTTP test accounts retained; test document removed on success.

Manual browser: overview counts; search and classification filter across
pages; clear filters; next/previous pages and table/grid; select a PDF,
show pages 1 and 2, verify last-page disable and switch to source sections.
Check original attachment still works. Run the existing command-center and
document-workspace fixture scripts when Chromium is available.
Do not claim PDF text selection, full document-selector scaling, or production
readiness. Remaining original Batch 5 work and Batch 4/6 remain open.


## Live acceptance checkpoint — 2026-12-31

- Backend and frontend Docker builds passed.
- Backend readiness and frontend HTTP 200 passed.
- TypeScript passed.
- PostgreSQL integration with 101+ records passed.
- Deterministic pagination and literal search verified.
- Classification filters and UTC date filtering verified.
- Tenant and explicit grant boundaries verified in counts and results.
- Distinct PDF raster pages and output limits verified.
- Invalid PDF and out-of-range page rejection verified.
- Live PDF authorization and grant revocation verified.
- Table and grid interfaces visually verified.
- Existing document metadata and source inspection visually verified.
- Obsidian/Copper design preserved.

Remaining acceptance:
- PDF page preview through the browser.
- Full automated browser regression.
- Manual filter combinations and pagination browser checks.

### Subsequent browser evidence

User screenshot after 5B.3 commit 44092e6 shows the original finance PDF
rendering in the exact-version source inspector. Browser raster page rendering
is observed; multipage navigation and comprehensive browser fixtures remain
pending.
