# Group 3E.1 — Document classification

## Architecture
The existing worker classifies normalized parsed text, independently of retrieval indexing. Each document version gets its own record. Model inference runs locally from a trusted build-produced scikit-learn artifact; no document data is sent to a hosted model. Build-time training writes both joblib pipelines, the dataset manifest and measured metrics into the image. The classifier verifies the selected file hash before loading. No external joblib uploads are accepted.

The migration adds a cascading classification table. The worker fences updates by generation and pending status. A queue or inference error is separate from parsing and indexing; the document owner can rerun classification. Existing documents can be classified individually on demand rather than triggering an expensive bulk rewrite. The owner's review is preserved across prediction reruns. Each record keeps the candidate, prediction, decision margin, model revision, timestamp, review and truncation information. The existing document ACL is checked on every API operation; only the document owner may review or queue, and category never grants permission. Review applies to a single immutable document version and is audited.

The model receives text only, not filename, department, organization ID, or label. NFKC and whitespace normalization are used; 32,000 characters is the maximum inference input. Short text, zero recognized features, truncated input or low decision margin becomes uncertain/other_unknown. The margin is not a probability, and unknown detection is not a guarantee against out-of-distribution predictions.

## Reproducible training
288 fictional Meridian Dynamics Group documents, 72 independently authored source families, 12 balanced classes, four layout variants per family. 144 training, 48 validation and 96 test documents. Each family belongs to exactly one split. Cross-split representative trigram similarity is checked. Layout wrappers are shared across classes; category labels are stored in metadata only. This is a small synthetic benchmark, not independently reviewed real enterprise data. Variants within a family are correlated and count separately, so effective sample size is smaller than the document count.

Compare TF-IDF (word unigrams/bigrams, English stop words, sublinear TF) with class-balanced logistic regression and LinearSVC, fixed seed 42. The pipeline fits vocabulary only on training. Select by validation macro F1, then validation accuracy, then stable model name. Decision-gap cutoff is selected using validation labels only, for maximum coverage with at least 85% validation accepted accuracy if feasible. Report raw held-out performance separately from selective performance. The held-out set never participates in selection or cutoff tuning. Actual per-class precision/recall/F1, confusion matrix, macro and weighted F1, accuracy, training duration, artifact size and warm single-item inference p50/p95 are in metrics.json. Timing excludes model loading, parsing, queue and network time.

```bash
docker compose exec -T backend python -m app.classifier_train --output /tmp/stratum-classifier
docker compose exec -T backend cat /app/ml_artifacts/metrics.json
```

## Observed local development results
| Model | Validation macro F1 | Test accuracy | Test macro F1 |
|---|---:|---:|---:|
| TF-IDF logistic regression | 0.2972 | 0.7083 | 0.6652 |
| TF-IDF linear SVM | 0.2417 | 0.7083 | 0.6697 |

Logistic regression is selected by validation, not by inspecting held-out results. Its margin filter accepted 44.8% of held-out samples with 95.3% accuracy among accepted samples. This is not calibrated confidence, and the weak validation result plus small number of families makes the selection unstable. Incident-report recall was 0.0 on this holdout for both classifiers; do not rely on automatic incident categorization. Different types of enterprise agreements and reports share vocabulary. This failure is recorded rather than tuning on the held-out data. Review is essential; collect independently labeled real documents with consent before claiming operational accuracy.

## Optional transformer comparisons
DistilBERT fine-tuning and BART-MNLI zero-shot classification are deferred, not implemented or benchmarked. DistilBERT would use pretrained contextual token representations and a trainable classification head, attention masks for padded tokens, and a configurable choice of frozen or trainable encoder weights. BART-MNLI uses natural-language inference (entailment, contradiction and neutral) to score hypothesized labels against input text; these scores are not calibrated document probabilities. Running additional transformer experiments alongside the existing local embedding/reranking runtime is not justified on the current limited WSL memory. An isolated future experiment should use identical grouped splits, record resource use, latency and model size, and compare quality to these baselines.

## Acceptance
`bash scripts/batch3e1.sh` builds only backend and frontend, applies migration, exercises training/serialization, checks frontend TypeScript and verifies real ingestion classification, owner correction, review persistence, permissions, uncertainty and deletion using live containers. The classification workspace displays the exact image-generated benchmark. Actual WSL acceptance is pending until the script is run.
