#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
git diff --check
python3 scripts/evaluation_snapshot.py --check
docker compose build frontend
docker compose up -d --no-deps --no-build frontend
python3 - <<'PY'
import time, urllib.request
for attempt in range(60):
    try:
        with urllib.request.urlopen("http://127.0.0.1:47880/",timeout=10) as response:
            if response.status == 200:
                print("PASS: Stratum frontend HTTP 200")
                break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("Frontend did not respond")
PY
docker compose exec -T frontend npm run typecheck
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_answer_evidence_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_chat_stream.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_retrieval_run_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_workflow_trace_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_workflow_approval_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_business_range_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_ml_inspection_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_assurance_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_demo_data.cjs
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_frontend_refresh.cjs
python3 -m py_compile scripts/frontend_regression.py scripts/frontend_bundle_report.py scripts/frontend_*_browser.py
docker compose ps frontend
echo 'GROUP 5I BUILD AND TYPECHECK PASSED; BROWSER REGRESSION AND LIVE ACCEPTANCE REQUIRED'
