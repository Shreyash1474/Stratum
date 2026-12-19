# Group 2A — Source-aware chunking

Batch 1 source sections are retained unmodified. Migration 0003 introduces a separate
chunk lifecycle and relational chunk records. Existing documents are backfilled without
re-uploading files. New parsed files enqueue a chunking job. Rebuilds use a generation
number and atomic replacement; failed or pending chunks are not exposed. Document
authorization is rechecked at chunk inspection. Database foreign keys cascade deletion.

## Strategies
- Fixed: deterministic lexical token windows with overlap.
- Recursive: preferential paragraph, line and sentence punctuation boundaries within each source section.
- Structural: respects the stored source section and heading path when available; table rows carry first-row context.
- Table: uses existing row/cell locators with repeated first-row context, not invented column names.
- Parent-child: larger source windows with smaller overlapping child retrieval chunks.
- Semantic: adjacency-based sentence embedding cosine boundary algorithm. The interface is implemented,
  but real model execution and API activation are pending Group 2B. Mock testing does not establish model quality.

Chunk IDs are UUIDv5 derived from document version, configuration, source offsets and content hash.
Each chunk records source section positions and exact character offsets, along with available page,
spreadsheet and row data. Structured document metadata is joined from the current document record;
permissions are evaluated dynamically rather than copied into immutable chunk rows.

A lexical token count is a planning estimate and is explicitly labeled. It is not a model token count.
Group 2B must check the selected encoder's real tokenizer and prevent silent truncation.
Sizes 256/512/1024 are experimental settings, not guarantees for any embedding model.
A table row that cannot fit is rejected rather than silently omitting cells or units.
Complex table fidelity remains limited by the Batch 1 parser; first row context is not guaranteed
to be the actual header. PDF pages do not invent headings or exact bounding boxes.

## Runtime
No additional model weights or dependencies are required in Group 2A.
The owner can re-chunk a parsed document; authorized readers can inspect chunks.
A stale chunking job can be explicitly rebuilt after ten minutes. Durable automatic recovery
and vector-state synchronization will be extended in Group 2B.

Run `bash scripts/batch2a.sh` for targeted tests and existing-document backfill.
