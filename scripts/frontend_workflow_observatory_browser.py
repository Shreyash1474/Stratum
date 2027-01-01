"""Fictional API fixtures for durable checkpoint and recorded trace inspection."""
import argparse, os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER

def job(i,tool,status,approval,attempts,error=None):
    return dict(id=f"00000000-0000-4000-8000-0000000000{i:02}",tool_name=tool,status=status,approval_state=approval,attempts=attempts,error_code=error,created_at="2026-12-25T09:00:00Z",updated_at="2026-12-25T09:01:00Z",expires_at="2026-12-26T09:00:00Z",approved_at="2026-12-25T09:00:01Z" if approval=="approved" else None)

def run(base,screenshots):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    jobs=[job(1,"financial_analysis","completed","approved",1),job(2,"table_inspect","awaiting_approval","awaiting_approval",0),job(3,"spreadsheet_aggregate","failed","not_required",3,"retry_exhausted"),job(4,"workbook_inventory","completed","not_required",1),job(5,"document_metadata","completed","not_required",1)]
    trace={"route":"tool","nodes":[{"node":n,"elapsed_ms":t} for n,t in zip(["authorize","validate_tool","execute_tool","finalize"],[1.2,3.8,12.5,86.5])],"graph_steps":4,"tool_calls":1,"budgets":{"max_steps":20,"max_tool_calls":1,"max_seconds":90,"concurrent_requests_per_process":2}}
    seen=[];state={"deny":False,"list_error":False,"cancel_error":False}
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1]
        if path=="/auth/me":r.fulfill(json=USER)
        elif path in ("/documents","/conversations"):r.fulfill(json=[])
        elif path=="/agent/executions":
            q=parse_qs(u.query);seen.append((r.request.method,path,q))
            if state["list_error"]:return r.fulfill(status=503,json={"detail":"Unavailable"})
            r.fulfill(json={"items":jobs[:4] if q.get("offset",["0"])[0]=="0" else jobs[4:],"has_more":q.get("offset",["0"])[0]=="0"})
        elif path.startswith("/agent/executions/"):
            seen.append((r.request.method,path,{}))
            selected=next(x for x in jobs if x["id"]==path.split("/")[3])
            if path.endswith("/inspect"):
                if state["deny"]:return r.fulfill(status=404,json={"detail":"not_found"})
                value=trace if selected is jobs[0] else ({**trace,"nodes":[{"node":"finalize","elapsed_ms":1}]} if selected is jobs[4] else None)
                r.fulfill(json={**selected,"trace":value})
            elif path.endswith("/cancel"):
                assert r.request.method=="POST" and selected is jobs[1]
                if state["cancel_error"]:return r.fulfill(status=409,json={"detail":"invalid_state"})
                selected.update(status="cancelled",approval_state="cancelled")
                r.fulfill(json=selected)
            else:r.fulfill(status=404,json={"detail":"Unexpected request"})
        else:r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1560,"height":1000},color_scheme="dark")
        page.set_default_timeout(8000)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("navigation",name="Workspace navigation").get_by_role("button",name="Agent workflows",exact=True).click()
        expect(page.get_by_role("heading",name="Workflow observatory")).to_be_visible()
        register=page.locator(".wo-job-list")
        expect(register.locator("button")).to_have_count(4)
        assert ("GET","/agent/executions",{"limit":["20"],"offset":["0"]}) in seen
        register.get_by_role("button",name="financial analysis",exact=False).click()
        detail=page.get_by_label("Execution inspection")
        graph=page.get_by_label("Recorded execution trace")
        expect(graph.locator(".wo-node")).to_have_count(4)
        graph.locator(".wo-node").filter(has_text="Execute tool").click()
        inspector=page.get_by_label("Node inspector")
        expect(inspector.get_by_role("heading",name="Execute tool")).to_be_visible()
        expect(inspector.get_by_text("12.50 ms",exact=True)).to_be_visible()
        expect(inspector.get_by_text("8.70 ms",exact=True)).to_be_visible()
        expect(graph.get_by_text("4 steps / 1 tool calls")).to_be_visible()
        assert graph.locator(".wo-time-row").last.locator(".wo-track>span").evaluate("e=>e.style.width")=="100%"
        detail.get_by_text("Checkpoint timestamps and expiry").click()
        expect(detail.get_by_text("Approved",exact=True).last).to_be_visible()
        if screenshots:page.screenshot(path=str(screenshots/"workflow-dark.png"),full_page=True)
        page.get_by_label("Color theme").select_option("light")
        if screenshots:page.screenshot(path=str(screenshots/"workflow-light.png"),full_page=True)
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.get_by_label("Scrollable execution path").evaluate("e=>e.scrollWidth>e.clientWidth")
        page.set_viewport_size({"width":1560,"height":1000})
        page.get_by_role("combobox",name="Status").select_option("failed")
        expect(register.locator("button")).to_have_count(1)
        register.get_by_role("button",name="spreadsheet aggregate",exact=False).click()
        expect(detail.get_by_role("heading",name="Checkpoint only")).to_be_visible()
        expect(detail.get_by_text("retry_exhausted")).to_be_visible()
        expect(graph).to_have_count(0)
        expect(detail.get_by_role("button",name="Cancel execution")).to_have_count(0)
        page.get_by_role("combobox",name="Status").select_option("all")
        page.get_by_label("Find on this page").fill("table_inspect")
        expect(register.locator("button")).to_have_count(1)
        register.get_by_role("button",name="table inspect",exact=False).click()
        expect(detail.get_by_role("heading",name="Checkpoint only")).to_be_visible()
        detail.get_by_role("button",name="Cancel execution").click()
        detail.get_by_role("button",name="Keep execution").click()
        assert not any(m=="POST" for m,_,_ in seen)
        detail.get_by_role("button",name="Cancel execution").click()
        state["cancel_error"]=True
        detail.get_by_role("button",name="Confirm cancellation").click()
        expect(detail.get_by_role("alert")).to_contain_text("409")
        expect(detail.get_by_role("button",name="Cancel execution")).to_have_count(0)
        state["cancel_error"]=False
        page.get_by_role("button",name="Refresh executions").click()
        detail.get_by_role("button",name="Cancel execution").click()
        detail.get_by_role("button",name="Confirm cancellation").click()
        expect(detail.get_by_text("cancelled",exact=True).first).to_be_visible()
        assert len([x for x in seen if x[0]=="POST"])==2
        page.get_by_label("Find on this page").fill("")
        register.get_by_role("button",name="workbook inventory",exact=False).click()
        expect(detail.get_by_role("heading",name="Checkpoint only")).to_be_visible()
        register.get_by_role("button",name="financial analysis",exact=False).click()
        expect(graph).to_be_visible()
        state["deny"]=True
        page.get_by_role("button",name="Refresh executions").click()
        expect(detail.get_by_role("alert")).to_contain_text("404")
        expect(graph).to_have_count(0)
        state["deny"]=False
        page.get_by_role("button",name="Next",exact=True).click()
        expect(register.get_by_role("button",name="document metadata",exact=False)).to_be_visible()
        assert ("GET","/agent/executions",{"limit":["20"],"offset":["20"]}) in seen
        register.get_by_role("button",name="document metadata",exact=False).click()
        expect(detail.get_by_text("No valid completed trace to display.")).to_be_visible()
        state["list_error"]=True
        page.get_by_role("button",name="Refresh executions").click()
        expect(page.locator(".wo-queue").get_by_role("alert")).to_contain_text("503")
        expect(detail.get_by_text("No valid completed trace to display.")).to_have_count(0)
        assert not errors,errors
        browser.close()
        print("PASS: recorded node path, exact entry/gap values, checkpoint-only states, filtering, pagination, cancellation, denied refresh, malformed trace, themes and mobile")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");p.add_argument("--screenshots",type=Path);a=p.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    run(a.base,a.screenshots)
