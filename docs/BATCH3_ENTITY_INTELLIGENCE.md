# Group 3E.2A — entity extraction and provenance

## Components
- spaCy 3.8.11 and official English CPU model en_core_web_sm 3.8.0 (MIT model license); only tok2vec and NER are loaded. Official metadata: https://github.com/explosion/spacy-models/blob/master/meta/en_core_web_sm-3.8.0.json
- Supported model categories: PERSON, ORG, GPE/LOC/FAC, DATE, MONEY, PERCENT. Mappings are explicit; model output is a candidate, not a verified fact.
- Enterprise rule version stratum-enterprise-ner:1: contract, invoice, purchase order, policy, supplier IDs with explicit digit-bearing prefixes, quarter, named effective/expiration ISO dates, currency amounts, percentages and email addresses.
- Rule spans take precedence over overlapping generic model spans. Offsets are Python Unicode code point offsets, zero-based, end-exclusive in the exact parsed section. Original text is never normalized before computing offsets; normalized values are separate. Spreadsheet locator retains parsed row/cell range, not a guessed individual cell. No fuzzy organization merging or implied currency conversion. Dollar symbol remains ambiguous; date values without a deterministic rule retain their exact wording. Named effective/expiration dates are candidates, not legal interpretations.
- One persisted occurrence per document version, section, type and exact span. Stable UUID5 based on source identity and raw text. Identical mentions in different positions remain separate so citations are not lost. Same-model reruns preserve review of unchanged occurrences.
- Entity worker runs automatically after parsing, and can be queued for existing documents by their owner. Processing bounded to 120,000 characters, 800 sections, 12,000 characters per section and 3,000 occurrences. Partial status explicitly indicated; no completeness guarantee. Worker memory limit raised from 450 to 600 MiB because scikit-learn and spaCy may both be resident. No additional service or hosted inference.
- Document ACL enforced on reads and query results; only owner can extract/review. Generation fencing and document lock prevent stale publication. FK cascade removes data on deletion. Review decisions are audited; do not influence authorization or retrieval. No raw source data in task error output.

## Evaluation
Run `docker compose exec -T backend python -m app.entity_eval` for actual inference against seven fixed synthetic examples. Exact-span and exact-label match, per-type and micro P/R/F1, explicit false positives and false negatives, warm elapsed benchmark. No quality claim until measured; fixture is tiny and not representative.
Optional comparison: https://huggingface.co/dslim/bert-base-NER documents MIT license and CoNLL-2003 PER/ORG/LOC/MISC capabilities. It does not support the financial/business ontology. In a separate environment with compatible Transformers and PyTorch installed, use a reviewed locally downloaded safetensors snapshot:
```bash
PYTHONPATH=backend python -m app.entity_transformer_eval --model-dir /path/to/local/dslim-snapshot
```
The script compares the shared person/organization/location exact spans only. Optional runtime/model not installed or tested here. No simultaneous transformer service or fabricated performance numbers.

## Acceptance
`bash scripts/batch3e2a.sh` builds backend/frontend, migrates, verifies real spaCy inference, deterministic rules, fixture metrics, frontend types, live automatic extraction, exact source offsets, business normalization and search, tenant isolation, review persistence and deletion. Actual Docker acceptance pending. PII detection, masked previews, redacted exports, and external-provider policy are Group 3E.2B; this patch does not claim PII protection.
