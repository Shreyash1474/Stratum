# Stratum
Enterprise knowledge intelligence and document analytics by Shreyash Dubey.

## Batch 1 development
Private, local development only. Do not expose this configuration publicly.
Run `bash scripts/setup.sh` from the isolated WSL checkout. It builds local images, starts only the Stratum stack, runs six parser tests, generates the dataset and runs the HTTP integration smoke test against both tenants. Browse http://localhost:47880.
API docs: http://localhost:37880/docs. Stop only Stratum with `docker compose down` (preserves volumes).
Do not use `down -v` unless intentionally deleting Stratum data.

## Architecture
```mermaid
flowchart LR
  UI[Next.js] --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> STORE[(Local document volume)]
  API --> REDIS[(Redis)]
  REDIS --> WORKER[Celery worker]
  WORKER --> STORE
  WORKER --> DB
```

Registration creates a separate organization and owner membership. A browser session uses an opaque
hashed server-side token with an eight-hour absolute expiration, an HTTP-only cookie and origin checks.
Documents are scoped by server-authenticated organization ID. Uploads are hashed and deduplicated within a tenant.
A background worker parses PDFs, DOCX, XLSX, CSV, TXT, Markdown and HTML with bounded extraction, storing source locators.
The synthetic dataset generator creates 74 files across two fictional organizations; generated data is ignored by Git.
Source file contents are only displayed as text in the UI.

## Current limitations
This development slice is not production-ready. No public deployment; no internet exposure; no distributed rate
limiting, antivirus, visual previews, indexing, chunking or retrieval yet. See [Batch 1 upgrade](docs/BATCH1_UPGRADE.md) for version management, invitations, private grants, audit, bounded OCR and optional S3 storage. PDFs' layout/table extraction is limited; spreadsheet formulas
are preserved as strings rather than evaluated. File signatures/structure are validated but content is not guaranteed
safe. Hard worker time/memory isolation and automatic stalled-job reconciliation need strengthening. Retry a failed
or stale job through the API. Session cookies are HTTP-only but secure-cookie mode is disabled locally for HTTP.
Dependencies use compatible ranges; generate and review lock files plus vulnerability scans before release.
Frontend displays the first 100 documents and first 50 sections per page, without search for now.
