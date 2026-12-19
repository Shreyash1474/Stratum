#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build backend
docker compose up -d --no-build --wait backend worker
docker compose exec -T backend python -m unittest discover -s tests -p test_query_intelligence.py -v
python3 scripts/query_smoke.py "$@"
docker compose ps
