#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait
docker compose exec -T backend python -m unittest discover -s tests -p test_chunking.py -v
docker compose exec -T backend python -m app.chunk_cli
python3 scripts/chunk_smoke.py
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit
docker compose ps
