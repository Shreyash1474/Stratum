"""Per-document storage routing; existing local objects remain readable."""
import os
from pathlib import Path
from uuid import UUID
from functools import lru_cache

root = Path(os.environ.get("STORAGE_DIR", "/data/documents"))
MAX_BYTES = 10 * 1024 * 1024

def object_key(org, doc):
    return f"{UUID(str(org))}/{UUID(str(doc))}"

@lru_cache(maxsize=1)
def s3():
    import boto3
    from botocore.config import Config
    required = ["S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY", "S3_BUCKET"]
    if any(not os.environ.get(k) for k in required):
        raise RuntimeError("S3 storage is not configured")
    return boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"],
                        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
                        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
                        region_name=os.environ.get("S3_REGION","us-east-1"),
                        config=Config(signature_version="s3v4",s3={"addressing_style":"path"},
                                      connect_timeout=3,read_timeout=15,retries={"max_attempts":2}))

def default_driver():
    driver = os.environ.get("STORAGE_DRIVER","local")
    if driver not in {"local","s3"}:
        raise RuntimeError("Unknown storage driver")
    return driver

def put(driver, org, doc, data):
    key = object_key(org,doc)
    if driver == "local":
        path = root/key
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    elif driver == "s3":
        s3().put_object(Bucket=os.environ["S3_BUCKET"],Key=key,Body=data,ContentType="application/octet-stream")
    else:
        raise ValueError("Unknown storage driver")

def read(driver, org, doc):
    key = object_key(org,doc)
    if driver == "local":
        with (root/key).open("rb") as stream:
            data = stream.read(MAX_BYTES+1)
    elif driver == "s3":
        body = s3().get_object(Bucket=os.environ["S3_BUCKET"],Key=key)["Body"]
        try:
            data = body.read(MAX_BYTES+1)
        finally:
            body.close()
    else:
        raise ValueError("Unknown storage driver")
    if len(data)>MAX_BYTES:
        raise ValueError("Storage object exceeds maximum size")
    return data

def remove(driver, org, doc):
    key=object_key(org,doc)
    if driver=="local":
        (root/key).unlink(missing_ok=True)
    elif driver=="s3":
        s3().delete_object(Bucket=os.environ["S3_BUCKET"],Key=key)
    else:
        raise ValueError("Unknown storage driver")
