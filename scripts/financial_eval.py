"""Independent reviewed ledger truth; actual graph calls, exact cells and negative tests."""
from decimal import Decimal
import json
import tempfile
import time
from pathlib import Path
import smoke
from index_smoke import account, ready
from batch1_finish_smoke import upload
smoke.BASE="http://127.0.0.1:37880/api/v1"

LEDGER=("Period,Supplier,Revenue,Cost,Budget,Currency\n"
        "2026-Q2,Atlas,100,60,70,INR\n"
        "2026-Q2,Nimbus,200,140,150,INR\n"
        "2026-Q3,Atlas,120,72,80,INR\n"
        "2026-Q3,Nimbus,240,168,170,INR\n")

def main():
    a,b=account(),account()
    documents=[]
    results=[]
    def add(name,content):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/name
            path.write_text(content)
            doc=upload(a,path)["id"]
            documents.append(doc)
            ready(a,doc)
            return doc
    try:
        doc=add("reviewed-ledger.csv",LEDGER)
        base={"document_id":doc,"start_row":1,"end_row":5,"start_column":1,"end_column":6,
              "value_column":"revenue","unit":"money","currency_column":"currency","period_column":"period"}
        q3={**base,"filters":[{"column":"period","values":["2026-Q3"]}]}
        def run(label,params,expected=None,cells=None,status=200,client=a):
            start=time.perf_counter()
            result=client.request("/agent/execute","POST",{"route":"tool","tool":{"name":"financial_analysis","arguments":params}},
                                  expected=status,timeout=110)
            row={"id":label,"expected_http":status,"wall_ms":round((time.perf_counter()-start)*1000,2)}
            if status==200:
                assert result["status"]=="completed"
                assert result["tool_calls"]==1 and result["graph_steps"]<=result["budgets"]["max_steps"]
                value=result["result"]
                actual={p["label"]:Decimal(p["value"]) for p in value["results"]}
                assert len(actual)==len(expected)
                assert set(actual)==set(expected),actual
                assert all(abs(actual[k]-Decimal(v))<Decimal("1e-20") for k,v in expected.items()),actual
                actual_cells={x["cell"] for p in value["results"] for x in p["inputs"]}
                assert actual_cells==set(cells),actual_cells
                assert value["source"]["document_id"]==params["document_id"] and value["source"]["sha256"]
                if label=="growth":
                    assert {x["cell"] for p in value["results"] for x in p["denominator_inputs"]}=={"C2","C3"}
                row.update({"actual":{k:str(v) for k,v in actual.items()},"source_cells":sorted(actual_cells),
                            "graph_steps":result["graph_steps"],"tool_calls":result["tool_calls"]})
            row["passed"]=True
            results.append(row)
            print("PASS: financial rubric",json.dumps(row),flush=True)
        run("revenue_total",{**q3,"operation":"sum"},{"Total":"360"},["C4","C5"])
        run("expense_total",{**q3,"value_column":"cost","operation":"sum"},{"Total":"240"},["D4","D5"])
        run("supplier_cost",{**q3,"value_column":"cost","operation":"supplier_expenditure","group_by":"supplier"},{"Atlas":"72","Nimbus":"168"},["D4","D5"])
        run("growth",{**base,"operation":"quarter_over_quarter","previous_period":"2026-Q2","current_period":"2026-Q3"},{"2026-Q2 → 2026-Q3":"20"},["C4","C5"])
        run("gross_margin",{**q3,"operation":"gross_margin","comparison_column":"cost"},{"Total":"33.333333333333333333333333333333333333"},["C4","C5","D4","D5"])
        run("budget_variance",{**q3,"value_column":"cost","operation":"budget_variance","comparison_column":"budget"},{"Total":"-10"},["D4","D5","E4","E5"])
        run("mixed_periods",{**base,"operation":"sum"},status=422)
        run("unauthorized",{**q3,"operation":"sum"},status=404,client=b)
        zero=add("zero-revenue.csv",LEDGER.replace("120,72,80","0,72,80").replace("240,168,170","0,168,170"))
        run("zero_denominator",{**q3,"document_id":zero,"operation":"gross_margin","comparison_column":"cost"},status=422)
    finally:
        for doc in reversed(documents):a.request("/documents/"+doc,"DELETE")
        for c in (a,b):c.request("/auth/logout","POST")

if __name__=="__main__":main()
