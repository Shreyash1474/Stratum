"""Live local classifier, persisted review, and existing ACL checks."""
import secrets
import tempfile
import time
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client
from index_smoke import account,ready
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

def wait(c,d):
    for _ in range(180):
        r=c.request("/classification/"+d)
        if r["status"]=="failed":raise AssertionError(r)
        if r["status"] in {"predicted","uncertain"}:return r
        time.sleep(1)
    raise AssertionError("Classification timed out")

def main():
    a,foreign,b=account(),account(),Client()
    member=f"classification-{uuid4().hex}@example.com"
    invite=a.request("/organizations/invitations","POST",{"email":member},201)
    b.request("/auth/accept-invite","POST",{"email":member,"token":invite["token"],"password":secrets.token_urlsafe(24)},201)
    meta=a.request("/classification/model")
    assert meta["synthetic"] and len(meta["models"])==2 and meta["split_counts"]["test"]==96
    for n,m in meta["models"].items():
        print(n,"validation macro F1",round(m["validation"]["macro_f1"],4),"test accuracy",round(m["test"]["accuracy"],4),"test macro F1",round(m["test"]["macro_f1"],4),"p95 ms",round(m["inference_ms_p95"],3))
    print("Selected:",meta["model_version"],"selective coverage/accuracy:",meta["selective_test_coverage"],meta["selective_test_accuracy"])
    ids=[]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"document.txt"
            f.write_text("Bill to accounts payable. Invoice number INV-123. Quantity and unit price are itemized with GST, subtotal, total amount payable and remittance instructions.")
            d=upload(a,f,visibility="private")["id"];ids.append(d)
            result=wait(a,d);ready(a,d)
            assert result["status"]=="predicted" and result["predicted_category"]=="invoice",result
            assert result["model_version"]==meta["model_version"] and result["predicted_at"]
            print("PASS: automatic inference from parsed source, persisted model and timestamp")
            for c in (b,foreign):
                c.request("/classification/"+d,expected=404)
                c.request("/classification/"+d+"/classify","POST",expected=404)
                c.request("/classification/"+d+"/review","PUT",{"category":"hr_policy"},404)
            grant=a.request("/documents/"+d+"/grants","POST",{"email":member},201)
            assert b.request("/classification/"+d)["predicted_category"]=="invoice"
            b.request("/classification/"+d+"/review","PUT",{"category":"hr_policy"},404)
            a.request("/classification/"+d+"/review","PUT",{"category":"procurement"})
            a.request("/classification/"+d+"/classify","POST",expected=202)
            r=wait(a,d)
            assert r["predicted_category"]=="invoice" and r["effective_category"]=="procurement" and r["review_status"]=="reviewed"
            assert b.request("/classification/"+d)["effective_category"]=="procurement"
            a.request("/documents/"+d+"/grants/"+grant["user_id"],"DELETE")
            b.request("/classification/"+d,expected=404)
            print("PASS: correction retained through reclassification; grants and revocation independent of category")
            f.write_text("Hello there")
            u=upload(a,f,visibility="private")["id"];ids.append(u)
            r=wait(a,u);assert r["status"]=="uncertain" and r["effective_category"]=="other_unknown",r
            print("PASS: short unsupported text remains uncertain")
            a.request("/documents/"+d,"DELETE");ids.remove(d)
            a.request("/classification/"+d,expected=404)
            print("PASS: source deletion removes classification access")
    finally:
        for d in ids:a.request("/documents/"+d,"DELETE")
    print("GROUP 3E1 DOCUMENT CLASSIFICATION ACCEPTANCE PASSED")
if __name__=="__main__":main()
