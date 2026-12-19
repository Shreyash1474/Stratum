# ADR 001 — Initial Architecture

Status: Implemented and verified

## Decision

Use a modular FastAPI backend, Next.js frontend,
PostgreSQL, Redis and Celery background worker.

## Rationale

- Independent application and processing responsibilities.
- Lightweight development configuration.
- Compatibility with CPU-only WSL environments.
- Isolated Docker networks and persistent volumes.
- Extensibility for the future RAG pipeline.

## Trade-offs

- Local document storage is used initially.
- Vector indexing is deferred to Batch 2.
- Advanced production security and observability
  require additional implementation.

## Observed Resource Usage

Initial measured Stratum container memory: approximately 637 MiB.
