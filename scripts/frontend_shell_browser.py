"""Optional browser component integration against explicit fictional API fixtures.
Run against a local frontend server only. Never calls the real backend.
Requires Python Playwright and Chromium; live WSL acceptance is separate.
"""
import argparse
import os
from urllib.parse import urlparse,parse_qs
from library_fixture import fixture_library
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

def run(base: str, screenshot_dir: Path | None):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}, "Use a local frontend only"
    user={"user_id":"fixture-user","organization_id":"fixture-org","email":"analyst@example.invalid","organization":"Meridian Demo","role":"owner"}
    doc={"id":"fixture-document","filename":"Quarterly financial report - synthetic sample with long filename.pdf","department":"Finance","format":"pdf","status":"ready","version":1,"visibility":"organization","can_manage":True,"chunk_status":"ready","chunk_count":3,"chunk_strategy":"structural","index_status":"ready","index_count":3}
    state={"signed_in":False,"expired":False}
    called=[]
    def handler(route):
        path=route.request.url.split("/api/v1",1)[1].split("?",1)[0]
        called.append(path)
        if path in ("/auth/login","/auth/register","/auth/accept-invite"):
            state["signed_in"]=True;state["expired"]=False
            route.fulfill(json={"status":"ok"});return
        if path=="/auth/logout":
            state["signed_in"]=False;route.fulfill(json={"status":"signed_out"});return
        if not state["signed_in"] or state["expired"]:
            route.fulfill(status=401,json={"detail":"Authentication required"});return
        if path=="/documents/library":return route.fulfill(json=fixture_library([doc],parse_qs(urlparse(route.request.url).query)))
        data={"/auth/me":user,"/documents":[doc],"/documents/fixture-document":{**doc,"section_count":1},"/documents/fixture-document/sections":[{"position":0,"locator":"Page 1","content":"Fictional test content."}],"/conversations":[{"id":"fixture-conversation","title":"Quarterly question"}],"/conversations/fixture-conversation":{"turns":[]},"/models/status":{"configured":False,"external":False,"external_policy":False,"model":"fixture"}}
        if path not in data:
            route.fulfill(status=404,json={"detail":"Fixture endpoint not implemented"})
        else:route.fulfill(json=data[path])
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":900},color_scheme="dark")
        page.route("**/api/v1/**",handler)
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(base)
        expect(page.get_by_role("heading",name="Sign in to stratum")).to_be_visible()
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"auth.png"))
        page.get_by_role("button",name="Create a workspace").click()
        expect(page.get_by_label("Organization",exact=True)).to_be_visible()
        page.get_by_role("button",name="I have an invitation").click()
        expect(page.get_by_label("Invitation token")).to_be_visible()
        page.get_by_role("button",name="Already registered? Sign in").click()
        page.get_by_label("Email address").fill(user["email"])
        page.get_by_label("Password",exact=True).fill("fixture-password")
        page.get_by_role("button",name="Show",exact=True).click()
        expect(page.get_by_label("Password",exact=True)).to_have_attribute("type","text")
        page.get_by_role("button",name="Sign in",exact=True).click()
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()
        expect(page.locator(".atlas-inspector").get_by_text(doc["filename"],exact=True)).to_be_visible()
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"overview-dark.png"))
        page.get_by_label("Color theme").select_option("light")
        expect(page.locator("html")).to_have_attribute("data-theme","light")
        page.reload()
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()
        expect(page.locator("html")).to_have_attribute("data-theme","light")
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"overview-light.png"))
        page.get_by_role("button",name="Collapse navigation").click()
        expect(page.get_by_role("button",name="Expand navigation")).to_be_visible()
        page.get_by_role("button",name="Expand navigation").click()
        page.keyboard.press("Control+k")
        search=page.get_by_role("textbox",name="Search authorized documents, conversations and pages")
        expect(search).to_be_focused()
        search.fill("Quarterly financial")
        expect(page.get_by_role("button",name=doc["filename"]+" Finance · v1",exact=True)).to_be_visible()
        search.press("Enter")
        expect(page.get_by_role("heading",name="Document library")).to_be_visible()
        expect(page.get_by_text("Fictional test content.")).to_be_visible()
        page.keyboard.press("Control+k");search.fill("Quarterly question");expect(page.get_by_role("button",name="Quarterly question Conversation")).to_be_visible()
        search.press("Enter")
        expect(page.get_by_role("heading",name="Knowledge assistant")).to_be_visible()
        expect(page.get_by_role("button",name="Quarterly question")).to_be_visible()
        page.keyboard.press("Control+k");search.fill("Organization settings");search.press("Enter")
        expect(page.get_by_role("heading",name="Organization settings")).to_be_visible()
        expect(page.get_by_role("heading",name="Invite a member")).to_be_visible()
        page.set_viewport_size({"width":360,"height":800})
        page.get_by_role("button",name="Open navigation").click()
        page.get_by_role("dialog",name="Workspace navigation").get_by_role("button",name="Overview").click()
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile overview overflow"
        if screenshot_dir:page.screenshot(path=str(screenshot_dir/"overview-mobile.png"))
        page.get_by_role("button",name="Open navigation").click()
        page.get_by_role("dialog",name="Workspace navigation").get_by_role("button",name="Document library").click()
        expect(page.get_by_role("heading",name="Document library")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile document overflow"
        page.keyboard.press("Control+k");search.fill("Switch to dark theme");search.press("Enter")
        expect(page.locator("html")).to_have_attribute("data-theme","dark")
        # An actual server 401 is simulated, not a frontend-only sign-out action.
        state["expired"]=True
        expect(page.get_by_role("heading",name="Sign in to stratum")).to_be_visible(timeout=12000)
        expect(page.get_by_text("Your session expired. Sign in again.")).to_be_visible()
        assert doc["filename"] not in page.locator("body").inner_text()
        assert not errors,errors
        print("PASS: fictional browser shell, auth variants, password visibility, session expiry, palette document and conversation navigation, owner settings, theme persistence, mobile overflow")
        browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);a=p.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    run(a.base,a.screenshots)
