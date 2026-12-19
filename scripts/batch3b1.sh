#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build backend
docker compose up -d --no-build --wait backend worker
docker compose exec -T backend python -m unittest discover -s tests -p test_llm_gateway.py -v
docker compose exec -T backend python - <<'PY'
from app.llm import Config,Gateway
from app.chat_store import used_requests
cfg=Config()
assert cfg.provider=="groq" and cfg.status()["configured"]
assert Gateway(cfg).backup is None,"Keep fallback disabled for primary acceptance"
print("Primary provider:",cfg.provider,cfg.model)
print("Daily budget:",cfg.daily_limit,"used:",used_requests(cfg))
PY
python3 scripts/advanced_retrieval_smoke.py --generation-only
