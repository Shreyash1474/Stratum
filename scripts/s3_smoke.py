"""Live S3 protocol verification through API and the actual object store."""
import subprocess
import secrets
from pathlib import Path
from uuid import uuid4
from smoke import Client
from recovery_smoke import wait_for_status

CHECK="""
import sys,hashlib
from sqlalchemy import text
from botocore.exceptions import ClientError
from app.db import Session
from app.storage import s3,read,object_key
import os
org,doc,mode=sys.argv[1:]
if mode=="present":
    with Session() as db:
        row=db.execute(text("SELECT storage_driver,sha256 FROM documents WHERE id=:id AND organization_id=:org"),
                       {"id":doc,"org":org}).mappings().one()
    assert row["storage_driver"]=="s3"
    assert hashlib.sha256(read("s3",org,doc)).hexdigest()==row["sha256"]
else:
    try:
        s3().head_object(Bucket=os.environ["S3_BUCKET"],Key=object_key(org,doc))
    except ClientError as e:
        assert e.response["ResponseMetadata"]["HTTPStatusCode"]==404,e
    else:
        raise AssertionError("Deleted object still exists")
"""
def check(org,doc,mode):
    subprocess.run(["docker","compose","exec","-T","backend","python","-c",CHECK,org,doc,mode],check=True)

def main():
    c=Client()
    c.request("/auth/register","POST",{"email":f"s3-{uuid4().hex}@example.com","password":secrets.token_urlsafe(24),"organization":"Stratum S3 test"},201)
    org=c.request("/auth/me")["organization_id"]
    sample=Path("datasets/generated/tenant-1/Finance/tenant-1-finance-01.pdf")
    doc=c.upload(sample)["id"]
    wait_for_status(c,doc,"ready")
    assert c.request("/documents/"+doc+"/sections")
    check(org,doc,"present")
    print("PASS: S3-backed upload, worker ingestion and checksum")
    c.request("/documents/"+doc,"DELETE")
    check(org,doc,"deleted")
    c.request("/auth/logout","POST")
    print("PASS: S3 object removed")
    print("S3 LIVE ACCEPTANCE PASSED")

if __name__=="__main__":main()
