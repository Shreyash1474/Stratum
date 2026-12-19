"""Acceptance against the live local API. All data is synthetic."""
import secrets
import tempfile
from pathlib import Path
from uuid import uuid4
from smoke import Client
from recovery_smoke import wait_for_status

def upload(client,path,endpoint="/documents",visibility="organization",expected=201):
    boundary="stratum-"+uuid4().hex
    data=(f'--{boundary}\r\nContent-Disposition: form-data; name="department"\r\n\r\nHR\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="visibility"\r\n\r\n{visibility}\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
          'Content-Type: application/octet-stream\r\n\r\n').encode()+path.read_bytes()+f"\r\n--{boundary}--\r\n".encode()
    return client.request(endpoint,"POST",data,expected,f"multipart/form-data; boundary={boundary}")

def register(c):
    email=f"batch1-{uuid4().hex}@example.com"
    password=secrets.token_urlsafe(24)
    c.request("/auth/register","POST",{"email":email,"password":password,"organization":"Batch 1 test"},201)
    return email,password

def main():
    a,b,c=Client(),Client(),Client()
    login_email,password=register(a)
    outsider,_=register(c)
    member=f"member-{uuid4().hex}@example.com"
    invitation=a.request("/organizations/invitations","POST",{"email":member},201)["token"]
    payload={"email":member,"password":secrets.token_urlsafe(24),"token":invitation}
    b.request("/auth/accept-invite","POST",{**payload,"email":"wrong@example.com"},404)
    b.request("/auth/accept-invite","POST",payload,201)
    b.request("/auth/accept-invite","POST",payload,404)
    b.request("/organizations/invitations","POST",{"email":"notallowed@example.com"},403)
    assert b.request("/auth/me")["organization_id"]==a.request("/auth/me")["organization_id"]
    print("PASS: single-use, email-bound invitation and member role")
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/"policy.txt"; p.write_text("Policy v1: remote work 2 days")
        q=Path(temp)/"policy-v2.txt"; q.write_text("Policy v2: remote work 3 days")
        public=Path(temp)/"shared.txt";public.write_text("Business shared guidance")
        shared=upload(a,public)["id"]
        wait_for_status(a,shared,"ready")
        b.request("/documents/"+shared+"/sections")
        b.request("/documents/"+shared,"DELETE",expected=404)
        private=upload(a,p,visibility="private")["id"]
        wait_for_status(a,private,"ready")
        b.request("/documents/"+private,expected=404)
        assert private not in {d["id"] for d in b.request("/documents")}
        c.request("/documents/"+private,expected=404)
        a.request("/documents/"+private+"/grants","POST",{"email":outsider},404)
        granted=a.request("/documents/"+private+"/grants","POST",{"email":member},201)
        assert b.request("/documents/"+private+"/sections")[0]["content"]=="Policy v1: remote work 2 days"
        print("PASS: private documents, group sharing, cross-tenant rejection, read-only grants")
        v2=upload(a,q,endpoint="/documents/"+private+"/versions")
        assert v2["version"]==2
        second=v2["id"]
        wait_for_status(a,second,"ready")
        assert b.request("/documents/"+second+"/sections")[0]["content"]=="Policy v2: remote work 3 days"
        assert [d["version"] for d in a.request("/documents/"+private+"/versions")]==[1,2]
        assert a.request("/documents/"+private+"/sections")[0]["content"]=="Policy v1: remote work 2 days"
        upload(a,q,endpoint="/documents/"+private+"/versions",expected=409)
        a.request("/documents/"+private+"/grants/"+granted["user_id"],"DELETE")
        b.request("/documents/"+private,expected=404)
        b.request("/documents/"+second,expected=404)
        print("PASS: immutable historical content, ordered versions, inherited and revoked family access")
        scan=Path("datasets/generated/tenant-1/Operations/tenant-1-scan-01.pdf")
        scan_id=upload(a,scan)["id"]
        wait_for_status(a,scan_id,"ready")
        sections=a.request("/documents/"+scan_id+"/sections")
        assert any("OCR" in r["locator"] and "STRATUM SCANNED DEMO" in r["content"] for r in sections)
        print("PASS: scanned PDF OCR with page provenance")
        audit=a.request("/audit?limit=100")
        actions={item["action"] for item in audit}
        assert {"organization.invite","organization.join","document.upload","document.version","document.grant","document.revoke","document.ready"}<=actions
        b.request("/audit",expected=403)
        assert all(item["document_id"]!=private for item in c.request("/audit"))
        print("PASS: tenant-scoped audit events and owner-only access")
        a.request("/auth/logout","POST")
        a.request("/auth/login","POST",{"email":login_email,"password":password})
        assert a.request("/documents/"+private)["status"]=="ready"
        print("PASS: document persistence across sign-out and re-login")
        for doc in (private,second,shared,scan_id):a.request("/documents/"+doc,"DELETE")
    for client in (a,b,c):client.request("/auth/logout","POST")
    print("BATCH 1 DOCUMENT MANAGEMENT CHECKS PASSED")

if __name__=="__main__":main()
