"""Real same-origin API acceptance with new fictional tenants and documents.
Leaves fictional accounts only; removes uploaded documents on completion.
No generation, no external provider requests.
"""
import secrets
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4
from smoke import Client, BASE

def register(client):
    client.request("/auth/register","POST",{"email":f"workspace-{uuid4().hex}@example.com",
        "password":secrets.token_urlsafe(24),"organization":"Synthetic document workspace test"},201)

def upload(client,path,endpoint="/documents",visibility="organization"):
    boundary="stratum-"+uuid4().hex
    fields=[("department","Legal"),("visibility",visibility)] if endpoint=="/documents" else []
    prefix=b"".join((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n').encode() for name,value in fields)
    payload=(prefix+(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        'Content-Type: application/octet-stream\r\n\r\n').encode()+path.read_bytes()+f"\r\n--{boundary}--\r\n".encode())
    return client.request(endpoint,"POST",payload,201,f"multipart/form-data; boundary={boundary}")

def wait_for_status(client,doc,expected):
    for _ in range(90):
        status=client.request(f"/documents/{doc}")["status"]
        if status==expected:return
        if status=="failed":raise AssertionError("Synthetic document processing failed")
        time.sleep(1)
    raise AssertionError("Synthetic document processing timed out")

def original(client, doc, expected=200, contents=None):
    req=urllib.request.Request(BASE+"/documents/"+doc+"/download")
    try:
        with client.opener.open(req,timeout=30) as response:
            status,data,headers=response.status,response.read(),response.headers
    except urllib.error.HTTPError as exc:
        status,data,headers=exc.code,exc.read(),exc.headers
    assert status==expected,(status,expected)
    if expected==200:
        assert data==contents
        assert headers.get_content_type()=="application/octet-stream"
        assert headers["Content-Disposition"].startswith("attachment; filename*=UTF-8''")
        assert headers["Cache-Control"]=="no-store"
        assert headers["X-Content-Type-Options"]=="nosniff"

def main():
    owner,member,outsider,anonymous=Client(),Client(),Client(),Client()
    ids=[];cleanup_failed=[]
    try:
        register(owner);register(outsider)
        email=f"workspace-{uuid4().hex}@example.com"
        token=owner.request("/organizations/invitations","POST",{"email":email},201)["token"]
        member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
        with tempfile.TemporaryDirectory() as tmp:
            first=Path(tmp)/"policy-v1.txt";first.write_bytes(b"Fictional policy: review annually.\n")
            second=Path(tmp)/"policy-v2.txt";second.write_bytes(b"Fictional policy: review quarterly.\n")
            doc=upload(owner,first,visibility="private")["id"];ids.append(doc)
            wait_for_status(owner,doc,"ready")
            original(owner,doc,contents=first.read_bytes())
            original(anonymous,doc,401);original(member,doc,404);original(outsider,doc,404)
            assert owner.request(f"/documents/{doc}/grants")==[]
            member.request(f"/documents/{doc}/grants",expected=404)
            outsider.request(f"/documents/{doc}/grants",expected=404)
            anonymous.request(f"/documents/{doc}/grants",expected=401)
            print("PASS: original byte identity, attachment/no-store/nosniff, session and tenant boundaries")
            grant=owner.request(f"/documents/{doc}/grants","POST",{"email":email},201)["user_id"]
            assert owner.request(f"/documents/{doc}/grants")==[{"email":email,"user_id":grant}]
            original(member,doc,contents=first.read_bytes())
            member.request(f"/documents/{doc}/grants",expected=404)
            v2=upload(owner,second,endpoint=f"/documents/{doc}/versions")["id"];ids.append(v2)
            wait_for_status(owner,v2,"ready")
            assert owner.request(f"/documents/{v2}/grants")==[{"email":email,"user_id":grant}]
            assert [v["id"] for v in member.request(f"/documents/{v2}/versions")]==[doc,v2]
            original(member,doc,contents=first.read_bytes());original(member,v2,contents=second.read_bytes())
            assert owner.request(f"/documents/{v2}")["created_at"]
            owner.request(f"/documents/{v2}/grants/{grant}","DELETE")
            assert owner.request(f"/documents/{doc}/grants")==[]
            original(member,doc,404);original(member,v2,404)
            original(outsider,v2,404)
            member.request(f"/documents/{v2}/versions",expected=404)
            print("PASS: owner-only grant inspection, inherited family grants, exact historical download, family revocation")
            public=Path(tmp)/"organization.txt";public.write_bytes(b"Fictional organization-wide guidance.\n")
            pub=upload(owner,public)["id"];ids.append(pub)
            wait_for_status(owner,pub,"ready")
            original(member,pub,contents=public.read_bytes());original(outsider,pub,404)
            member.request(f"/documents/{pub}/grants",expected=404)
            print("PASS: organization visibility does not grant management rights")
    finally:
        for doc in reversed(ids):
            try: owner.request(f"/documents/{doc}","DELETE")
            except Exception as exc:
                cleanup_failed.append(doc);print("Synthetic fixture cleanup pending:",doc,type(exc).__name__)
        for c in (owner,member,outsider):
            try:c.request("/auth/logout","POST")
            except Exception:pass
    assert not cleanup_failed,"Synthetic fixture cleanup incomplete"
    print("PASS: document workspace live API acceptance (fictional test accounts retained)")

if __name__=="__main__":main()
