#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/test_rag_metrics.py
python3 scripts/rag_matrix.py --smoke
docker compose ps
