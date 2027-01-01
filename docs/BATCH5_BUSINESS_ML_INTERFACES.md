# Batch 5F — Business and machine learning inspection

Baseline: GitHub main 132022f, accepted Batch 5E. Existing Batch 3
deterministic financial, contract, report, classification, entity and anomaly
engines and Batch 5 approval, citation and document lifecycle flows are retained.
No new backend routes, model activation, data retention or hosted LLM calls.

## Implementation

- Financial calculations: prefer a wholly numeric column as the initial value
  column when available (all original choices remain available). Display
  excluded rows and navigate to the exact source version of a completed result.
- Contract and policy comparisons: recorded assessment counts and filters,
  including fields without evidence, with exact-version source navigation from
  excerpts. Counts are fields, not compliance scores.
- Classification and entity extraction: open the selected source version without
  changing prediction or review behavior.
- Business reports: navigate from citations with recorded document IDs and
  versions; never infer document identity from the filename.
- Anomaly results: count review statuses only among returned flagged rows,
  filter by recorded status, show a conserved score histogram, and expose
  recorded flag and score-minus-threshold for individual transactions. A
  constant-score distribution has one bin; nonfinite input has no distribution.
  Scores and thresholds are model-specific and are not fraud probabilities.
- Model registry: select any recorded classifier and validation/test split;
  switch between counts and actual-row percentages, inspect per-class support,
  predicted totals, precision, recall and F1. Undefined ratios are shown as —;
  zero-support rows do not get invented percentages. Matrix metrics are derived
  from recorded confusion counts, and registry aggregate metrics remain
  unchanged. Compare recorded anomaly holdouts side by side without changing
  which model is active. Synthetic holdouts are not real-world estimates.

Source links navigate by exact document ID; the existing source inspector
rechecks authorization. Navigation leaves the current analysis workspace;
unsaved local results are not persisted. No new source access is granted.

## Verification

Local TypeScript, Next.js production build and all seven data-test suites
passed. Browser fixture prepared and Python syntax checked, not executed:
the local Chromium executable is unavailable. WSL build and interactive
acceptance remain pending. Existing outstanding successful live citation
acceptance and full browser regressions remain tracked.

Run `bash scripts/batch5f.sh` on WSL. With the existing fictional demo data:

1. Model registry: switch classifiers, split and display; compare per-class
   metrics against the visible confusion counts; confirm anomaly holdout labels.
2. Anomaly detection: analyze the existing transaction demo CSV, inspect
   distribution and review filters, expand a returned flagged row, and open
   the exact source version.
3. Financial intelligence: inspect a valid worksheet range; numeric value
   defaults when available. Calculate with appropriate currency, verify result
   and open source version. No changes to approval rules.
4. Contract & policy: compare demo agreements without hosted classification;
   filter by a recorded status, inspect a quote, open source version.
5. Inspect classification, entity and authorized saved-report source handoffs.
   For a revoked source, the inspector must reveal no document content.

Optional browser fixture:
`python scripts/frontend_ml_inspection_browser.py --base http://127.0.0.1:47880`
uses fictional API responses; it does not substitute for live acceptance.


## Live acceptance checkpoint — 2027-01-01

- WSL Docker frontend build passed.
- Frontend HTTP 200 and TypeScript passed.
- All seven automated data-test suites passed.
- Interactive confusion matrix counts and percentages verified.
- Per-class precision, recall, support and F1 displayed.
- Linear SVM test accuracy 0.7083 and macro F1 0.6697
  across 96 synthetic holdout documents.
- Incident-report recall limitation retained.
- Robust statistics and Isolation Forest comparison inspected.
- Anomaly analysis: 100 transactions, 70 scored,
  30 history-only and six flagged.
- Score distribution and review-status filtering verified.
- Numeric Amount column automatically selected.
- Financial sum: INR 780 across 39 selected rows,
  with zero excluded rows.
- Contract assessment: two matching wording,
  seven different wording and twelve missing candidates.
- Source navigation to corresponding document versions
  confirmed by operator.
- Core manual browser acceptance passed.
- Full automated browser regression and revoked-source
  browser acceptance remain pending.
