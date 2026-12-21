# Group 3E.3 — financial anomaly investigation

## Design and supported scope

Local accounts-payable screening, not a fraud classifier or investment tool.
A flagged transaction requires investigation; no allegation is generated.
The strict CSV schema (in order) is:

```text
transaction_id,transaction_date,department,supplier,category,amount,currency,payment_method,invoice_id,purchase_order_id,reporting_period,budget_category,budget_amount
```

31–1800 nonblank chronological transactions; one physical CSV line per transaction.
Positive INR decimal amounts and declared positive **per-transaction** budget
(not the whole department's monthly budget), ISO dates and matching YYYY-MM
period. Unique transaction IDs; repeated invoice IDs are allowed and detected
per supplier. No formula evaluation, FX conversion, header guessing, XLSX
mapping or silent row skipping. Reject labels and unknown columns. Original CSV
bytes are read from authorized immutable storage, SHA-256 checked, not reconstructed
from RAG chunks. Original raw decimal strings and CSV row locators are returned.
No source data leaves Stratum through any hosted provider for this feature.

## Reproducible ML

The existing scikit-learn/NumPy/joblib dependencies are sufficient. The
synthetic generator creates variable normal amounts, supplier/department histories,
weekday/weekend cadence and intentionally overlapping anomalous patterns.
Injected labels are a separate CSV used only for evaluation; no label, ID or
raw supplier/category identity is a model input. Supplier and department
identifiers are used only as grouping keys. Injections of supplier, department
and historical spend deviations share an amount-shift mechanism; this is
not a realistic independent simulation of every fraud/expense category.
The initial 30 rows are warmup, never scored. All features use strictly earlier
ledger rows (same-day order is input row order), including earlier rows in
validation and test. No future information is used. New suppliers fall back
to department, then global prior median; a new reference is identified in
the output. Prior anomalies can affect history. Rolling windows cover the
current and previous six dates; same-day earlier transactions count.
Features: log amount, log ratios to prior department and supplier median,
supplier frequency/gap, seven-day spend ratios, repeated same-amount payment,
duplicate invoice, log transaction budget ratio, day of week. Amounts are
validated in Decimal and converted to float for ML only. Results are scores,
not accounting totals or exact financial calculations.

Robust baseline uses positive scaled deviation from training feature medians,
MAD × 1.4826 with IQR/1.349 and a floor as a fallback; explicitly weighted
duplicate/repeated-payment indicators. Isolation Forest uses random feature
and split selection; shorter average path lengths imply stronger outliers.
Its score is negative score_samples (higher = more unusual), never a fraud
probability. Contamination is auto for the estimator; the review threshold
is separately selected on validation F1 among quantile candidates. Labels do
not train the forest or filter training rows. The chronological split is
60/20/20 by calendar days by default; validation selects thresholds and
preferred model; untouched final test labels are used only for reporting.
More/default/fewer presets are frozen from validation. Different algorithms
have different score scales; don't compare raw scores across models.

Metrics include precision, recall, F1, average precision (PR summary),
ROC-AUC, FPR, precision at top 10%, confusion counts, batch scoring latency
per transaction and throughput (excludes feature construction, I/O, API).
Evaluation is synthetic and small, with simplified transaction assumptions.
False positives and misses are expected. No automatic retraining or blocking
payments. Descriptive median ratios and explicit rule triggers are separate
from the actual model score; they are not feature attributions for the forest.

## Registry and commands

Build registers both trusted models in the read-only image directory
`/app/ml_artifacts/anomaly`. Registry stores the immutable artifact hash,
feature version/config, training dataset and label hashes, seed, timestamps,
split counts, parameters, dependency versions and real metrics. The model
version binds the artifact and review thresholds. Loading checks hash,
dependency versions and forest type/dimensionality. No API accepts artifacts
or arbitrary filesystem paths. Metadata also exposes existing classifier
benchmark. Registry registration is image-build/CLI based, not a mutable
database registry or a new MLflow deployment. The active default is selected
on validation. Operator can explicitly set `ANOMALY_MODEL=robust_statistics`
or `isolation_forest` in the local .env and recreate backend (no build
needed); rollback is changing back or restoring the prior trusted image.
Individual inference can select either registered model for comparison.
No changes to classifier selection in this group.

Inside the controlled backend image (write only to a temporary directory):

```bash
python -m app.anomaly_data --output /tmp/anomaly-data --seed 42
python -m app.anomaly_train --output /tmp/anomaly-experiment --dataset-dir /tmp/anomaly-data --seed 42
python -m app.anomaly_model --input /tmp/anomaly-data/transactions.csv --model isolation_forest
```

The train command also generates data when --dataset-dir is omitted; explicit
inputs must match the declared synthetic generator. Parameters include days,
trees, seed, training fraction, validation fraction. JSON registry, separate
label/transaction CSVs, evaluation CSV and Markdown experiment are generated,
not tracked in Git. Inference command uses the registered image artifacts,
not the experimental temporary model.

## APIs, review and UI

- GET /api/v1/ml/models: authenticated model registry + synthetic metrics.
- POST /api/v1/ml/anomalies: exact authorized CSV, model and threshold preset;
  bounded serialized inference, all scored rows with features, computed prior
  baselines, rules, score, threshold and document SHA/version/row references.
  ACL checked initially and again after local inference, before response.
- PUT /api/v1/ml/anomalies/review: document owner only. Recompute and verify
  flagged row, source scope and current model version. Persist the status
  keyed by document/version/model-version/row with reviewer timestamp.
  Changes are audited, shared with authorized readers, removed with document
  deletion, and never fed back as training labels.
- Anomaly investigation workspace supports model/preset selection, actual
  totals, score distribution, filters, paginated details and review statuses.
  The detailed integrated model registry/workflow inspector is part of 3F.

## Acceptance

`bash scripts/batch3e3.sh` builds only changed services, starts existing
dependencies, runs focused tests, prints actual image registry, validates TS,
and exercises live source scoring on both models, known injected large payment
and duplicate invoice, threshold ordering, exact provenance, denied
unauthenticated/foreign/private reads, grant, owner-only review, stale version,
warmup row rejection, persisted status, revocation and deletion. No hosted
inference is needed. Create a fictional 100-row browser demo:
`python3 scripts/anomaly_smoke.py --demo /mnt/c/Users/Dell/Downloads/stratum-anomaly-demo.csv`.
Select robust statistics, default threshold, investigate TX-00100 / CSV row 101,
save review, rerun and verify status; compare Isolation Forest. Actual counts
can vary with model version. Do not treat model score or synthetic precision as
real fraud accuracy.

Optional LOF, SHAP, LoRA/PEFT and quantization are not required here; no
unsupported fine-tuning or benchmark claims.
