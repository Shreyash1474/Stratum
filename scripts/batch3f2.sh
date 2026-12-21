#!/usr/bin/env bash
# No image rebuild; benchmark the already-verified 3F1B runtime.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose ps
python3 scripts/test_evaluate_advanced.py
# One consolidated regression run; no repeating all ML training or ingestion suites.
docker compose exec -T backend python -m unittest discover -s tests -v
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit --incremental false
echo "PASS: Frontend TypeScript check"
python3 scripts/evaluate_advanced.py "$@"
python3 scripts/batch3_integration_eval.py
docker compose ps
echo "GROUP 3F2 CONSOLIDATED ACCEPTANCE FINISHED"
