# Group 5X.1 — Signature interface

Status: local build and fixture browser acceptance passed; WSL visual
acceptance pending. Applies on top of the applied 5B.1 patch. The existing
Batch 4 partial benchmark checkpoint is unchanged.

## Design

- Obsidian/copper dark theme and warm paper light theme, shared semantic tokens,
  compact navigation and typography, copper favicon, no remote asset requests.
- Compact metrics instead of a hero and circular gauge. Real document readiness
  shown as a bar and percentage; empty data stays unavailable.
- Interactive knowledge index atlas: groups actual accessible records by
  department/type; filename search, selected record inspection, status,
  version, metadata, chunk/vector counts and authorized source navigation.
  One tile per document record. This is a metadata-based index map, not
  an inferred semantic knowledge graph. No fake links or traffic.
- Compact ingestion controls and upload zone, preserving previous behaviors.
- Existing recent activity, source inspection, command palette, sign-in,
  theme persistence and role-based management remain functional.
- No extra dependencies or changes to the backend, data, model configuration,
  authorization or hosted API usage. Existing bounded 100-record snapshot applies.

## Verification

- TypeScript and production Next.js build passed locally.
- Existing shell and command-center fictional API fixture browser suites passed,
  including atlas search/grouping/source navigation, ingestion filtering,
  read-only controls, upload failure handling, light/dark and mobile layout.
- WSL: run scripts/batch5x1.sh; verify the real document atlas and colors.
  Do not mark live acceptance until user approves.
- 5X.2+ remain planned: measured RAG execution visualizer, source-backed graph,
  retrieval comparisons, workflow/failure replay, model lab and observability.
  Full-library filtering and authenticated PDF preview remain outstanding.
