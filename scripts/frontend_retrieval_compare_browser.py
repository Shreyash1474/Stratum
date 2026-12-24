"""Fictional API fixtures for paired authorized retrieval snapshots; no hosted calls."""
import argparse, os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER, candidate, trace

def run(base,screenshots):
    assert urlparse(base).hostname in {"127.0.0.1","localhost"}
    requests=[]; state={"result":"normal"}
    def route(r):
        path=urlparse(r.request.url).path.split("/api/v1",1)[1]
        if path=="/auth/me":r.fulfill(json=USER)
        elif path in ("/documents","/conversations"):r.fulfill(json=[])
        elif path=="/agent/executions":r.fulfill(json={"items":[]})
        elif path=="/models/status":r.fulfill(json={"configured":True,"provider":"fixture","model":"fixture-model"})
        elif path=="/search/context":
            body=r.request.post_data_json;requests.append(body)
            if state["result"]=="error":return r.fulfill(status=503,json={"detail":"Retrieval unavailable"})
            if state["result"]=="forbidden":return r.fulfill(status=403,json={"detail":"Access denied"})
            result=trace(body["mode"])
            if body["mode"]=="hybrid_rerank":
                result["evidence"]=[
                    {**result["evidence"][0],"content":"Expanded policy excerpt."},
                    {**candidate(2,3,4.9),"context_tokens":37},
                    {**candidate(0,1,7.1),"version":2,"context_tokens":42},
                ]
                result["lexical_results"] += [{**candidate(3,i,.1),"chunk_id":f"extra-{i}","provenance":{"sources":[{"locator":f"CSV row {i}"}]}} for i in range(4,21)]
                result["context_tokens"]=121
            if state["result"]=="empty":
                for field in ("lexical_results","dense_results","results","reranked_results","evidence","context_omissions"):result[field]=[]
                result["context_tokens"]=0
            r.fulfill(json=result)
        else:r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        page.set_default_timeout(7000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Investigate knowledge",exact=True).click()
        query=page.get_by_label("Business question")
        strategy=page.get_by_label("Strategy",exact=False)
        submit=page.get_by_role("button",name="Run investigation")
        panel=page.get_by_label("Retrieval comparison",exact=True)
        pin=page.get_by_label("Comparison baseline")
        query.fill("Which supplier contracts require security audits?")
        strategy.select_option("lexical");submit.click()
        page.get_by_role("button",name="Pin baseline",exact=True).click()
        expect(pin.get_by_text("Baseline pinned",exact=True)).to_be_visible()
        assert len(requests)==1,"Pin must not make an API request"
        strategy.select_option("hybrid_rerank");submit.click()
        expect(panel).to_be_visible()
        assert len(requests)==2 and all("allow_external" not in r for r in requests)
        assert requests[0]["query"]==requests[1]["query"]
        rows=panel.locator(".compare-row")
        expect(rows).to_have_count(4)
        expect(panel.locator(".compare-stats")).to_contain_text("25%")
        expect(panel.locator(".compare-row").filter(has_text="Supplier agreement A.txt").filter(has_text="v1")).to_contain_text("Removed")
        expect(panel.locator(".compare-row").filter(has_text="Supplier agreement A.txt").filter(has_text="v2")).to_contain_text("Added")
        rows.filter(has_text="Vendor security policy.txt").click()
        expect(panel.locator(".compare-excerpts")).to_contain_text("Encryption at rest and annual independent audit required.")
        expect(panel.locator(".compare-excerpts")).to_contain_text("Expanded policy excerpt.")
        expect(panel.get_by_text("Returned excerpts differ",exact=False)).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"paired-dark.png"),full_page=True)
        panel.get_by_role("button",name="Retained",exact=True).click();expect(rows).to_have_count(1)
        panel.get_by_role("button",name="Changes",exact=True).click();expect(rows).to_have_count(4)
        panel.get_by_role("button",name="All",exact=True).click()
        rows.filter(has_text="Supplier agreement B.txt").click()
        expect(panel.get_by_text("Not selected in this run.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Canvas",exact=True).click()
        page.get_by_label("Jump to stage").select_option("dense")
        assert page.locator(".graph-scroll").evaluate("el=>el.scrollTop>0"),"Semantic jump must scroll within graph"
        page.get_by_label("Jump to stage").select_option("lexical")
        expect(page.locator(".lane-lexical").get_by_text("CSV row 4",exact=True)).to_be_visible()
        page.get_by_role("button",name="Compare",exact=True).click();expect(panel).to_be_visible()
        page.get_by_label("Color theme").select_option("light")
        if screenshots:page.screenshot(path=str(screenshots/"paired-light.png"),full_page=True)
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile overflow"
        page.set_viewport_size({"width":1440,"height":1000})
        query.fill("Different question")
        expect(pin.get_by_text("Question or filters changed.",exact=False)).to_be_visible()
        submit.click()
        expect(page.get_by_label("Retrieval execution canvas")).to_be_visible()
        expect(page.get_by_role("button",name="Compare",exact=True)).to_have_count(0)
        pin.get_by_role("button",name="Restore scope").click()
        expect(query).to_have_value(requests[0]["query"])
        page.get_by_label("Top K").select_option("10");submit.click()
        expect(panel.get_by_text("Top K differs",exact=False)).to_be_visible()
        state["result"]="error";submit.click()
        expect(page.get_by_role("alert").get_by_text("Retrieval unavailable")).to_be_visible()
        expect(panel).to_have_count(0);expect(pin.get_by_text("Baseline pinned",exact=True)).to_be_visible()
        state["result"]="empty";submit.click()
        expect(panel).to_be_visible();expect(rows).to_have_count(2)
        expect(rows.first).to_contain_text("Removed")
        pin.get_by_role("button",name="Replace baseline").click()
        state["result"]="empty";submit.click()
        expect(panel.get_by_text("Neither run selected evidence.",exact=False)).to_be_visible()
        state["result"]="forbidden";submit.click()
        expect(page.get_by_role("alert").get_by_text("Access denied")).to_be_visible()
        expect(pin).to_have_count(0);expect(panel).to_have_count(0)
        state["result"]="normal";submit.click()
        page.get_by_role("button",name="Pin baseline",exact=True).click()
        pin.get_by_role("button",name="Clear baseline").click()
        expect(pin.get_by_role("button",name="Pin baseline",exact=True)).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: paired retrieval evidence identity/version, rank deltas, excerpts, scope guard, top K, errors, empty evidence, stage navigation, themes and mobile")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);a=p.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    run(a.base,a.screenshots)
