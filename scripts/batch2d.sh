#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build inference
docker compose build backend
docker compose up -d --no-build --wait
# Warm embedding first so model downloads never overlap.
docker compose exec -T backend python -c 'from app.embedding import EmbeddingProvider; print("Embedding ready:",EmbeddingProvider().info()["model"])'
docker compose exec -T backend python -m unittest discover -s tests -p test_context_selection.py -v
python3 scripts/context_smoke.py
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $(docker compose ps -q)
docker compose ps
