"""Local API integration smoke, including cross-tenant negative checks."""
import http.cookiejar
import json
import secrets
import time
import urllib.request
import urllib.error
from pathlib import Path
from uuid import uuid4
BASE="http://localhost:47880/api/v1"
class Client:
    def __init__(self):
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(self,path,method="GET",body=None,expected=200,content_type="application/json",timeout=30):
        payload=None if body is None else (body if isinstance(body,bytes) else json.dumps(body).encode())
        req=urllib.request.Request(BASE+path,data=payload,method=method,headers={"Content-Type":content_type})
        try:
            with self.opener.open(req,timeout=timeout) as r: status,data=r.status,r.read()
        except urllib.error.HTTPError as e:
            status,data=e.code,e.read()
        if status!=expected: raise AssertionError(f"{method} {path}: expected {expected}, got {status}: {data[:400]!r}")
        return json.loads(data)
    def upload(self,file,expected=201,department="Finance"):
        boundary="stratum-"+uuid4().hex
        body=(f'--{boundary}\r\nContent-Disposition: form-data; name="department"\r\n\r\n{department}\r\n'
              f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file.name}"\r\n'
              'Content-Type: application/octet-stream\r\n\r\n').encode()+file.read_bytes()+f"\r\n--{boundary}--\r\n".encode()
        return self.request("/documents","POST",body,expected,f"multipart/form-data; boundary={boundary}")

def main():
    for _ in range(20):
        try:
            Client().request("/auth/me",expected=401);break
        except (OSError,AssertionError):time.sleep(3)
    else:raise RuntimeError("Frontend/API unavailable")
    a,b=Client(),Client()
    password=secrets.token_urlsafe(24)
    email=f"smoke-{uuid4().hex}@example.com"
    a.request("/auth/register","POST",{"email":email,"password":password,"organization":"Meridian Smoke"},201)
    b.request("/auth/register","POST",{"email":f"smoke-{uuid4().hex}@example.com","password":password,"organization":"Aster Smoke"},201)
    assert a.request("/auth/me")["organization_id"]!=b.request("/auth/me")["organization_id"]
    root=Path("datasets/generated")
    manifest=json.loads((root/"manifest.json").read_text())
    files={}
    for item in manifest:
        path=root/item["path"]
        if item["tenant"]=="tenant-1":files.setdefault(path.suffix,path)
    ids=[]
    for ext,file in files.items():
        doc=a.upload(file)["id"];ids.append(doc)
        for _ in range(90):
            metadata=a.request("/documents/"+doc)
            if metadata["status"]=="ready":break
            if metadata["status"]=="failed":raise AssertionError(f"{ext}: {metadata}")
            time.sleep(1)
        else:raise AssertionError(f"{ext}: worker timed out")
        sections=a.request("/documents/"+doc+"/sections")
        assert sections and sections[0]["locator"]
        b.request("/documents/"+doc,expected=404)
        b.request("/documents/"+doc+"/sections",expected=404)
        b.request("/documents/"+doc,"DELETE",expected=404)
        print(f"PASS: {ext} upload, extraction, source locator, tenant isolation")
    assert b.request("/documents")==[]
    a.upload(next(iter(files.values())),expected=409)
    for doc in ids:a.request("/documents/"+doc,"DELETE")
    assert a.request("/documents")==[]
    a.request("/auth/logout","POST")
    a.request("/auth/me",expected=401)
    a.request("/auth/login","POST",{"email":email,"password":password})
    assert a.request("/auth/me")["email"]==email
    a.request("/auth/logout","POST")
    b.request("/auth/logout","POST")
    print(f"PASS: {len(ids)} formats, duplicates, logout, login, delete and tenant isolation")
    print("Smoke test accounts remain as local synthetic users; uploaded test documents removed.")
if __name__=="__main__":main()
