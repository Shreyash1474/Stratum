# Batch 1 document management upgrade

Run `bash scripts/finish_batch1.sh` against the existing isolated Stratum development
stack. Migration 0002 preserves all existing documents as version 1 and organization-visible.
The script rebuilds only Stratum images and containers, generates a 74-document synthetic dataset,
runs parser/storage tests and tests member invitations, access, version history, OCR, audit and re-login.
The optional `bash scripts/s3_smoke.sh` starts an internal SeaweedFS S3-compatible service,
temporarily selects S3 for new uploads, tests an actual object workflow, and restores local mode.
It creates local-only random credentials in ignored .env and does not contact hosted storage.
The image tag is not yet digest-pinned; record its actual digest after successful pull.

## Permission and version semantics
Private documents can be read only by their uploader and explicitly granted organization members.
Grants/revocations apply across the document family; organization-visible documents are readable
by organization members. Only the uploader can modify, retry, grant or delete documents.
Each new version has its own immutable source and extraction, and gets a monotonically increasing
family version number. Duplicate detection is scoped to uploader and organization to avoid
revealing another member's private upload.

## Limitations
This remains a local development slice. OCR is English-only and bounded to ten scanned pages per
document. Native PDF table/layout fidelity is limited. Multi-file upload sends a maximum of ten
individual requests with independent outcomes. An invitation is a local manually shared token,
not an email delivery feature. Audit events cover document lifecycle and selected auth/member
actions; the audit log is not tamper-proof. Revocation and audit viewing have API endpoints;
an elaborate administration UI is deferred. Storage operations are not distributed transactions:
a crash between object and database operations can require reconciliation. No malware scanning
engine is installed. Local filesystem is default; S3 requires configured credentials and endpoint.
Do not expose the development server or optional object service to the internet.
