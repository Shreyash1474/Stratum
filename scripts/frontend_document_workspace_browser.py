"""Fictional browser fixture. All API calls intercepted; no hosted generation."""
import argparse
import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from library_fixture import fixture_library
from playwright.sync_api import sync_playwright, expect

def run(base, screenshots):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    user={"user_id":"owner","organization_id":"fixture","organization":"Meridian Demo","email":"owner@example.invalid","role":"owner"}
    def doc(id,name,v,manage=True):
        return {"id":id,"filename":name,"version":v,"family_id":"family" if manage else "other","format":"txt","size_bytes":5,"created_at":"2026-12-24T12:00:00Z","department":"Legal","visibility":"private","can_manage":manage,"status":"ready","section_count":51 if id=="v2" else 1,"chunk_status":"ready","chunk_count":1,"chunk_strategy":"structural","index_model":"fixture-embedding","index_revision":"f"*40,"index_status":"ready","index_count":1}
    latest=doc("v2","Policy v2.txt",2);old=doc("v1","Policy v1.txt",1);readonly=doc("read","Shared policy.txt",1,False)
    docs={d["id"]:d for d in [latest,old,readonly]}
    state={"deny":set(),"grants":[{"user_id":"member","email":"member@example.invalid"}]}
    calls=[]
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1];q=parse_qs(u.query);method=r.request.method
        calls.append((method,path,q))
        if path=="/auth/me":return r.fulfill(json=user)
        if path=="/documents/library":return r.fulfill(json=fixture_library([d for d in [latest,readonly] if d["id"] not in state["deny"]],q))
        if path=="/documents":return r.fulfill(json=[d for d in [latest,readonly] if d["id"] not in state["deny"]])
        if path=="/conversations":return r.fulfill(json=[])
        if path=="/agent/executions":return r.fulfill(json={"items":[]})
        if path=="/models/status":return r.fulfill(json={"configured":False})
        parts=path.split("/")
        if len(parts)>=3 and parts[1]=="documents" and parts[2] in docs:
            id=parts[2];d=docs[id];suffix="/".join(parts[3:])
            if id in state["deny"]:return r.fulfill(status=404,json={"detail":"Document not found"})
            if not suffix:return r.fulfill(json=d)
            if suffix=="sections":
                offset=int(q.get("offset",["0"])[0])
                return r.fulfill(json=[{"position":offset,"locator":"Text block "+str(offset+1),"content":f"{id} extracted page {offset}"}])
            if suffix=="chunks":
                return r.fulfill(json={"count":1,"items":[{"id":"chunk-"+id,"position":0,"content":id+" indexed chunk","token_count":4,"provenance":{"sources":[{"locator":"Text block 1"}]}}]})
            if suffix=="versions":
                if method=="POST":return r.fulfill(status=409,json={"detail":"Identical document already uploaded or version conflict"})
                return r.fulfill(json=[old,latest] if d["can_manage"] else [d])
            if suffix=="download":return r.fulfill(body=b"v1raw" if id=="v1" else b"v2raw",content_type="application/octet-stream",headers={"Content-Disposition":"attachment; filename*=UTF-8''Policy.txt"})
            if suffix=="grants":
                if not d["can_manage"]:return r.fulfill(status=404,json={"detail":"Document not found"})
                if method=="POST":
                    state["grants"]=[{"user_id":"member","email":"member@example.invalid"}]
                    return r.fulfill(status=201,json={"status":"granted"})
                return r.fulfill(json=state["grants"])
            if suffix=="grants/member" and method=="DELETE":
                state["grants"]=[];return r.fulfill(json={"status":"revoked"})
            if suffix in ("chunks/rebuild","index/rebuild") and method=="POST":
                return r.fulfill(status=202,json={"status":"pending"})
        return r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark",accept_downloads=True)
        page.set_default_timeout(10000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("dialog",lambda d:d.accept())
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Document library",exact=True).click()
        page.get_by_role("button",name="Policy v2.txt",exact=False).click()
        panel=page.get_by_label("Document source inspector")
        expect(panel.get_by_text("v2 extracted page 0")).to_be_visible()
        panel.get_by_role("button",name="Next",exact=True).click()
        expect(panel.get_by_text("v2 extracted page 50")).to_be_visible()
        expect(panel.get_by_role("button",name="Next",exact=True)).to_be_disabled()
        panel.get_by_role("button",name="Inspect chunks").click()
        expect(panel.get_by_text("v2 indexed chunk")).to_be_visible()
        indexing=panel.locator("details.technical-details").filter(has=page.locator("summary",has_text="Indexing configuration"))
        expect(indexing.get_by_text("fixture-embedding",exact=True)).to_be_hidden()
        indexing.locator("summary").click()
        expect(indexing.get_by_text("fixture-embedding",exact=True)).to_be_visible()
        expect(indexing.get_by_text("f"*40,exact=True)).to_be_visible()
        indexing.locator("summary").click()
        expect(indexing.get_by_text("fixture-embedding",exact=True)).to_be_hidden()
        panel.get_by_role("button",name="Versions",exact=True).click()
        expect(panel.get_by_text("Latest accessible",exact=False)).to_be_visible()
        # Historical version is not in the current server list; inspector must load by ID.
        panel.get_by_role("button",name="Policy v1.txt",exact=False).click()
        expect(panel.get_by_text("v1 extracted page 0")).to_be_visible()
        assert ("GET","/documents/v1",{}) in calls
        with page.expect_download() as download:
            panel.get_by_role("button",name="Download original").click()
        assert download.value.suggested_filename=="Policy v1.txt"
        assert Path(download.value.path()).read_bytes()==b"v1raw"
        panel.get_by_role("button",name="Versions",exact=True).click()
        expect(panel.get_by_role("button",name="New version",exact=True)).to_be_disabled()
        panel.get_by_role("button",name="Policy v2.txt",exact=False).click()
        expect(panel.get_by_text("v2 extracted page 0")).to_be_visible()
        panel.get_by_role("button",name="Versions",exact=True).click()
        panel.get_by_label("Upload new version").set_input_files({"name":"policy.txt","mimeType":"text/plain","buffer":b"new text"})
        panel.get_by_role("button",name="New version",exact=True).click()
        expect(panel.get_by_text("Identical document already uploaded or version conflict")).to_be_visible()
        panel.get_by_role("button",name="Access",exact=True).click()
        expect(panel.get_by_text("member@example.invalid")).to_be_visible()
        panel.get_by_role("button",name="Revoke",exact=True).click()
        expect(panel.get_by_text("No explicit grants recorded.")).to_be_visible()
        panel.get_by_label("Member email").fill("member@example.invalid")
        panel.get_by_role("button",name="Grant access").click()
        expect(panel.get_by_text("member@example.invalid",exact=True)).to_be_visible()
        panel.get_by_role("button",name="Operations").click()
        panel.get_by_role("button",name="Rebuild vector index").click()
        expect(panel.get_by_text("Vector indexing queued.")).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"document-workspace.png"),full_page=True)
        page.get_by_role("button",name="Shared policy.txt",exact=False).click()
        expect(panel.get_by_text("read extracted page 0")).to_be_visible()
        expect(panel.get_by_role("button",name="Operations")).to_have_count(0)
        panel.get_by_role("button",name="Access",exact=True).click()
        expect(panel.get_by_text("Only the document owner",exact=False)).to_be_visible()
        assert not any(p=="/documents/read/grants" for _,p,_ in calls)
        panel.get_by_role("button",name="Source sections").click()
        expect(panel.get_by_text("read extracted page 0")).to_be_visible()
        state["deny"].add("read")
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(panel.get_by_text("Document is no longer accessible.")).to_be_visible()
        expect(panel.get_by_text("read extracted page 0")).to_have_count(0)
        page.get_by_label("Color theme").select_option("light")
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile overflow"
        assert not errors,errors
        browser.close()
        print("PASS: section and chunk pages, historical version outside list, byte download, duplicate version, grants, read-only controls, revoked scope and mobile")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);args=p.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    run(args.base,args.screenshots)
