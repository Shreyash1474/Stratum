#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
python3 scripts/test_eval_registry.py
python3 scripts/eval_registry.py
docker compose build backend
docker compose up -d --no-build --wait backend worker
docker compose exec -T backend alembic current
python3 scripts/evaluation_registry_smoke.py
docker compose ps
