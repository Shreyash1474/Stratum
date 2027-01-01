"""Fictional API regression, no real audit payloads or hosted requests."""
import argparse, os
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER
from library_fixture import fixture_library

def run(base):
    assert urlparse(base).hostname in {"127.0.0.1","localhost"}
    state={"role":"owner","deny":False,"bad_model":False}
    calls=[]
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1];q=parse_qs(u.query)
        assert r.request.method=="GET",r.request.method
        if path=="/auth/me":return r.fulfill(json={**USER,"role":state["role"]})
        if path in ("/documents","/conversations"):return r.fulfill(json=[])
        if path=="/documents/library":return r.fulfill(json=fixture_library([],q))
        if path=="/agent/executions":return r.fulfill(json={"items":[]})
        if path=="/models/status":
            if state["bad_model"]:return r.fulfill(status=503,json={"detail":"fixture failure"})
            return r.fulfill(json={"provider":"fixture","model":"fixture-model","configured":True,
                "external":True,"external_policy":False,"daily_requests_used":7,"daily_request_limit":30})
        if path=="/privacy/policy":return r.fulfill(json={"rules":"v1","model":"local","external_policy":"block_on_detection_or_scan_failure","maximum_characters":120000,"types":["person"]})
        if path=="/audit":
            calls.append(q)
            if state["deny"] or state["role"]!="owner":return r.fulfill(status=403,json={"detail":"Owner required"})
            offset=int(q["offset"][0]);limit=int(q["limit"][0])
            rows=[{"id":i,"actor_id":None,"document_id":None,"action":"document.ready" if i%2 else "auth.login","created_at":"2026-12-31T00:00:00Z"} for i in range(35,0,-1)]
            return r.fulfill(json=rows[offset:offset+limit])
        return r.fulfill(status=404,json={"detail":"fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Evaluation evidence",exact=True).click()
        expect(page.get_by_text("16 / 20",exact=True)).to_be_visible()
        provenance=page.locator("details.technical-details").filter(has=page.locator("summary",has_text="Benchmark provenance"))
        expect(provenance.get_by_text("Run ID",exact=True)).to_be_hidden()
        provenance.locator("summary").click()
        expect(provenance.get_by_text("Run ID",exact=True)).to_be_visible()
        provenance.locator("summary").click()
        page.get_by_role("combobox",name="Cutoff").select_option("10")
        expect(page.get_by_text("Recorded held-out rankings at K = 10",exact=True)).to_be_visible()
        page.get_by_label("Rank metric").select_option("recall")
        expect(page.get_by_label("Selected ranking metric").get_by_text("0.994",exact=True)).to_be_visible()
        page.get_by_role("button",name="Operational diagnostics",exact=True).click()
        expect(page.get_by_text("7 / 30",exact=True)).to_be_visible()
        state["bad_model"]=True
        page.get_by_role("button",name="Refresh checks").click()
        expect(page.get_by_text("No current configuration snapshot.",exact=True)).to_be_visible()
        expect(page.get_by_text("7 / 30",exact=True)).to_have_count(0)
        page.get_by_role("button",name="Security audit",exact=True).click()
        expect(page.get_by_text("30 of 30 records on this page")).to_be_visible()
        page.get_by_label("Filter action on this page").select_option("auth.login")
        expect(page.get_by_text("15 of 30 records on this page")).to_be_visible()
        page.get_by_role("button",name="Next",exact=True).click()
        expect(page.get_by_text("5 of 5 records on this page")).to_be_visible()
        state["deny"]=True
        page.get_by_role("button",name="Refresh recent events").click()
        expect(page.get_by_role("heading",name="Owner access required")).to_be_visible()
        expect(page.get_by_text("document.ready",exact=True)).to_have_count(0)
        state["role"]="member";before=len(calls)
        page.reload()
        page.get_by_role("button",name="Security audit",exact=True).click()
        expect(page.get_by_role("heading",name="Owner access required")).to_be_visible()
        assert len(calls)==before and not errors,(calls,errors)
        browser.close()
        print("PASS: documented snapshot selection, independent operational failure, audit page/filter/denial and member no-fetch")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:47880");run(p.parse_args().base)
