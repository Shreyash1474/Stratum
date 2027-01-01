"""Fictional intercepted API fixture; never invokes a hosted model."""
import argparse,os,json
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
    state={"deny":False,"external":False};calls=[];sent=[]
    def route(r):
        p=urlparse(r.request.url).path.split("/api/v1",1)[1];calls.append((r.request.method,p))
        if p=="/auth/me":r.fulfill(json=USER)
        elif p=="/documents":r.fulfill(json=[])
        elif p=="/documents/library":r.fulfill(json={"items":[],"total":0,"summary":{"total":0,"ready":0,"failed":0,"ingestion":0,"chunking":0,"indexing":0,"chunk_count":0,"index_count":0,"department":{},"format":{}}})
        elif p=="/conversations":r.fulfill(json=[{"id":"conv","title":"Audit fixture"}])
        elif p=="/conversations/conv":r.fulfill(json={"turns":turns if not state["deny"] else [{"id":"t1","redacted":True}]})
        elif p=="/models/status":r.fulfill(json={"provider":"fixture","model":"fixture","configured":True,"external":True,"external_policy":state["external"]})
        elif p=="/documents/d1":r.fulfill(json={"id":"d1","filename":a["title"],"version":1,"department":"Legal","format":"txt","status":"ready","visibility":"organization","can_manage":False,"section_count":1,"chunk_count":1,"chunk_status":"ready","index_count":1,"index_status":"ready","chunk_strategy":"structural"})
        elif p=="/documents/d1/sections":r.fulfill(json=[{"position":0,"locator":"Text block 1","content":a["content"]}])
        elif p=="/chat/stream":
            sent.append(r.request.post_data_json)
            blocked={**abstain,"status":"provider_unavailable","answer":"No unverified answer was produced.","limitations":["Generation failed: privacy_sensitive_data_detected"],"conversation_id":"conv","turn_id":"t4"}
            body="event: response_delta\ndata: "+json.dumps({"validated":False,"text":"UNVALIDATED_FIXTURE"})+"\n\n"+"event: response_completed\ndata: "+json.dumps(blocked)+"\n\n"
            r.fulfill(status=200,content_type="text/event-stream",body=body)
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
        inspector.get_by_role("button",name="[1] Supplier agreement.txt",exact=False).click()
        inspector.get_by_role("button",name="Open exact document version").click()
        expect(page.get_by_role("heading",name="Source inspection")).to_be_visible()
        expect(page.get_by_text("Supplier agreement.txt",exact=True).last).to_be_visible()
        assert ("GET","/documents/d1") in calls
        page.get_by_role("button",name="Knowledge assistant",exact=True).click()
        expect(page.get_by_text("Annual independent audit required. [1]",exact=False).first).to_be_visible()
        page.get_by_label("Find a conversation").fill("no-match")
        expect(page.get_by_text("No matching titles")).to_be_visible()
        page.get_by_label("Find a conversation").fill("")

        page.get_by_role("button",name="Knowledge assistant",exact=True).click()
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        page.locator(".rag-turn").first.get_by_role("button",name="Evidence",exact=True).click()
        state["deny"]=True
        inspector.get_by_role("button",name="[1] Supplier agreement.txt",exact=False).click()
        expect(page.get_by_role("alert").filter(has_text="Citation access changed")).to_be_visible()
        expect(page.get_by_text("Annual independent audit required.",exact=False)).to_have_count(0)
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        expect(page.get_by_text("This turn is no longer available",exact=False)).to_be_visible()
        state["deny"]=False;state["external"]=True
        page.reload()
        page.get_by_role("button",name="Knowledge assistant",exact=True).click()
        page.get_by_role("button",name="Audit fixture",exact=True).click()
        page.get_by_text("Retrieval scope",exact=False).click()
        page.get_by_role("combobox",name="Department").select_option("Legal")
        page.get_by_label("Document format").select_option("pdf")
        page.get_by_label("Top K").select_option("10")
        page.get_by_label("Use previous turns when interpreting this question").uncheck()
        page.get_by_label("Question",exact=True).fill("Fictional scoped question")
        page.get_by_label("Consent to external generation for this request").check()
        page.get_by_role("button",name="Ask Stratum").click()
        expect(page.get_by_text("Hosted generation blocked by privacy protection",exact=False).first).to_be_visible()
        expect(page.get_by_text("UNVALIDATED_FIXTURE",exact=False)).to_have_count(0)
        assert len(sent)==1 and sent[0]["department"]=="Legal" and sent[0]["document_type"]=="pdf" and sent[0]["top_k"]==10 and not sent[0]["use_history"] and sent[0]["allow_external"]
        expect(page.get_by_label("Consent to external generation for this request")).not_to_be_checked()
        assert not errors,errors
        browser.close()
        print("PASS: persisted claims, exact citation preview, uncited evidence, abstention, no generation on canvas handoff, revoked scope, themes and mobile")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");a=p.parse_args();run(a.base)
