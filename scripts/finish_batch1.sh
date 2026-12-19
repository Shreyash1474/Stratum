#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f .env
docker compose config -q
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait
docker compose exec -T backend python -m unittest discover -s tests -v
docker compose exec -T backend python -m app.demo_data /tmp/stratum-demo-v2
mkdir -p datasets/generated
docker compose cp backend:/tmp/stratum-demo-v2/. datasets/generated/
python3 scripts/batch1_finish_smoke.py
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit
docker compose ps
