"""Live synthetic source inference, review lifecycle and tenant isolation."""
import csv,math,secrets,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
import smoke
from smoke import Client

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from app.anomaly_data import dataset,COLUMNS
smoke.BASE="http://127.0.0.1:37880/api/v1"

def account():
    c=Client()
    c.request("/auth/register","POST",{"email":f"anomaly-{uuid4().hex}@example.com","password":secrets.token_urlsafe(24),"organization":"Anomaly acceptance"},201)
    return c

def upload(client,path,visibility="private"):
    boundary="stratum-"+uuid4().hex
    data=(f'--{boundary}\r\nContent-Disposition: form-data; name="department"\r\n\r\nFinance\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="visibility"\r\n\r\n{visibility}\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
          'Content-Type: application/octet-stream\r\n\r\n').encode()+path.read_bytes()+f"\r\n--{boundary}--\r\n".encode()
    return client.request("/documents","POST",data,201,f"multipart/form-data; boundary={boundary}")

def make_demo(path):
    rows,_=dataset(77)
    rows=rows[:100]
    # Explicit synthetic investigation case, unseen in the fixed model-training seed.
    rows[-1]["amount"]="900000.00";rows[-1]["budget_amount"]="10000.00"
    rows[-1]["supplier"]=rows[-2]["supplier"];rows[-1]["invoice_id"]=rows[-2]["invoice_id"]
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=COLUMNS);writer.writeheader();writer.writerows(rows)
    return rows

def ready(c,doc):
    # Anomaly inference reads original bytes; no vector index is necessary.
    for _ in range(120):
        d=c.request("/documents/"+doc)
        if d["status"]=="ready":return
        if d["status"]=="failed":raise AssertionError(d)
        time.sleep(1)
    raise AssertionError("Document not ready")

def main():
    a,b,foreign=account(),Client(),account()
    member=f"anomaly-{uuid4().hex}@example.com"
    inv=a.request("/organizations/invitations","POST",{"email":member},201)
    b.request("/auth/accept-invite","POST",{"email":member,"token":inv["token"],"password":secrets.token_urlsafe(24)},201)
    ids=[]
    try:
        config=a.request("/ml/models")["anomaly"]
        assert set(config["models"])=={"robust_statistics","isolation_forest"}
        assert config["active_model"] in config["models"]
        print("Model selection:",config["selected"],"| Active:",config["active_model"])
        for n,m in config["models"].items():
            print(n,"validation F1",m["validation"]["f1"],"held-out F1",m["test"]["f1"],"held-out AP",m["test"]["average_precision"])
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"stratum-anomaly-synthetic.csv";rows=make_demo(path)
            d=upload(a,path,visibility="private")["id"];ids.append(d);ready(a,d)
            def run(c,n="robust_statistics",level="default",expected=200):
                return c.request("/ml/anomalies","POST",{"document_id":d,"model":n,"review_level":level},expected=expected,timeout=90)
            run(Client(),expected=401);run(b,expected=404);run(foreign,expected=404)
            robust=run(a);forest=run(a,"isolation_forest")
            for r in (robust,forest):
                assert r["total"]==100 and r["warmup"]==30 and r["scored"]==70
                assert r["source"]["document_id"]==d and r["source"]["version"]==1
                assert all(math.isfinite(x["score"]) and x["source_locator"]==f"CSV row {x['row']}" and x["transaction"]==rows[x["row"]-2] for x in r["results"])
                assert r["flagged"]==sum(x["score"]>=r["threshold"] for x in r["results"])
            assert robust["model_version"]!=forest["model_version"]
            assert [x["score"] for x in robust["results"]]!=[x["score"] for x in forest["results"]]
            forced=robust["results"][-1]
            assert forced["flagged"] and forced["row"]==101 and "invoice_seen_for_supplier" in forced["rules"]
            assert "amount_at_least_50_percent_above_declared_transaction_budget" in forced["rules"]
            assert run(a,level="more")["flagged"]>=robust["flagged"]>=run(a,level="fewer")["flagged"]
            print("PASS: real robust/Isolation Forest scores, exact CSV provenance, thresholds and computed rule triggers")
            grant=a.request("/documents/"+d+"/grants","POST",{"email":member},201)
            assert not run(b)["can_review"]
            body={"document_id":d,"model":"robust_statistics","review_level":"default",
                  "source_row":101,"model_version":robust["model_version"],"status":"requires_investigation"}
            b.request("/ml/anomalies/review","PUT",body,expected=404)
            foreign.request("/ml/anomalies/review","PUT",body,expected=404)
            a.request("/ml/anomalies/review","PUT",dict(body,model_version="stale"),expected=409)
            a.request("/ml/anomalies/review","PUT",dict(body,source_row=2),expected=422)
            assert a.request("/ml/anomalies/review","PUT",body)["status"]=="requires_investigation"
            assert run(a)["results"][-1]["review_status"]=="requires_investigation"
            assert run(b)["results"][-1]["review_status"]=="requires_investigation"
            a.request("/documents/"+d+"/grants/"+grant["user_id"],"DELETE")
            run(b,expected=404)
            a.request("/documents/"+d,"DELETE");ids.remove(d);run(a,expected=404)
            print("PASS: owner review, persisted status, grant/revoke, cross-tenant denial and deletion")
    finally:
        for d in ids:a.request("/documents/"+d,"DELETE")
        for c in (a,b,foreign):c.request("/auth/logout","POST")
    print("GROUP 3E3 FINANCIAL ANOMALY ACCEPTANCE PASSED")

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--demo":
        path=Path(sys.argv[2])
        if path.exists():raise SystemExit("Demo path already exists")
        make_demo(path);print("Created 100 fictional transactions:",path)
    else:main()
