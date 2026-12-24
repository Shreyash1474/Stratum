# Batch 5X.4 — Source-backed Knowledge Graph Explorer

Status: local build, TypeScript, graph browser fixtures and frontend
regressions passed; live WSL multi-document acceptance passed. Baseline: 579e977.

## Scope and semantics

A new Knowledge graph workspace under Intelligence depicts the bipartite
document–entity occurrence network from existing local NER records.
It is not a relationship extraction model, semantic knowledge base,
graph database or inferred fact store.

- Select up to six ready documents from the authorized current library list.
  Explicit Build graph / Reload graph performs a sequential GET /entities/{id}
  with limit=100, offset=0 for each selected record. No extraction jobs are
  created and no hosted inference/API credits are used.
- Each label node groups the exact (entity_type, normalized_value) pair across
  the loaded occurrences. Case variants remain separate when the backend
  normalized values differ. This is an exact label grouping, not real-world
  identity resolution. Every edge is supported by at least one occurrence from
  that particular document version; no entity-to-entity claims are inferred.
- Business types: organization, location, contract ID, policy ID, supplier ID,
  invoice ID and purchase order ID. Person and email types, amounts, dates,
  other types, and rejected or unknown-review-status mentions are excluded
  from this view. This is a display scope, not a PII guarantee.
- Source count counts distinct document/version pairs; mention count counts
  unique occurrence IDs within those sources. Identical names in different
  locations retain separate source occurrences.
- Filter by business label/type, shared labels, and confirmed-only review.
  Render up to 24 labels ordered by document and mention count, explicitly
  show the count of matching labels beyond the display cap. Search narrows
  the loaded sample rather than querying the entire knowledge base.
- Clicking a document or label highlights the links and opens its source
  occurrence inspector. The inspector lists original text, document version,
  parsed section locator, offsets, method, model and review status, and
  provides an authorized document-library navigation action. No guessed
  cell/page precision or raw byte offsets.
- Canvas paths connect actual DOM node positions; buttons provide keyboard
  interaction, internal scrolling on smaller viewports, light/dark themes.

## Bounds and authorization

Uses existing cookie-authenticated API and ACLs, with no new backend endpoints,
database schema, models or packages. Snapshot lives in the graph component
only, cleared on navigation/change of selected sources and when the workspace
document list no longer includes a selected ready version. Reads are bounded,
sequential, abortable. A 401 triggers the existing session expiry handler;
403/404 are shown as unavailable and no old occurrence data retained. Source
document version mismatch discards that response's occurrences. Error,
pending, not extracted and partial coverage remain distinct, with loaded and
reported occurrence counts shown. Refresh requires explicit user action.
This is not continuous permission revalidation or full-library graph coverage.

## Verification

Local Next.js production build, TypeScript, and browser fixtures (fictional
intercepted API responses only). Graph acceptance checks explicit source
scope, GET request bounds, exact label and case-sensitive grouping, occurrence
provenance, rendered connections, confirmation/rejection filters, partial
coverage, access denial, version mismatch, parent document removal, source
navigation, theme and responsive layout. Previous Evidence Delta, Intelligence
Canvas, Command Center and frontend shell fixture suites passed.

Live WSL check: select supplier agreement A, supplier agreement B and vendor
security policy documents if available, build graph, inspect source links,
test shared-only filter and confirmed-only filter. If no extraction ready,
a document manager can use the existing Entity intelligence extraction action.
No claims about real graph counts until observed. Full Batch 5, Batch 4
(4B.4B 16/20 metrics), and deployment remain open.


## Verified live acceptance — 2026-12-25

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- Three authorized documents loaded successfully.
- All 21 extracted occurrences retrieved.
- Seven visible business entity labels and nine graph links.
- Two shared entity labels observed across supplier agreements.
- Source provenance and review status displayed correctly.
- Shared relationship paths observed in the live browser.
- No hosted generation required.
- Local browser regression and filter tests passed.

Known limitation: organization extraction boundary errors observed
in Atlas Systems Effective and Nimbus Supply Effective.
Preserved for subsequent NER quality evaluation.
