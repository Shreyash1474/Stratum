"""Fictional API fixtures: rank identity, selected path, modes, error states and layout."""
import argparse, os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

USER={"user_id":"user-1","organization_id":"org-1","organization":"Meridian Demo","email":"demo@example.invalid","role":"owner"}
def candidate(i,rank,score):
    titles=["Supplier agreement A.txt","Vendor security policy.txt","Supplier agreement B.txt","Unrelated financial report.csv"]
    texts=["Annual independent security audit required.","Encryption at rest and annual independent audit required.","Quarterly security audit required.","Unrelated fictional financial record."]
    return {"chunk_id":f"chunk-{i}","document_id":f"doc-{i}","title":titles[i],"version":1,"format":"txt","department":"General","provenance":{"sources":[{"locator":f"Text block {i+1}"}]},"content":texts[i],"rank":rank,"score":score}
def trace(mode):
    lex=[candidate(0,1,8.12),candidate(1,2,5.21),candidate(2,3,2.8)] if mode!="dense" else []
    dense=[candidate(1,1,.91),candidate(0,2,.87),candidate(2,3,.79),candidate(3,4,.52)] if mode!="lexical" else []
    fused=[candidate(0,1,.032),candidate(1,2,.031),candidate(2,3,.029),candidate(3,4,.015)] if mode.startswith("hybrid") else lex or dense
    reranked=[{**fused[i],"retrieval_rank":fused[i]["rank"],"reranking_rank":n,"reranking_score":s} for n,(i,s) in enumerate([(1,8.2),(0,7.1),(2,4.9),(3,-8.5)],1)] if mode=="hybrid_rerank" else fused
    evidence=[{**p,"evidence_id":"E-"+p["chunk_id"],"context_tokens":42,"content":p["content"]} for p in reranked[:2]]
    return {"effective_mode":mode,"model":{"model":"fixture-bge"} if mode!="lexical" else None,"reranker":{"model":"fixture-reranker"} if mode=="hybrid_rerank" else None,"lexical_results":lex,"dense_results":dense,"results":fused,"reranked_results":reranked,"evidence":evidence,"context_tokens":84,"context_budget":2048,"context_omissions":[{"chunk_id":"chunk-2","reason":"evidence_limit"}],"timings_ms":{"lexical":14,"embedding":48,"dense":10,"fusion":1,"reranking":42,"context":17,"total":132}}
def run(base,screenshots):
    assert urlparse(base).hostname in {"127.0.0.1","localhost"}
    seen=[];outcomes=[];state={"result":"normal"}
    def route(r):
        path=urlparse(r.request.url).path.split("/api/v1",1)[1]
        if path=="/auth/me":r.fulfill(json=USER)
        elif path=="/documents":r.fulfill(json=[])
        elif path=="/conversations":r.fulfill(json=[])
        elif path=="/agent/executions":r.fulfill(json={"items":[]})
        elif path=="/models/status":r.fulfill(json={"configured":True,"provider":"fixture","model":"fixture-model"})
        elif path=="/search/context":
            body=r.request.post_data_json;seen.append(body);outcomes.append((state["result"],body["mode"]))
            if state["result"]=="error":r.fulfill(status=503,json={"detail":"Retrieval unavailable"})
            else:
                result=trace(body["mode"])
                if state["result"]=="empty":
                    for field in ("lexical_results","dense_results","results","reranked_results","evidence","context_omissions"):result[field]=[]
                    result["context_tokens"]=0
                r.fulfill(json=result)
        else:r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        page.set_default_timeout(7000)
        errors=[];duplicate_keys=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("console",lambda m:duplicate_keys.append(m.text) if "Encountered two children with the same key" in m.text else None)
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Investigate knowledge",exact=True).click()
        expect(page.get_by_role("heading",name="Intelligence canvas")).to_be_visible()
        expect(page.get_by_role("heading",name="Begin an investigation")).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"canvas-idle.png"))
        page.get_by_label("Business question").fill("Which supplier contracts require security audits?")
        page.get_by_role("button",name="Run investigation").click()
        inspector=page.get_by_label("Passage inspector")
        expect(inspector.get_by_role("heading",name="Vendor security policy.txt")).to_be_visible()
        expect(page.get_by_text("13 matching stage links",exact=False)).to_be_visible()
        expect(page.locator(".flow-node")).to_have_count(17)
        assert seen[-1]["mode"]=="hybrid_rerank" and seen[-1]["top_k"]==5
        assert not seen[-1].get("allow_external")
        expect(page.locator(".flow-node.linked")).to_have_count(5)
        # Lines drawn by the actual rank graph, not static decoration.
        assert page.locator("canvas.flow-connections").evaluate("c => c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((n,i)=>i%4===3&&n>0)")
        page.get_by_role("button",name="Reranking rank 2: Supplier agreement A.txt").click()
        expect(inspector.get_by_text("Annual independent security audit required.")).to_be_visible()
        expect(inspector.get_by_text("1 → 2",exact=True)).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"canvas-completed.png"))
        page.get_by_role("button",name="Isolate path").click()
        expect(page.locator(".flow-node")).to_have_count(5)
        page.get_by_role("button",name="Show all candidates").click()
        page.get_by_role("button",name="Reranking rank 3: Supplier agreement B.txt").click()
        expect(inspector.get_by_text("Not selected",exact=True)).to_be_visible()
        expect(inspector.get_by_text("evidence limit",exact=True)).to_be_visible()
        page.get_by_role("button",name="Compact nodes").click()
        expect(page.locator(".flow-board")).to_have_class("flow-board compact")
        page.get_by_role("button",name="Ranking list").click()
        expect(page.get_by_role("navigation",name="Ranking stages")).to_be_visible()
        expect(page.locator(".flow-node")).to_have_count(0)
        expect(page.locator(".investigation-result")).to_have_count(0)
        page.get_by_role("button",name="Canvas",exact=True).click()
        expect(page.locator(".investigation-result")).to_have_count(1)
        expect(page.locator(".flow-node")).to_have_count(17)
        page.get_by_label("Strategy",exact=False).select_option("lexical")
        page.get_by_role("button",name="Run investigation").click()
        expect(page.locator(".lane-dense").get_by_text("Skipped",exact=True)).to_be_visible()
        expect(page.locator(".lane-rerank").get_by_text("Skipped",exact=True)).to_be_visible()
        expect(page.get_by_text("5 matching stage links",exact=False)).to_be_visible()
        expect(page.locator(".investigation-result")).to_have_count(1)
        expect(page.locator(".flow-node")).to_have_count(8)
        state["result"]="empty";page.get_by_role("button",name="Run investigation").click()
        expect(inspector.get_by_text("No candidates returned for this query.")).to_be_visible()
        expect(page.locator(".investigation-result")).to_have_count(1)
        expect(page.locator(".flow-node")).to_have_count(0)
        state["result"]="error"
        before=len(seen)
        with page.expect_response(lambda response: urlparse(response.url).path.endswith("/search/context") and response.request.method=="POST") as failed:
            page.get_by_role("button",name="Run investigation").click()
        assert failed.value.status==503,failed.value.status
        assert len(seen)==before+1 and outcomes[-1]==("error","lexical"),outcomes
        expect(page.locator(".intelligence-canvas").get_by_role("alert")).to_contain_text("Retrieval unavailable")
        # Keep the zero-node assertion. If stale nodes remain, report their
        # visibility and the current fixture-only canvas state for debugging.
        try:
            expect(page.get_by_role("heading",name="Begin an investigation")).to_be_visible()
            expect(page.locator(".flow-node")).to_have_count(0)
            expect(page.locator(".investigation-result")).to_have_count(0)
            # Also detect a graph that returns after an initially correct failure render.
            page.wait_for_timeout(750)
            expect(page.locator(".intelligence-canvas").get_by_role("alert")).to_contain_text("Retrieval unavailable")
            expect(page.get_by_role("heading",name="Begin an investigation")).to_be_visible()
            expect(page.locator(".flow-node")).to_have_count(0)
            expect(page.locator(".investigation-result")).to_have_count(0)
        except AssertionError:
            print("FAIL: fixture 503 canvas diagnostic:",page.locator(".intelligence-canvas").inner_text()[:1500],flush=True)
            print("Fixture request modes/outcomes:",outcomes,flush=True)
            print("Remaining fixture nodes:",page.locator(".flow-node").evaluate_all("nodes => nodes.map(n => ({label:n.getAttribute('aria-label'),visible:!!n.getClientRects().length}))"),flush=True)
            raise
        state["result"]="normal";page.get_by_label("Strategy",exact=False).select_option("hybrid_rerank");page.get_by_role("button",name="Run investigation").click()
        expect(inspector.get_by_role("heading",name="Vendor security policy.txt")).to_be_visible()
        expect(page.locator(".investigation-result")).to_have_count(1)
        expect(page.locator(".flow-node")).to_have_count(17)
        page.get_by_label("Color theme").select_option("light")
        if screenshots:page.screenshot(path=str(screenshots/"canvas-light.png"))
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile overflow"
        assert page.locator(".graph-scroll").evaluate("el=>el.scrollWidth>el.clientWidth"),"Graph should scroll inside canvas on mobile"
        assert not errors,errors
        assert not duplicate_keys,duplicate_keys
        browser.close()
        print("PASS: retrieval canvas actual identity links, rank change, source inspector, isolation, compact/list views, lexical skipped stages, empty/failure states, responsive canvas")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);a=p.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    run(a.base,a.screenshots)
