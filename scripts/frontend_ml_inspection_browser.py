"""Fictional registry and anomaly UI regression. No hosted calls or live inference."""
import argparse, os
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from frontend_retrieval_canvas_browser import USER
from library_fixture import fixture_library

def run(base):
    assert urlparse(base).hostname in {"localhost", "127.0.0.1"}
    did = "00000000-0000-4000-8000-000000000099"
    doc = {"id":did,"filename":"Fixture transactions.csv","format":"csv","status":"ready",
           "version":2,"department":"Finance","visibility":"organization","can_manage":True,"chunk_status":"ready","index_status":"ready","chunk_count":1,"index_count":1,"size_bytes":100,"created_at":"2026-01-01"}
    cm = {"accuracy":.8,"macro_f1":.75,"confusion_matrix":[[8,2],[0,0]]}
    validation = {**cm,"confusion_matrix":[[4,1],[1,4]]}
    artifact = {"artifact_bytes":100,"sha256":"a"*64,"training_seconds":1,"inference_ms_p95":.2}
    am = {"precision":.5,"recall":.5,"f1":.5,"average_precision":.6,"roc_auc":.7,
          "false_positive_rate":.1,"score_ms_per_transaction":.2,"tp":1,"fp":1,"fn":1,"tn":9}
    anomaly = {**artifact,"version":"fixture-1","algorithm":"fixture","test":am,"validation":am,
               "thresholds":{"default":.5}}
    registry = {"classification":{"model_version":"fixture","selected":"alpha","dataset_version":"fixture",
                     "labels":["contract","invoice"],"selection":"validation macro F1","split_counts":{"test":10},
                     "models":{"alpha":{**artifact,"test":cm,"validation":validation},
                               "beta":{**artifact,"test":validation,"validation":cm}}},
                "anomaly":{"active_model":"robust_statistics","selected":"robust_statistics","dataset_version":"fixture",
                     "feature_version":"fixture","registered_at":"2026-01-01","configuration":{},"columns":["transaction_id"],
                     "maximum_rows":1000,"models":{"robust_statistics":anomaly},"limitations":["Synthetic fixture only"]}}
    rows = [{"row":i,"transaction":{"transaction_id":f"TX-{i}","department":"Finance","supplier":"Demo",
              "amount":"10","transaction_date":"2026-01-01"},"score":score,"flagged":score>=.5,
             "features":{},"baseline":{"supplier_median":10,"department_median":10},"rules":[],
             "source_locator":f"CSV row {i}","review_status":status}
            for i,score,status in [(31,.8,"pending_review"),(32,.6,"resolved"),(33,.1,"pending_review")]]
    result = {"model_id":"robust_statistics","model_version":"fixture-1","threshold":.5,
              "review_level":"default","total":33,"warmup":30,"scored":3,"flagged":2,"results":rows,
              "limitations":["Synthetic training and evaluation; scores are not fraud probabilities.","First 30 rows are history only."],"can_review":True,"source":{"document_id":did,"version":2,"title":doc["filename"],"sha256":"a"*64}}
    source_calls = []
    def route(r):
        u=urlparse(r.request.url);path=u.path.split("/api/v1",1)[1]
        if path=="/auth/me":return r.fulfill(json=USER)
        if path=="/documents":return r.fulfill(json=[doc])
        if path=="/documents/library":return r.fulfill(json=fixture_library([doc],parse_qs(u.query)))
        if path=="/conversations":return r.fulfill(json=[])
        if path=="/models/status":return r.fulfill(json={"configured":False})
        if path=="/ml/models":return r.fulfill(json=registry)
        if path=="/ml/anomalies":return r.fulfill(json=result)
        if path.startswith("/documents/"):
            source_calls.append(path)
            return r.fulfill(status=404,json={"detail":"Document not found"})
        return r.fulfill(status=404,json={"detail":"Fixture endpoint unavailable"})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000},color_scheme="dark")
        page.set_default_timeout(10000);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/v1/**",route);page.goto(base)
        page.get_by_role("navigation",name="Workspace navigation").get_by_role("button",name="Model registry",exact=True).click()
        matrix=page.locator(".ml-matrix")
        expect(matrix).to_be_visible()
        metadata=page.locator("details.technical-details").filter(has=page.locator("summary",has_text="Classifier dataset and artifact"))
        expect(metadata.get_by_text("Model artifact",exact=True)).to_be_hidden()
        metadata.locator("summary").click()
        expect(metadata.get_by_text("Model artifact",exact=True)).to_be_visible()
        metadata.locator("summary").click()
        page.get_by_label("Matrix display").select_option("share")
        expect(matrix.get_by_text("80.0%",exact=True)).to_be_visible()
        page.get_by_label("Evaluation split").select_option("validation")
        expect(matrix.get_by_text("4 / 5",exact=True)).to_have_count(2)
        page.get_by_label("Inspect classifier").select_option("beta")
        expect(matrix.get_by_text("8 / 10",exact=True)).to_be_visible()
        page.get_by_role("button",name="Anomaly detection",exact=True).click()
        page.get_by_label("Authorized transaction CSV").select_option(did)
        page.get_by_role("button",name="Analyze transactions").click()
        expect(page.get_by_text("2 matching transactions",exact=True)).to_be_visible()
        expect(page.locator(".technical-fields dd").filter(has_text="Robust Statistics")).to_be_visible()
        detail=page.locator("details.technical-details").filter(has=page.locator("summary",has_text="Analysis technical details"))
        expect(detail.get_by_text("fixture-1",exact=True)).to_be_hidden()
        expect(page.get_by_text("Flags identify transactions for review",exact=False)).to_be_visible()
        detail.locator("summary").focus()
        page.keyboard.press("Enter")
        expect(detail.get_by_text("fixture-1",exact=True)).to_be_visible()
        page.keyboard.press("Enter")
        expect(detail.get_by_text("fixture-1",exact=True)).to_be_hidden()
        methodology=page.locator("details.technical-details").filter(has=page.locator("summary",has_text="Methodology and limitations"))
        expect(methodology.get_by_text("First 30 rows are history only.",exact=True)).to_be_hidden()
        methodology.locator("summary").click()
        expect(methodology.get_by_text("First 30 rows are history only.",exact=True)).to_be_visible()
        page.set_viewport_size({"width":360,"height":800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"Mobile overflow with methodology expanded"
        page.set_viewport_size({"width":1440,"height":1000})
        page.get_by_role("combobox",name="Review status").select_option("resolved")
        expect(page.get_by_text("1 matching transactions",exact=True)).to_be_visible()
        expect(page.locator("summary").filter(has_text="TX-32")).to_be_visible()
        page.get_by_role("button",name="Open source version").click()
        expect(page.get_by_role("heading",name="Source inspection")).to_be_visible()
        expect(page.get_by_text("Document is no longer accessible.",exact=True)).to_be_visible()
        assert any(did in p for p in source_calls),source_calls
        assert not errors,errors
        browser.close()
        print("PASS: matrix model/split/display selection, flagged-only status filter and exact-ID source denial")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:47880");run(p.parse_args().base)
