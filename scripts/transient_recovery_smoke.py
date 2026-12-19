import secrets
import subprocess

from pathlib import Path
from uuid import uuid4

from smoke import Client
from recovery_smoke import wait_for_status


FAULT_SCRIPT = """
import sys
from pathlib import Path
from sqlalchemy import text

from app.db import Session
from app.tasks import parse_document, root

mode, org_id, doc_id = sys.argv[1:]

path = root / org_id / doc_id
backup = path.with_name(doc_id + ".recovery-test")

with Session.begin() as db:
    row = db.execute(
        text(
            "SELECT status FROM documents "
            "WHERE id=:doc AND organization_id=:org "
            "FOR UPDATE"
        ),
        {"doc": doc_id, "org": org_id}
    ).mappings().first()

    if not row:
        raise RuntimeError("Synthetic document not found")

    if mode == "inject":
        if row["status"] != "ready" or backup.exists():
            raise RuntimeError("Unsafe test state")

        path.rename(backup)

        try:
            db.execute(
                text(
                    "DELETE FROM document_sections "
                    "WHERE document_id=:doc"
                ),
                {"doc": doc_id}
            )

            db.execute(
                text(
                    "UPDATE documents SET status='queued', "
                    "error=NULL, updated_at=now() "
                    "WHERE id=:doc AND organization_id=:org"
                ),
                {"doc": doc_id, "org": org_id}
            )
        except Exception:
            backup.rename(path)
            raise

    elif mode == "restore":
        if backup.exists():
            if path.exists():
                raise RuntimeError("Unexpected original file")
            backup.rename(path)

if mode == "inject":
    parse_document.delay(doc_id)
"""


def storage_fault(mode, org_id, doc_id):
    subprocess.run(
        [
            "docker", "compose", "exec", "-T", "backend",
            "python", "-c", FAULT_SCRIPT,
            mode, org_id, doc_id
        ],
        check=True
    )


def main():
    client = Client()

    client.request(
        "/auth/register",
        "POST",
        {
            "email": f"transient-{uuid4().hex}@example.com",
            "password": secrets.token_urlsafe(24),
            "organization": "Stratum Transient Recovery Test"
        },
        201
    )

    org_id = client.request("/auth/me")["organization_id"]

    sample = Path(
        "datasets/generated/tenant-1/Finance/"
        "tenant-1-finance-01.pdf"
    )

    doc_id = client.upload(sample)["id"]

    wait_for_status(client, doc_id, "ready")

    original = client.request(
        f"/documents/{doc_id}/sections"
    )

    try:
        storage_fault("inject", org_id, doc_id)

        wait_for_status(client, doc_id, "failed")

        print("PASS: Temporary storage failure detected")

    finally:
        storage_fault("restore", org_id, doc_id)

    result = client.request(
        f"/documents/{doc_id}/retry",
        "POST"
    )

    assert result["status"] == "queued"

    wait_for_status(client, doc_id, "ready")

    recovered = client.request(
        f"/documents/{doc_id}/sections"
    )

    assert recovered == original

    print("PASS: Retry recovered valid document")
    print("PASS: Extracted content and provenance preserved")

    client.request(f"/documents/{doc_id}", "DELETE")
    client.request("/auth/logout", "POST")

    print("TRANSIENT RECOVERY CHECK PASSED")


if __name__ == "__main__":
    main()
