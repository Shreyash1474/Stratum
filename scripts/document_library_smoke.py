import secrets,tempfile,urllib.request,urllib.error
from uuid import uuid4
from pathlib import Path
from document_workspace_smoke import register,upload,wait_for_status
from test_pdf_preview import sample_pdf
from smoke import Client,BASE

def preview(client,id,page,expected=200):
    try:
        with client.opener.open(BASE+f"/documents/{id}/pdf-preview?page={page}",timeout=30) as r:
            status,headers,data=r.status,r.headers,r.read()
    except urllib.error.HTTPError as e:status,headers,data=e.code,e.headers,e.read()
    assert status==expected,(status,expected)
    if status==200:
        assert headers.get_content_type()=="image/png" and headers["X-Stratum-PDF-Pages"]=="2"
        assert headers["Cache-Control"]=="no-store" and headers["X-Content-Type-Options"]=="nosniff"
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
    return data

def main():
    owner,member,outsider,anonymous=[Client() for _ in range(4)]
    ids=[]
    try:
        register(owner);register(outsider)
        email=f"catalog-{uuid4().hex}@example.com"
        token=owner.request("/organizations/invitations","POST",{"email":email},201)["token"]
        member.request("/auth/accept-invite","POST",{"email":email,"password":secrets.token_urlsafe(24),"token":token},201)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"catalog-fixture.pdf";file.write_bytes(sample_pdf())
            id=upload(owner,file,visibility="private")["id"];ids.append(id)
            a=preview(owner,id,1);b=preview(owner,id,2);assert a!=b
            preview(owner,id,3,422);preview(member,id,1,404);preview(outsider,id,1,404);preview(anonymous,id,1,401)
            assert owner.request("/documents/library?q=catalog&scope=private")["total"]==1
            for client in (member,outsider):
                r=client.request("/documents/library");assert r["total"]==r["summary"]["total"]==0
            anonymous.request("/documents/library",expected=401)
            owner.request("/documents/library?sort=invalid",expected=422)
            grant=owner.request(f"/documents/{id}/grants","POST",{"email":email},201)["user_id"]
            assert preview(member,id,1)==a and member.request("/documents/library")["total"]==1
            owner.request(f"/documents/{id}/grants/{grant}","DELETE")
            preview(member,id,1,404);assert member.request("/documents/library")["total"]==0
            # Wait until deletion is safe. Graphical PDF can fail text extraction; either terminal state is fine.
            import time
            for _ in range(90):
                if owner.request(f"/documents/{id}")["status"] in ("ready","failed"):break
                time.sleep(1)
            else:raise AssertionError("Fixture processing timed out")
        print("PASS: live PDF raster, pages, headers, authorization, grants/revocation, catalog scope and validation")
    finally:
        for id in ids:owner.request(f"/documents/{id}","DELETE")
        for client in (owner,member,outsider):client.request("/auth/logout","POST")
if __name__=="__main__":main()
