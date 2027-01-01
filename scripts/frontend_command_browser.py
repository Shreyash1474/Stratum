"""Browser acceptance using fictional API fixtures only; no real backend or hosted requests."""
import argparse, os, base64
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from library_fixture import fixture_library
from playwright.sync_api import sync_playwright, expect

def run(base, screenshots):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    user={"user_id":"demo-user","organization_id":"demo-org","organization":"Meridian Demo","email":"demo@example.invalid","role":"owner"}
    def doc(i, stage, kind="pdf", dept="Finance"):
        status="processing" if stage=="ingestion" else "ready"
        return {"id":f"doc-{i}","filename":f"Fictional document {i:03d}.{kind}","size_bytes":2048,"created_at":"2026-12-21T12:00:00Z","department":dept,"format":kind,"status":status,"version":2 if i%2 else 1,"visibility":"private" if i%2 else "organization","can_manage":i%2==0,"chunk_status":"pending" if stage in {"ingestion","chunking"} else "ready","chunk_count":3 if stage not in {"ingestion","chunking"} else 0,"chunk_strategy":"structural","index_status":"failed" if stage=="failed" else "ready" if stage=="ready" else "pending","index_count":3 if stage=="ready" else 0}
    docs=[doc(0,"ready"),doc(1,"failed","csv"),doc(2,"ingestion","txt","HR"),doc(3,"chunking","docx","HR"),doc(4,"indexing","xlsx")]+[doc(i,"ready") for i in range(5,101)]
    docs[-1]["effective_category"]="supplier_agreement";docs[-1]["classification_reviewed"]=True
    requests=[]
    def handle(route):
        parsed=urlparse(route.request.url); path=parsed.path.split("/api/v1",1)[1];q=parse_qs(parsed.query);requests.append((path,route.request.method,q))
        if path=="/auth/me":route.fulfill(json=user)
        elif path=="/documents" and route.request.method=="POST":route.fulfill(status=409,json={"detail":"Identical document already uploaded or version conflict"})
        elif path=="/documents/library":route.fulfill(json=fixture_library(docs,q))
        elif path=="/documents":
            offset=int(q.get("offset",[0])[0]);route.fulfill(json=docs[offset:offset+100])
        elif path=="/conversations":route.fulfill(json=[{"id":"conversation-1","title":"Fictional supplier question","updated_at":"2026-12-21T12:00:00Z"}])
        elif path=="/agent/executions":route.fulfill(json={"items":[{"id":"job-1","tool_name":"financial_analysis","status":"completed","created_at":"2026-12-21T12:00:00Z"}],"has_more":False})
        elif path=="/models/status":route.fulfill(json={"configured":True,"model":"fixture-model","provider":"fixture-provider","external":True})
        elif path.count("/")==2 and path.startswith("/documents/"):route.fulfill(json={**next(d for d in docs if d["id"]==path.split("/")[-1]),"section_count":1})
        elif path.endswith("/pdf-preview"):
            route.fulfill(body=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aG6kAAAAASUVORK5CYII="),content_type="image/png",headers={"X-Stratum-PDF-Pages":"2"})
        elif path.endswith("/sections"):route.fulfill(json=[{"position":0,"locator":"Page 1","content":"Fictional extracted evidence."}])
        else:route.fulfill(status=404,json={"detail":"Fixture route unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        page.set_default_timeout(7000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",handle)
        page.goto(base)
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()
        expect(page.get_by_text("Fictional supplier question")).to_be_visible()
        expect(page.get_by_text("financial analysis",exact=False)).to_be_visible()
        expect(page.get_by_text("fixture-model",exact=True)).to_be_visible()
        expect(page.get_by_test_id("index-readiness")).to_have_text("96%")
        if screenshots:page.screenshot(path=str(screenshots/"command-center-dark.png"),full_page=True)
        page.get_by_label("Atlas search").fill("document 001")
        expect(page.get_by_role("button",name="Inspect atlas document Fictional document 001.csv")).to_be_visible()
        expect(page.get_by_role("button",name="Inspect atlas document Fictional document 000.pdf")).to_have_count(0)
        expect(page.get_by_label("Selected atlas document").get_by_text("Needs attention")).to_be_visible()
        page.get_by_label("Atlas group by").select_option("format")
        expect(page.locator(".atlas-group-heading").get_by_text("CSV",exact=True)).to_be_visible()
        page.get_by_role("button",name="Open source inspector").click()
        expect(page.get_by_text("Fictional extracted evidence.")).to_be_visible()
        page.get_by_role("button",name="Overview",exact=True).click()
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()

        page.get_by_label("Distribution by").select_option("format")
        expect(page.locator(".distribution").get_by_text("CSV",exact=True)).to_be_visible()
        page.locator(".pipeline-stage.failed").click()
        expect(page.get_by_label("Processing stage")).to_have_value("failed")
        expect(page.get_by_role("button",name="Fictional document 001.csv",exact=False)).to_be_visible()
        expect(page.get_by_role("button",name="Fictional document 000.pdf",exact=False)).to_have_count(0)
        page.get_by_role("button",name="Clear filters").click()
        page.get_by_label("Search filenames").fill("document 000")
        expect(page.get_by_role("button",name="Fictional document 000.pdf",exact=False)).to_be_visible()
        page.get_by_role("button",name="Grid",exact=True).click()
        page.get_by_role("button",name="Fictional document 000.pdf",exact=False).click()
        expect(page.get_by_text("Fictional extracted evidence.")).to_be_visible()
        page.get_by_role("button",name="PDF preview",exact=True).click()
        expect(page.get_by_alt_text("PDF page 1")).to_be_visible()
        page.get_by_role("button",name="Next page",exact=True).click()
        expect(page.get_by_alt_text("PDF page 2")).to_be_visible()
        expect(page.get_by_role("button",name="Next page",exact=True)).to_be_disabled()
        page.get_by_role("button",name="Source sections").click()
        page.get_by_role("button",name="Table",exact=True).click()
        page.get_by_label("Search filenames").fill("")
        page.get_by_label("File type",exact=False).select_option("csv")
        expect(page.get_by_role("button",name="Fictional document 001.csv",exact=False)).to_be_visible()
        page.get_by_role("button",name="Clear filters").click()
        page.get_by_label("Search filenames").fill("document 100")
        expect(page.get_by_role("button",name="Fictional document 100.pdf",exact=False)).to_be_visible()
        expect(page.get_by_text("1–1 of 1 matching · 101 accessible")).to_be_visible()
        page.get_by_role("button",name="Clear filters").click()
        page.get_by_role("combobox",name="Classification").select_option("supplier_agreement")
        expect(page.get_by_role("button",name="Fictional document 100.pdf",exact=False)).to_be_visible()
        page.get_by_role("button",name="Clear filters").click()
        expect(page.get_by_text("1–10 of 101 matching · 101 accessible")).to_be_visible()
        page.locator(".library-pagination").get_by_role("button",name="Next").click()
        expect(page.get_by_text("11–20 of 101 matching · 101 accessible")).to_be_visible()
        page.locator(".library-pagination").get_by_role("button",name="Previous").click()
        expect(page.get_by_role("button",name="Fictional document 000.pdf",exact=False)).to_be_visible()
        page.get_by_label("Choose documents").set_input_files([{"name":"invalid.exe","mimeType":"application/octet-stream","buffer":b"bad"},{"name":"fiction.txt","mimeType":"text/plain","buffer":b"fixture"}])
        expect(page.get_by_text("invalid.exe: Unsupported file type")).to_be_visible()
        expect(page.get_by_role("button",name="Upload 1 file")).to_be_enabled()
        page.get_by_role("button",name="Upload 1 file").click()
        expect(page.get_by_text("fiction.txt: Identical document already uploaded or version conflict")).to_be_visible()
        expect(page.get_by_role("button",name="Remove fiction.txt")).to_be_visible()
        page.get_by_role("button",name="Remove fiction.txt").click()
        page.get_by_label("Search filenames").fill("document 001")
        page.get_by_role("button",name="Fictional document 001.csv",exact=False).click()
        expect(page.get_by_text("Fictional extracted evidence.")).to_be_visible()
        expect(page.get_by_role("button",name="Delete",exact=True)).to_have_count(0)
        if screenshots:page.screenshot(path=str(screenshots/"library.png"),full_page=True)
        page.get_by_label("Color theme").select_option("light")
        page.get_by_role("button",name="Overview",exact=True).click()
        expect(page.get_by_role("heading",name="Workspace overview")).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"command-center-light.png"),full_page=True)
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile command center overflow"
        page.get_by_role("button",name="Open navigation").click()
        page.get_by_role("dialog",name="Workspace navigation").get_by_role("button",name="Document library").click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile library overflow"
        assert not errors, errors
        print("PASS: command center real-state fixtures, pipeline filtering, distribution, recent activity, table/grid, bounded pagination, upload validation and duplicate retention, read-only controls, responsive layout")
        browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);args=p.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    run(args.base,args.screenshots)
