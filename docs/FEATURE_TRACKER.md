# Stratum Feature Tracker

## Batch 1 — Foundation and Document Intelligence

| Feature | Status | Verification |
|---|---|---|
| Environment isolation | Verified | WSL and Docker inspection |
| Docker infrastructure | Verified | Five running services |
| PostgreSQL migrations | Verified | Existing database upgraded |
| Authentication | Verified | API and browser checks |
| Organization invitations | Verified | Single-use invitation tests |
| Tenant isolation | Verified | Cross-tenant access rejection |
| Document parsing | Verified | Seven automated tests passed |
| Seven document formats | Verified | End-to-end ingestion tests |
| Duplicate detection | Verified | Duplicate upload rejected |
| Document deletion | Verified | API integration tests |
| Source provenance | Verified | Page and row-level inspection |
| Enterprise dataset | Verified | 74 fictional documents |
| Failure handling | Verified | Corrupt document acceptance tests |
| Transient recovery | Verified | Content integrity after retry |
| OCR | Verified | Scanned PDF extraction |
| Version management | Verified | Historical content and ordered versions |
| Document permissions | Verified | Private and shared access controls |
| Permission revocation | Verified | Family-level access revocation |
| Audit trail | Verified | Tenant-scoped audit checks |
| Document persistence | Verified | Sign-out and re-login |
| S3-compatible storage | Verified | Live upload, checksum and deletion |
| Local storage restoration | Verified | Default runtime restored |
| Frontend type checking | Verified | TypeScript check passed |
| Browser workflow | Verified | User acceptance confirmation |

## Development Rules

- Verify every major feature before advancing.
- Run targeted tests for changed functionality.
- Run full regression tests at meaningful milestones.
- Maintain reproducible acceptance evidence.
- Never commit secrets, private data or model weights.
- Maintain descriptive, feature-oriented commits.
- Document limitations honestly.
- Update project state before completing each batch.

## Known Limitations

See README.md and docs/BATCH1_UPGRADE.md.

Batch 1 is a verified local development foundation,
not a production deployment or security certification.

## Batch 2 — Core RAG and Retrieval

Awaiting approved Batch 2 development prompt.

## Batch 2 — Core RAG System

| Feature | Status |
|---|---|
| Document chunking | Verified |
| Embedding inference | Verified |
| Qdrant vector indexing | Verified |
| Hybrid retrieval and RRF | Verified |
| Cross-encoder reranking | Verified |
| Grounded LLM generation | Verified |
| Citation authorization | Verified |
| Conversation persistence | Verified |
| Retrieval inspection studio | Verified |
| Knowledge assistant frontend | Verified |
| Retrieval evaluation | Verified |
| Final UI/UX refinement | Deferred |
| Separate MiniLM benchmark | Deferred |

See BATCH2_COMPLETION.md for acceptance results.
