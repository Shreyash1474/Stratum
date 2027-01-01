"""Fictional API fixture; no external LLM, live tool or real document access."""
import argparse, os
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER
from frontend_workflow_observatory_browser import job

def run(base):
    assert urlparse(base).hostname in {"localhost","127.0.0.1"}
    doc={"id":"00000000-0000-4000-8000-000000000099","filename":"Fixture finances.csv","format":"csv","status":"ready","version":1,"department":"Finance","visibility":"organization"}
    calls=[];jobs={};actions={};state={"mismatch":False,"deny":False}
    def route(r):
        path=urlparse(r.request.url).path.split("/api/v1",1)[1]
        method=r.request.method
        if path=="/auth/me":return r.fulfill(json=USER)
        if path=="/documents":return r.fulfill(json=[doc])
        if path=="/conversations":return r.fulfill(json=[])
        if path=="/models/status":return r.fulfill(json={"configured":False})
        if path=="/agent/execute":
            assert r.request.post_data_json["tool"]["name"]=="workbook_inventory"
            return r.fulfill(json={"result":{"sheets":[{"name":"CSV","rows":51,"columns":3}]}})
        if path=="/agent/executions":
            if method=="GET":return r.fulfill(json={"items":[],"has_more":False})
            body=r.request.post_data_json
            assert body["require_approval"] is True
            j=job(len(jobs)+1,body["tool"]["name"],"awaiting_approval","awaiting_approval",0)
            jobs[j["id"]]=j;actions[j["id"]]=body["tool"];calls.append(("create",j["id"],body["tool"]))
            return r.fulfill(json=j)
        if path.startswith("/agent/executions/"):
            _,_,_,id,action=path.split("/")
            if id not in jobs or state["deny"]:return r.fulfill(status=404,json={"detail":"not_found"})
            j=jobs[id]
            if action=="inspect":return r.fulfill(json={**j,"trace":None})
            payload=r.request.post_data_json
            assert actions[id]==payload
            calls.append((action,id,payload))
            if action=="reject":
                j.update(status="rejected",approval_state="rejected")
                return r.fulfill(json=j)
            if action=="approve":
                j.update(status="ready",approval_state="approved")
                return r.fulfill(json={**j,"id":"00000000-0000-4000-8000-000000000098"} if state["mismatch"] else j)
            if action=="resume":
                assert j["approval_state"]=="approved"
                j.update(status="completed",attempts=1)
                return r.fulfill(json={"checkpoint":j,"replayed":False,"result":{"result":{"columns":[{"name":"Revenue","original":"Revenue","missing":0,"kinds":{"number":20}}],"duplicate_rows":[]}}})
        return r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000})
        page.set_default_timeout(10000);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("navigation",name="Workspace navigation").get_by_role("button",name="Financial intelligence",exact=True).click()
        page.get_by_label("Workbook or CSV").select_option(doc["id"])
        page.get_by_label("Last column",exact=True).fill("6")
        expect(page.get_by_role("button",name="Inspect table",exact=True)).to_be_disabled()
        expect(page.get_by_text("Range exceeds this sheet's 51 rows × 3 columns.")).to_be_visible()
        assert not calls
        page.get_by_label("Last column",exact=True).fill("3")
        page.get_by_label("Last row",exact=True).fill("40")
        page.get_by_role("button",name="Inspect table",exact=True).click()
        panel=page.get_by_label("Action checkpoint")
        expect(panel.get_by_role("heading",name="Review tool action")).to_be_visible()
        expect(panel).to_contain_text(doc["id"])
        expect(page.get_by_label("Last row",exact=True)).to_be_disabled()
        assert [c[0] for c in calls]==["create"]
        panel.get_by_role("button",name="Reject action",exact=True).click()
        expect(panel.get_by_text("Rejection recorded",exact=True)).to_be_visible()
        assert [c[0] for c in calls]==["create","reject"]
        page.get_by_role("button",name="Inspect table",exact=True).click()
        panel.get_by_role("button",name="Approve and execute").click()
        expect(page.get_by_role("heading",name="Detected columns")).to_be_visible()
        assert [c[0] for c in calls][-3:]==["create","approve","resume"]
        id=calls[-1][1]
        panel.get_by_role("button",name="Inspect execution").click()
        detail=page.get_by_label("Execution inspection")
        expect(detail.get_by_text("Exact-ID inspection",exact=True)).to_be_visible()
        expect(detail.get_by_text(id,exact=True)).to_be_visible()
        state["deny"]=True
        page.get_by_role("button",name="Refresh executions").click()
        expect(detail.get_by_role("alert")).to_be_visible()
        expect(detail.get_by_text(id,exact=True)).to_have_count(0)
        state["deny"]=False;state["mismatch"]=True
        page.get_by_role("navigation",name="Workspace navigation").get_by_role("button",name="Financial intelligence",exact=True).click()
        page.get_by_label("Workbook or CSV").select_option(doc["id"])
        page.get_by_label("Last row",exact=True).fill("40")
        page.get_by_role("button",name="Inspect table",exact=True).click()
        panel.get_by_role("button",name="Approve and execute").click()
        expect(page.get_by_role("alert").get_by_text("Execution identity mismatch")).to_be_visible()
        assert calls[-1][0]=="approve"
        assert not errors,errors
        browser.close()
        print("PASS: original action approval/rejection, no premature resume, exact ID handoff, access denial and mismatched checkpoint guard")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:31975");run(p.parse_args().base)
