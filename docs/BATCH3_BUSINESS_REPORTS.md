# Group 3D.2B — enterprise reporting and secure export

Report types: financial analysis, contract comparison, policy comparison,
document intelligence and cross-document research. Anomaly investigation
reports depend on real Group 3E anomaly results, and are not implemented yet.

Financial and clause endpoints accept an explicit save_report=true query
parameter. The trusted completed result is captured by the server, never
submitted as an editable result from the browser. The approved durable action
path saves only after the approved result is completed; report save failure
is disclosed separately and never erases the completed computation. The
existing read-only agent execution semantics otherwise remain unchanged.
Document/research reports are generated from a saved cited answer using
only conversation and turn identifiers, never a new client-provided answer.
Single-document reports require a single source; cross-document research
requires citations to at least two distinct documents. No new model call is
made during export. Model metadata is from the actual recorded execution.

Migration 0008 adds user-private PostgreSQL report snapshots and a normalized
document-version/checksum manifest. Report generation, list, read and export
revalidate tenant membership and all source grants; chat-derived reports
also revalidate the stored vector generation IDs. Export rechecks after
rendering. A source deletion trigger removes linked reports, including
multi-document reports. A report can be explicitly deleted by its owner
even if source access was revoked. Reports expire from access after 30 days;
cleanup of an owner's expired rows occurs on the next save, or when a
linked source/membership is deleted (no periodic physical retention job).
Maximum 50 unexpired reports per user, one MB JSON payload, 40 documents,
100 source vector IDs. No claim of encrypted-at-rest storage. Previously
downloaded files cannot be revoked. Source authorization protects access,
not files already copied outside the application.

JSON contains title, request description, executive summary, findings,
supporting evidence, citations, numeric calculations (if applicable), review
items, limitations, actual generation timestamp, model identifiers, execution
ID. Markdown uses escaped literal source content, with source citations and
financial inputs; CSV uses original server decimal values and escapes
formula-like text fields to prevent spreadsheet formula injection. Nonfinancial
CSV is rejected. No LLM-generated chart points, HTML or spreadsheet formulas.
Report export is an authenticated attachment with no-store header. PDF export
is deferred (optional in specification). Financial report inputs and results
are not financial advice; contract/policy report assessments are bounded
evidence comparisons, not legal compliance conclusions.

UI opt-in save checkboxes and export buttons are attached to Financial
analysis and Contract intelligence. The assistant offers saving cited turns.
Business reports is the private report library: refresh, inspect, download
and delete. Local render tests cover literal Markdown, exact decimal CSV,
CSV injection protection and rejecting CSV for a nonnumerical report.
Live tests cover automatic trusted capture, approved durable capture, exact
calculation snapshot, owner isolation within a tenant, revoked grant
invalidation, document deletion invalidation, policy/contract export,
and optional real hosted cited-answer reports. Run scripts/batch3d2b.sh
--generation. Browser and migration acceptance still required.
