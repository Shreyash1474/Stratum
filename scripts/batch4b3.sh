#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/test_eval_registry.py
python3 scripts/test_grounding_metrics.py
python3 scripts/grounding_eval.py "$@"
docker compose ps
