# Batch 5G — Evaluation, operational diagnostics and audit

Baseline: GitHub main 36461fa, Batch 5F core acceptance. Preserve existing
Obsidian/Copper UI, retrieval, workflows, privacy, business and ML features.
No backend change, migration, provider call, evaluation run or new retention.

## Evidence boundaries

- Evaluation evidence is a versioned, static synthetic snapshot, not a live
  result or production accuracy claim. The build/check script extracts the
  documented 16 retrieval rows (four strategies at four cutoffs) from
  docs/evaluation/BATCH2_RESULTS.md. The UI switches K and ranking metrics,
  and displays the original reported P50 and P95, not fresh timings.
- The registry inventory is copied from evaluation/registry.json, keeping
  per-dataset counts, original splits, review designations and checksums.
  Counts do not imply execution coverage or independent cases across datasets.
- RAGAS shows the explicitly documented 16/20 completion and four G008
  metrics pending provider capacity. The exact committed checkpoint table supplies all 16 published scores,
  rounded there to six decimals. Four G008 cells are pending, not zero.
  Recorded G003 evaluator disagreement and 54 historical reservations are
  displayed separately. No incomplete cohort average or invented values.
- The operator-only evaluation DB, prompts, attempts and private evidence
  remain inaccessible through tenant APIs. The snapshot carries its baseline
  and source paths. The Python check compares it byte-for-byte to the
  documented source transformation; when a new checkpoint is accepted,
  explicitly revise the snapshot and its provenance.

## Operational diagnostics

Three independent, manually refreshed GET probes use existing authenticated
models/status, privacy/policy and documents/library endpoints. Each records
a browser-request-plus-JSON-processing duration and check time. Failed checks
are unavailable rather than zero or healthy. A configured provider is not
proof of connectivity. The daily reservation counter is shared per provider
within the deployment, reset by UTC date, not a provider-side quota or count
of successful answers. The UI does not run generation checks, consume
provider requests, probe services directly or display credentials. The
document summary is ACL-scoped. No uptime, worker health, throughput,
CPU/RAM, global latency percentiles or security certification is claimed.

## Security audit

Use the preexisting authenticated /audit endpoint, which enforces owner role
and organization scope on the server. Members see a restriction without
requesting audit records. On error/denial, clear records. Request 31
records per page, display at most 30, and use the extra record only to
determine whether a next page may exist. Filter only the current page;
offset pagination may shift when new events arrive. Display event ID,
recorded time, action and nullable actor/document references; no payloads,
document names, content or links inferred from them. Null actors may be
system-created or deleted accounts. This is not a tamper-proof SIEM or
complete intrusion detector. Existing privacy controls and authorization
remain unchanged.

## Validation

Local TypeScript, production Next.js build, snapshot check and eight
automated data suites are the patch preparation checks. Browser fixture
syntax is checked, but full automated browser acceptance is not claimed.
WSL and core visual acceptance remain pending.

Run bash scripts/batch5g.sh on WSL, then verify:
1. Evaluation evidence: switch K=5 to K=10 and metric to recall. Check that
   hybrid rerank recall changes to 0.994 at K=10 and that the original
   latency remains historical. RAGAS reads 16/20, with four pending values explicitly marked and G003
   evaluator disagreement retained. Check registry lineage.
2. Operational diagnostics: verify all three endpoint snapshots, refresh,
   inspect per-check times, and confirm generation configuration does not
   imply provider connectivity. No hosted requests are required.
3. Security audit: inspect recent records, filter current-page actions,
   paginate if there are enough events, and refresh. As an existing member
   (if available), verify owner restriction; do not create an account
   merely to claim acceptance. Browser fixture also covers simulated
   denial, state clearing and member no-fetch.
4. Ensure existing Privacy and Agent workflows navigation still works.

Optional isolated UI fixture using local frontend:
python scripts/frontend_assurance_browser.py --base http://127.0.0.1:47880
It intercepts API requests with fictional responses. It does not prove live
backend authorization or run the evaluation. Existing full browser, citation,
revoked-source acceptance and Batch 4 remain open.


## Live acceptance checkpoint — 2027-01-01

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- All eight automated data-test suites passed.
- Evaluation snapshot consistency check passed.
- Interactive retrieval metric selection verified.
- Hybrid reranker Recall@10 0.994, Hit@10 1.000,
  MRR 0.878 and nDCG 0.910 displayed.
- All 16 recorded RAGAS metrics displayed.
- Four G008 metric evaluations remain pending.
- G003 evaluator disagreement retained without adjustment.
- Frozen dataset registry displayed.
- Groq GPT-OSS 120B configuration verified.
- Privacy configuration diagnostics displayed.
- Eleven accessible document versions, all ready,
  with zero failed documents.
- Organization audit event register displayed.
- Current-page audit action filtering verified:
  three of thirty records matched anomaly.analyze.
- Core manual browser acceptance passed.
- Full automated browser regression, live member-access
  denial and pagination acceptance remain pending.
- No new hosted evaluation requests initiated.
