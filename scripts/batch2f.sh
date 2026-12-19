#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config -q
docker compose build frontend
docker compose up -d --no-deps --no-build frontend
# Trigger Next's development compilation before checking TypeScript.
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
try:
    urllib.request.urlopen(base+"/api/v1/auth/me",timeout=30)
except urllib.error.HTTPError as e:
    if e.code!=401:raise
else:raise AssertionError("Anonymous auth/me should reject")
print("PASS: Frontend served and same-origin API proxy reachable")
PY
docker compose exec -T frontend ./node_modules/.bin/tsc --noEmit --incremental false
echo "PASS: Frontend TypeScript check"
python3 scripts/evaluate_retrieval.py "$@"
docker compose ps
