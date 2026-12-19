#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(pwd -P)" == "$HOME/stratum" ]] || { echo "Run from the isolated ~/stratum checkout"; exit 1; }
remote="$(git remote get-url origin)"
[[ "${remote,,}" == *shreyash1474/stratum* ]] || { echo "Unexpected Git remote"; exit 1; }
docker info >/dev/null
if [[ ! -f .env ]]; then
  umask 077
  python3 - <<'PY'
import secrets
from pathlib import Path
Path(".env").write_text(f"POSTGRES_PASSWORD={secrets.token_hex(32)}\nPUBLIC_ORIGIN=http://localhost:47880\nCOOKIE_SECURE=false\n")
PY
fi
docker compose config -q
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait
docker compose exec -T backend python -m unittest discover -s tests -v
docker compose exec -T backend python -m app.demo_data /tmp/stratum-demo
mkdir -p datasets/generated
docker compose cp backend:/tmp/stratum-demo/. datasets/generated/
python3 scripts/smoke.py
docker compose ps
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'
