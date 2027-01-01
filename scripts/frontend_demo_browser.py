"""Fictional authenticated guide regression; no hosted inference or mutations."""
import argparse, os
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER
from library_fixture import fixture_library

def run(base):
    assert urlparse(base).hostname in {"127.0.0.1","localhost"}
    mutations=[]
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1]
        if r.request.method!="GET":
            mutations.append((r.request.method,path))
            return r.fulfill(status=403,json={"detail":"fixture prohibits writes"})
        if path=="/auth/me":return r.fulfill(json=USER)
        if path in ("/documents","/conversations"):return r.fulfill(json=[])
        if path=="/documents/library":return r.fulfill(json=fixture_library([],parse_qs(u.query)))
        return r.fulfill(status=404,json={"detail":"fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":900},color_scheme="dark")
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Demo guide",exact=True).click()
        expect(page.get_by_role("heading",name="Demo guide",exact=True)).to_be_visible()
        expect(page.get_by_role("main")).to_be_focused()
        page.get_by_role("button",name="Prepare investigation").click()
        expect(page.get_by_label("Business question")).to_have_value("Which supplier contracts require security audits?")
        assert not mutations,mutations
        page.keyboard.press("Control+k")
        search=page.get_by_label("Search authorized documents, conversations and pages")
        expect(search).to_be_focused()
        search.fill("Demo guide");page.keyboard.press("Enter")
        expect(page.get_by_role("heading",name="Demo guide",exact=True)).to_be_visible()
        expect(page.get_by_role("main")).to_be_focused()
        page.get_by_role("button",name="Open evaluation evidence").click()
        expect(page.get_by_text("16 / 20",exact=True)).to_be_visible()
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_role("button",name="Open navigation",exact=True).click()
        page.get_by_role("dialog",name="Workspace navigation").get_by_role("button",name="Demo guide",exact=True).click()
        expect(page.get_by_role("heading",name="Demo guide",exact=True)).to_be_visible()
        expect(page.get_by_role("main")).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.get_by_role("link",name="Skip to workspace").focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("main")).to_be_focused()
        assert page.evaluate("location.hash")=="#demo"
        assert not errors and not mutations,(errors,mutations)
        browser.close()
        print("PASS: guide navigation, keyboard focus, query-only transfer and mobile layout")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:47880");run(p.parse_args().base)
