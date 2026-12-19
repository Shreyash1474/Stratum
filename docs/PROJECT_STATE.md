# Project state
Current batch: 1 — foundation and document ingestion.
Expected configuration: WSL Ubuntu, 4 logical CPUs, 3.7 GiB RAM, Docker; ports 47880 and 37880.
Source implementation: PostgreSQL/Alembic, Redis/Celery, Next.js, FastAPI, local storage,
registration, login, organization isolation, seven document parsers, synthetic dataset.
Verification in authoring workspace: Python syntax, shell syntax, static Compose YAML and 6 parser tests passed, including parsing all 70 generated documents across seven formats. Docker integration not run here.
Actual Docker build and end-to-end smoke tests on the user's machine are pending. Do not mark accepted until outputs confirm.
Pending Batch 1 enhancements: OCR, scanned samples, versioned/conflicting policies, stronger content validation,
batch uploads, audit events and storage lifecycle reliability. See README limitations.
Next action: execute scripts/setup.sh, verify all services and smoke tests, inspect UI.
Then address demonstrated failures and commit only verified work.
Next batch: Qdrant indexing, chunking, embedding, lexical/dense/hybrid retrieval, reranking and citation-backed answers.
Latest Git commit: not yet created. Deployment status: local dev only, not yet verified.

## Verified foundation checkpoint — 2026-12-19

- Docker builds completed successfully.
- All five Stratum services started.
- Six parser tests passed.
- Seven document formats passed integration testing.
- Tenant isolation, authentication, duplicate detection
  and deletion passed API integration testing.
- Generated 70 fictional business documents.
- Browser upload and page-level PDF extraction verified.
- Initial measured container memory: approximately 637 MiB.

Batch 1 remains in progress.
See docs/FEATURE_TRACKER.md for remaining acceptance items.
