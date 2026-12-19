#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Only use the private local test service, never an external/chargeable endpoint.
python3 - <<'PY'
from pathlib import Path
import secrets
p=Path(".env")
s=p.read_text()
values=dict(line.split("=",1) for line in s.splitlines() if "=" in line and not line.lstrip().startswith("#"))
if values.get("STORAGE_DRIVER","local")!="local":
    raise SystemExit("Expected local storage mode before this test")
defaults={"S3_ENDPOINT":"http://object-storage:8333","S3_BUCKET":"stratum-documents","S3_ACCESS_KEY":secrets.token_hex(16),"S3_SECRET_KEY":secrets.token_hex(32)}
if values.get("S3_ENDPOINT",defaults["S3_ENDPOINT"])!=defaults["S3_ENDPOINT"]:
    raise SystemExit("External or non-test S3 endpoint detected; refusing to proceed")
with p.open("a") as f:
    for key,value in defaults.items():
        if key not in values:
            f.write(f"\n{key}={value}")
    f.write("\n")
PY
docker compose --profile object-storage up -d --no-deps object-storage
cleanup(){
  STORAGE_DRIVER=local docker compose --profile object-storage up -d --no-build --wait backend worker || true
  docker compose --profile object-storage stop object-storage || true
}
trap cleanup EXIT
STORAGE_DRIVER=s3 docker compose --profile object-storage up -d --no-build --wait backend worker
docker compose exec -T backend python - <<'PY'
import os,time
from app.storage import s3
for _ in range(45):
    try:
        s3().head_bucket(Bucket=os.environ["S3_BUCKET"])
        print("Local object storage ready")
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("Local S3 bucket not ready")
PY
python3 scripts/s3_smoke.py
