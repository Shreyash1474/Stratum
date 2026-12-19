import secrets
import tempfile
import time

from pathlib import Path
from uuid import uuid4

from smoke import Client


def wait_for_status(client, doc_id, expected):
    for _ in range(90):
        result = client.request(f"/documents/{doc_id}")

        if result["status"] == expected:
            return result

        time.sleep(1)

    raise AssertionError(
        f"Document did not reach {expected}: {result}"
    )


def main():
    client = Client()
    other = Client()

    password = secrets.token_urlsafe(24)

    for account in (client, other):
        account.request(
            "/auth/register",
            "POST",
            {
                "email": f"recovery-{uuid4().hex}@example.com",
                "password": password,
                "organization": "Stratum Recovery Test"
            },
            201
        )

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)

        invalid = root / "invalid.pdf"
        invalid.write_bytes(b"Not a PDF")

        client.upload(invalid, expected=422)

        print("PASS: Incorrect PDF signature rejected")

        corrupt = root / "corrupt.pdf"
        corrupt.write_bytes(
            b"%PDF-1.4\nIntentionally corrupted test document"
        )

        doc_id = client.upload(corrupt)["id"]

        result = wait_for_status(
            client, doc_id, "failed"
        )

        assert result["error"]

        print("PASS: Parsing failure recorded safely")

        other.request(
            f"/documents/{doc_id}/retry",
            "POST",
            expected=404
        )

        print("PASS: Cross-tenant retry rejected")

        result = client.request(
            f"/documents/{doc_id}/retry",
            "POST"
        )

        assert result["status"] == "queued"

        wait_for_status(client, doc_id, "failed")

        print("PASS: Failed document can be retried")
        print("PASS: Persistent invalid input fails safely")

        client.request(
            f"/documents/{doc_id}",
            "DELETE"
        )

        client.request(
            f"/documents/{doc_id}",
            expected=404
        )

        print("PASS: Failed document can be deleted")

    client.request("/auth/logout", "POST")
    other.request("/auth/logout", "POST")

    print("RECOVERY FAILURE-PATH CHECKS PASSED")


if __name__ == "__main__":
    main()
