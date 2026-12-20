#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build backend
docker compose up -d --no-build --wait backend worker
docker compose exec -T backend python -m pip check
docker compose exec -T backend python -c 'from importlib.metadata import version; print("LangGraph:",version("langgraph"),"| MCP:",version("mcp"))'
docker compose exec -T backend python -m unittest discover -s tests -p 'test_agent_*.py' -v
python3 scripts/agent_smoke.py "$@"
docker compose ps
