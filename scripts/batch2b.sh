#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build inference
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait
docker compose exec -T backend python -m app.index_cli
python3 scripts/index_smoke.py
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $(docker compose ps -q)
docker compose ps
