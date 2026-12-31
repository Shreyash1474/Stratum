#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
git diff --check
docker compose build backend frontend
docker compose up -d --no-deps --no-build backend frontend
python3 - <<'PY'
import time, urllib.request
for attempt in range(90):
    try:
        for url in ("http://127.0.0.1:37880/ready","http://127.0.0.1:47880/"):
            with urllib.request.urlopen(url,timeout=10) as response:
                assert response.status==200
        print("PASS: Stratum backend ready and frontend HTTP 200")
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("Stratum backend/frontend did not respond")
PY
docker compose exec -T frontend npm run typecheck
docker compose exec -T backend python - < scripts/test_document_library_db.py
docker compose exec -T backend python - < scripts/test_pdf_preview.py
python3 scripts/document_library_smoke.py
docker compose ps backend frontend worker
echo 'GROUP 5B.3 BUILD, TYPECHECK AND LIVE API ACCEPTANCE PASSED; LIVE BROWSER ACCEPTANCE REQUIRED'
