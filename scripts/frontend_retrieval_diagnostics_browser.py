"""Fictional retrieval UI fixture. No live retrieval or hosted calls."""
import argparse, os
from urllib.parse import urlparse,parse_qs
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER, trace
from library_fixture import fixture_library

def run(base):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    calls=[];source_requests=[]
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1]
        if path=="/auth/me":return r.fulfill(json=USER)
        if path in ("/documents","/conversations"):return r.fulfill(json=[])
        if path=="/documents/library":return r.fulfill(json=fixture_library([],parse_qs(u.query)))
        if path=="/agent/executions":return r.fulfill(json={"items":[]})
        if path=="/models/status":return r.fulfill(json={"configured":False})
        if path=="/search/context":
            body=r.request.post_data_json;calls.append(body)
            t=trace(body["mode"]);t["context_budget"]=body["context_budget"]
            t["context_tokenizer"]={"model":"fixture-bge","method":"sum of model-token counts per serialized evidence block"}
            t["context_omissions"]=[{"chunk_id":"chunk-2","reason":"token_budget"},{"chunk_id":"chunk-3","reason":"source_diversity_limit"},{"chunk_id":"unknown","reason":"parent_expansion_skipped"}]
            return r.fulfill(json=t)
        if path.startswith("/documents/"):
            source_requests.append(path)
            return r.fulfill(status=404,json={"detail":"Document not found"})
        return r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        page.set_default_timeout(10000);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Investigate knowledge",exact=True).click()
        page.get_by_label("Business question").fill("Which contracts require audits?")
        page.get_by_text("Retrieval settings & scope",exact=True).click()
        submit=page.get_by_role("button",name="Run investigation")
        page.get_by_role("combobox",name="Top K").select_option("10")
        page.get_by_role("combobox",name="Rerank limit").select_option("6")
        expect(submit).to_be_disabled()
        page.get_by_role("combobox",name="Top K").select_option("5")
        page.get_by_role("combobox",name="Candidate pool").select_option("10")
        page.get_by_role("combobox",name="Token budget").select_option("512")
        page.get_by_role("combobox",name="Per-document cap").select_option("1")
        page.get_by_label("Expand parent context",exact=True).uncheck()
        page.get_by_label("Include historical versions",exact=True).check()
        page.get_by_label("Uploaded from",exact=True).fill("2026-01-01")
        page.get_by_label("Uploaded through",exact=True).fill("2026-12-31")
        submit.click()
        panel=page.get_by_label("Evidence allocation",exact=True)
        expect(panel).to_be_visible()
        assert calls[-1]=={"query":"Which contracts require audits?","mode":"hybrid_rerank","top_k":5,"candidate_k":10,"rerank_k":6,"context_budget":512,"max_per_document":1,"expand_parents":False,"include_history":True,"allow_fallback":False,"created_after":"2026-01-01","created_before":"2026-12-31"}
        expect(panel.get_by_role("meter")).to_have_attribute("aria-valuemax","512")
        expect(panel.get_by_text("428 remaining",exact=True)).to_be_visible()
        expect(panel.get_by_text("Unresolved passage identity",exact=True)).to_be_visible()
        panel.get_by_label("Filter reason").select_option("Token budget")
        expect(panel.locator(".allocation-row")).to_have_count(1)
        expect(panel.locator(".allocation-row")).to_contain_text("Supplier agreement B.txt")
        page.get_by_role("button",name="Pin baseline",exact=True).click()
        page.get_by_label("Include historical versions",exact=True).uncheck()
        expect(page.get_by_text("Question or filters changed.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Restore scope",exact=True).click()
        expect(page.get_by_label("Include historical versions",exact=True)).to_be_checked()
        page.get_by_role("combobox",name="Token budget").select_option("1024")
        submit.click()
        expect(page.get_by_label("Retrieval comparison")).to_be_visible()
        expect(page.get_by_text("Settings differ: Token budget.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Ranking list",exact=True).click()
        expect(panel).to_be_visible()
        page.get_by_role("button",name="Canvas",exact=True).click()
        page.get_by_label("Color theme").select_option("light")
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":1440,"height":1000})
        page.get_by_label("Passage inspector").get_by_role("button",name="Open source version").click()
        expect(page.get_by_label("Document source inspector").get_by_text("Document is no longer accessible.")).to_be_visible()
        assert "/documents/doc-1" in source_requests,source_requests
        assert not errors,errors
        browser.close()
        print("PASS: scoped tuning, limits, budget meter, omission filter, compare guard, light/mobile and exact-ID access recheck")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");run(p.parse_args().base)
