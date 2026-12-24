#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/test_semantic_judge.py
python3 scripts/prompt_catalog.py
python3 scripts/semantic_matrix.py "$@"
docker compose ps
