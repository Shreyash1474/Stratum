"""Fictional API fixtures for the bounded, read-only source occurrence graph."""
import argparse, os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from library_fixture import fixture_library
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER

def doc(i,name,status="ready",version=1):
    return {"id":f"doc-{i}","filename":name,"department":"Legal","format":"txt","status":status,"version":version,"visibility":"organization","can_manage":False,"chunk_status":"ready","chunk_count":1,"chunk_strategy":"structural","index_status":"ready","index_count":1}

def entity(doc_id,i,typ,value,review="unreviewed",version=1,original=None):
    return {"id":f"{doc_id}-{i}","document_id":doc_id,"document_version":version,"entity_type":typ,"original_text":original or value,"normalized_value":value,"locator":f"Text block {i+1}","section_position":i,"start_offset":0,"end_offset":len(original or value),"model_identifier":"fixture-NER","extraction_method":"rule","review_status":review}

def run(base,screenshots):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    docs=[doc(1,"Supplier agreement A.txt"),doc(2,"Supplier agreement B.txt"),doc(3,"Vendor policy.txt"),doc(4,"Unavailable.txt"),doc(5,"Pending extraction.txt"),doc(6,"Old extraction version.txt",version=2),doc(7,"Not ready.txt","processing")]
    a=[entity("doc-1",0,"organization","Nimbus Supply","confirmed"),entity("doc-1",1,"contract_id","CON-2026-001","confirmed"),entity("doc-1",2,"organization","Nimbus Supply"),entity("doc-1",3,"person","Fictional Person"),entity("doc-1",4,"email","fake@example.invalid"),entity("doc-1",5,"organization","Rejected Supplier","rejected")]
    b=[entity("doc-2",0,"organization","Nimbus Supply"),entity("doc-2",1,"contract_id","CON-2026-002"),entity("doc-2",2,"organization","NIMBUS SUPPLY"),entity("doc-2",3,"supplier_id","SUP-008")]
    c=[entity("doc-3",0,"policy_id","POL-SEC-009","confirmed"),entity("doc-3",1,"organization","Nimbus Supply"),entity("doc-3",2,"location","Bengaluru")]
    recorded=[]; state={"deny":False}
    def route(r):
        parsed=urlparse(r.request.url);path=parsed.path.split("/api/v1",1)[1]
        if path=="/auth/me":r.fulfill(json=USER)
        elif path=="/documents/library":r.fulfill(json=fixture_library(docs,parse_qs(parsed.query)))
        elif path=="/documents":r.fulfill(json=docs)
        elif path=="/conversations":r.fulfill(json=[])
        elif path=="/agent/executions":r.fulfill(json={"items":[]})
        elif path=="/models/status":r.fulfill(json={"configured":True,"provider":"fixture","model":"fixture-model"})
        elif path.startswith("/entities/"):
            recorded.append((path,r.request.method,parse_qs(parsed.query)))
            if path=="/entities/doc-4" or (path=="/entities/doc-2" and state["deny"]):return r.fulfill(status=403,json={"detail":"Access denied"})
            if path=="/entities/doc-5":return r.fulfill(json={"status":"pending","items":[],"total":0})
            vals={"/entities/doc-1":a,"/entities/doc-2":b,"/entities/doc-3":c,"/entities/doc-6":[entity("doc-6",0,"organization","Stale version")]}[path]
            r.fulfill(json={"status":"ready","items":vals,"total":125 if path=="/entities/doc-3" else len(vals),"truncated":path=="/entities/doc-3"})
        elif path.count("/")==2 and path.startswith("/documents/"):r.fulfill(json={**next(d for d in docs if d["id"]==path.split("/")[-1]),"section_count":1})
        elif path.endswith("/sections"):r.fulfill(json=[{"position":0,"locator":"Text block 1","content":"Fictional authorized supplier excerpt."}])
        else:r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1540,"height":1000},color_scheme="dark")
        page.set_default_timeout(7000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("button",name="Knowledge graph",exact=True).click()
        expect(page.get_by_role("heading",name="Knowledge graph")).to_be_visible()
        picker=page.get_by_role("group",name="Source documents")
        expect(picker.get_by_text("Not ready.txt",exact=True)).to_have_count(0)
        assert not recorded
        for name in ("Supplier agreement A.txt","Supplier agreement B.txt","Vendor policy.txt"):
            picker.get_by_role("checkbox",name=name,exact=False).check()
        page.get_by_role("button",name="Build graph").click()
        expect(page.get_by_role("heading",name="Document–entity network")).to_be_visible()
        expect(page.get_by_label("Document coverage").get_by_text("3 / 125 occurrences read · Partial coverage")).to_be_visible()
        assert len(recorded)==3 and all(req[1]=="GET" and req[2]=={"limit":["100"],"offset":["0"]} for req in recorded)
        graph=page.get_by_label("Scrollable document and entity graph")
        inspector=page.get_by_label("Graph source inspector")
        expect(graph.locator(".kg-doc-node")).to_have_count(3)
        expect(graph.locator(".kg-label-node")).to_have_count(7)
        nimbus=graph.get_by_role("button",name="organization Nimbus Supply 3 sources · 4 mentions",exact=True)
        nimbus.click()
        expect(inspector.get_by_role("heading",name="Nimbus Supply",exact=True)).to_be_visible()
        expect(inspector.locator(".kg-mentions article")).to_have_count(4)
        expect(graph.locator(".kg-doc-node.linked-node")).to_have_count(3)
        expect(inspector.get_by_text("confirmed",exact=True)).to_be_visible()
        expect(graph.get_by_text("Rejected Supplier",exact=True)).to_have_count(0)
        expect(graph.get_by_text("Fictional Person",exact=True)).to_have_count(0)
        expect(graph.get_by_text("fake@example.invalid",exact=True)).to_have_count(0)
        assert graph.locator("canvas").evaluate("c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((n,i)=>i%4===3&&n>0)")
        if screenshots:page.locator(".kg-result").screenshot(path=str(screenshots/"graph-dark.png"))
        page.get_by_label("Shared labels only").check()
        expect(graph.locator(".kg-label-node")).to_have_count(1)
        page.get_by_label("Confirmed only").check()
        expect(page.get_by_text("No matching business labels",exact=True)).to_be_visible()
        page.get_by_label("Shared labels only").uncheck()
        expect(graph.locator(".kg-label-node")).to_have_count(3)
        page.get_by_label("Confirmed only").uncheck()
        page.get_by_label("Entity type").select_option("contract_id")
        expect(graph.locator(".kg-label-node")).to_have_count(2)
        page.get_by_label("Find label").fill("CON-2026-001")
        expect(graph.locator(".kg-label-node")).to_have_count(1)
        page.get_by_label("Find label").fill("");page.get_by_label("Entity type").select_option("")
        page.get_by_label("Color theme").select_option("light")
        if screenshots:page.locator(".kg-result").screenshot(path=str(screenshots/"graph-light.png"))
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile graph overflow"
        assert graph.evaluate("g=>g.scrollWidth>g.clientWidth"),"Internal graph scroll expected"
        page.set_viewport_size({"width":1540,"height":1000})
        # A new read failure must not retain old source occurrences.
        state["deny"]=True
        page.get_by_role("button",name="Reload graph").click()
        expect(page.get_by_label("Document coverage").get_by_text("unavailable",exact=True)).to_be_visible()
        expect(graph.get_by_text("CON-2026-002",exact=True)).to_have_count(0)
        # Selecting scope invalidates the previous snapshot.
        for name in ("Unavailable.txt","Pending extraction.txt","Old extraction version.txt"):
            picker.get_by_role("checkbox",name=name,exact=False).check()
        expect(page.get_by_role("heading",name="Document–entity network")).to_have_count(0)
        page.get_by_role("button",name="Build graph").click()
        expect(page.get_by_label("Document coverage").get_by_text("version mismatch",exact=True)).to_be_visible()
        expect(page.get_by_label("Document coverage").get_by_text("pending",exact=True)).to_be_visible()
        expect(graph.get_by_text("Stale version",exact=True)).to_have_count(0)
        # Document membership revocation in parent refresh invalidates the graph.
        docs.pop(0)
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.get_by_role("alert").get_by_text("Document scope changed.",exact=False)).to_be_visible()
        expect(page.get_by_role("heading",name="Document–entity network")).to_have_count(0)
        page.get_by_role("button",name="Clear",exact=True).click()
        picker.get_by_role("checkbox",name="Vendor policy.txt",exact=False).check()
        page.get_by_role("button",name="Build graph").click()
        expect(graph.get_by_text("POL-SEC-009",exact=True)).to_be_visible()
        graph.get_by_text("POL-SEC-009",exact=True).click()
        inspector.get_by_role("button",name="Vendor policy.txt").click()
        expect(page.get_by_text("Fictional authorized supplier excerpt.")).to_be_visible()
        # Workspace navigation discards all graph data.
        page.get_by_role("button",name="Knowledge graph",exact=True).click()
        expect(page.get_by_role("heading",name="Find connections in your documents")).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: explicit source scope, exact label grouping, review filters, original provenance, canvas links, version rejection, access loss, partial coverage, document navigation, themes and mobile")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);a=p.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    run(a.base,a.screenshots)
