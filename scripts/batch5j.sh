#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Reuse the previously accepted frontend build and all ten data suites.
bash scripts/batch5i.sh
docker compose exec -T -e STRATUM_FRONTEND_DIR=/app frontend node - < scripts/test_technical_details.cjs
echo 'GROUP 5J BUILD AND DATA TESTS PASSED; BROWSER REGRESSION AND LIVE ACCEPTANCE REQUIRED'
