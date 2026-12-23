#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/test_chunk_matrix.py
python3 scripts/test_eval_registry.py
python3 scripts/chunk_matrix.py "$@"
docker compose ps
