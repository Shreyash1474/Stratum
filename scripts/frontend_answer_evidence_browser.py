"""Fictional intercepted API fixture; never invokes a hosted model."""
import argparse,os
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER

def run(base):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    provenance={"sources":[{"locator":"Text block 1"}]}
    def passage(i,title,content):
        return {"evidence_id":f"E{i}","document_id":f"d{i}","version":1,"title":title,"provenance":provenance,"content":content,"retrieval_rank":i,"rrf_score":.03,"reranking_score":5.2}
    a=passage(1,"Supplier agreement.txt","Contract terms. Annual independent audit required. Other terms.")
    b=passage(2,"Uncited policy.txt","Uncited fictional text.")
    c={"citation_id":"c1","number":1,"evidence_id":"E1","document_id":"d1","document_title":a["title"],"version":1,"provenance":provenance,"source_excerpt":"Annual independent audit required."}
    resp={"status":"answered","answer":"Annual independent audit required. [1]","claims":[{"text":"Annual independent audit required.","citation_numbers":[1]}],"citations":[c],"evidence_supplied":[a,b],"provider":"fixture","model":"fixture-model","usage":{"total_tokens":50},"timings_ms":{"total":120,"generation":80},"limitations":["Semantic entailment is not guaranteed."],"follow_up_questions":[],"generation_attempts":1}
    abstain={**resp,"status":"insufficient_evidence","answer":"Insufficient authorized evidence.","claims":[],"citations":[],"evidence_supplied":[]}
    turns=[{"id":"t1","question":"Which audits are required?","response":resp},{"id":"t2","question":"What is the renewal date?","response":abstain},{"id":"t3","redacted":True}]
    state={"deny":False};calls=[]
    def route(r):
        p=urlparse(r.request.url).path.split("/api/v1",1)[1];calls.append((r.request.method,p))
        if p=="/auth/me":r.fulfill(json=USER)
        elif p=="/documents":r.fulfill(json=[])
        elif p=="/conversations":r.fulfill(json=[{"id":"conv","title":"Audit fixture"}])
        elif p=="/conversations/conv":r.fulfill(json={"turns":turns if not state["deny"] else [{"id":"t1","redacted":True}]})
        elif p=="/models/status":r.fulfill(json={"provider":"fixture","model":"fixture","configured":True,"external":True,"external_policy":False})
        elif p=="/citations/c1":
            if state["deny"]:r.fulfill(status=404,json={"detail":"not_found"})
            else:r.fulfill(json={**c,"content":a["content"]})
        else:r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1560,"height":1000},color_scheme="dark")
        page.set_default_timeout(8000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Knowledge assistant",exact=True).click()
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        inspector=page.locator(".rag-evidence")
        expect(inspector.get_by_text("No factual claims recorded for this response.")).to_be_visible()
        expect(page.get_by_text("This turn is no longer available",exact=False)).to_be_visible()
        expect(page.get_by_label("Consent to external generation for this request")).to_be_disabled()
        page.locator(".rag-turn").first.get_by_role("button",name="Evidence",exact=True).click()
        expect(inspector.get_by_label("Recorded claims").get_by_text("1 mapped citations")).to_be_visible()
        inspector.get_by_role("button",name="[1] Supplier agreement.txt",exact=False).click()
        source=inspector.get_by_label("Authorized source preview")
        expect(source.locator("mark")).to_have_text(c["source_excerpt"])
        inspector.get_by_role("button",name="Passages",exact=True).click()
        expect(inspector.get_by_text("1 / 2",exact=True)).to_be_visible()
        expect(inspector.get_by_text("Not linked",exact=True)).to_be_visible()
        inspector.get_by_role("button",name="Close",exact=True).click()
        expect(source).to_have_count(0)
        inspector.get_by_role("button",name="Execution",exact=True).click()
        expect(inspector.get_by_text("120.00 ms",exact=True)).to_be_visible()
        page.get_by_label("Color theme").select_option("light")
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width":1560,"height":1000})
        inspector.get_by_role("button",name="Explore query in Intelligence canvas").click()
        expect(page.get_by_label("Business question")).to_have_value(turns[0]["question"])
        assert not any(m=="POST" for m,p in calls)
        page.get_by_role("button",name="Knowledge assistant",exact=True).click()
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        page.locator(".rag-turn").first.get_by_role("button",name="Evidence",exact=True).click()
        state["deny"]=True
        inspector.get_by_role("button",name="[1] Supplier agreement.txt",exact=False).click()
        expect(page.get_by_role("alert")).to_contain_text("Citation access changed")
        expect(page.get_by_text("Annual independent audit required.",exact=False)).to_have_count(0)
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        expect(page.get_by_text("This turn is no longer available",exact=False)).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: persisted claims, exact citation preview, uncited evidence, abstention, no generation on canvas handoff, revoked scope, themes and mobile")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");a=p.parse_args();run(a.base)
