#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build backend
docker compose build frontend
docker compose up -d --no-build --wait backend worker inference qdrant
docker compose up -d --no-deps --no-build frontend
python3 - <<'PY'
import time,urllib.request,urllib.error
base="http://127.0.0.1:47880"
for i in range(30):
    try:
        with urllib.request.urlopen(base,timeout=60) as r:
            assert r.status==200 and b"Stratum" in r.read()
        break
    except (OSError,AssertionError):
        time.sleep(2)
else:raise SystemExit("Frontend not available")
print("PASS: Frontend served")
PY
docker compose exec -T backend python -m unittest discover -s tests -p test_privacy.py -v
docker compose exec -T backend python -m unittest discover -s tests -p test_llm_gateway.py -v
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit --incremental false
echo "PASS: Frontend TypeScript check"
docker compose exec -T backend python -m app.privacy_eval
python3 scripts/privacy_smoke.py "$@"
docker compose ps
