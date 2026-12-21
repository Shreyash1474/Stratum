"""Deterministic synthetic accounts-payable benchmark, labels separate from inputs."""
import argparse,csv,random
from datetime import date,timedelta
from pathlib import Path

VERSION="stratum-financial-synthetic-v1"
COLUMNS=("transaction_id","transaction_date","department","supplier","category","amount","currency",
         "payment_method","invoice_id","purchase_order_id","reporting_period","budget_category","budget_amount")
PATTERNS=("large_payment","duplicate_invoice","repeated_payment","supplier_spend","burst_frequency","budget_deviation","department_spend","historical_change")

def dataset(seed=42,days=120):
    if not 90<=days<=180:raise ValueError("days must be 90–180")
    rng=random.Random(seed);rows=[];labels=[];start=date(2026,1,1)
    departments={"IT":(12000,"software"),"HR":(3500,"services"),"Operations":(8000,"materials"),"Finance":(5500,"services")}
    last_by_supplier={}
    for day in range(days):
        when=start+timedelta(days=day)
        # Normal cadence varies, including weekends, with overlapping amounts.
        n=rng.randint(4,10) if when.weekday()<5 else rng.randint(2,5)
        for _ in range(n):
            dept=rng.choice(list(departments));base,category=departments[dept]
            supplier=f"SUP-{dept[:2].upper()}-{rng.randrange(1,5)}"
            planned=round(base*rng.lognormvariate(0,.35),2)
            amount=round(planned*rng.lognormvariate(0,.27),2)
            index=len(rows)+1;invoice=f"INV-{index:05}"
            pattern="normal"
            # Injections on all periods after warm-up; never give the label or pattern to the model.
            if day>=8 and rng.random()<.085:
                kind=rng.choice(PATTERNS)
                prior=last_by_supplier.get(supplier)
                if kind in {"duplicate_invoice","repeated_payment"} and prior:
                    if kind=="duplicate_invoice":invoice=prior["invoice_id"]
                    else:amount=float(prior["amount"])
                    pattern=kind
                elif kind=="burst_frequency" and rows and rows[-1]["transaction_date"]==str(when):
                    previous=rows[-1];supplier=previous["supplier"];dept=previous["department"];category=previous["category"]
                    planned=float(previous["budget_amount"]);amount=round(planned*rng.uniform(.85,1.4),2);pattern=kind
                elif kind not in {"duplicate_invoice","repeated_payment","burst_frequency"}:
                    amount=round(amount*rng.uniform(1.7,4.5),2)
                    if kind in {"supplier_spend","department_spend","historical_change"}:planned=round(amount*rng.uniform(.8,1.2),2)
                    pattern=kind
            row=dict(transaction_id=f"TX-{index:05}", transaction_date=str(when),department=dept,supplier=supplier,
                     category=category,amount=f"{amount:.2f}",currency="INR",payment_method=rng.choice(["bank_transfer","card"]),
                     invoice_id=invoice,purchase_order_id=f"PO-{index:05}",reporting_period=when.strftime("%Y-%m"),
                     budget_category=category,budget_amount=f"{planned:.2f}")
            rows.append(row);labels.append({"transaction_id":row["transaction_id"],"label":int(pattern!="normal"),"pattern":pattern})
            last_by_supplier[supplier]=row
    return rows,labels

def write_dataset(output,seed=42,days=120):
    output.mkdir(parents=True,exist_ok=True)
    rows,labels=dataset(seed,days)
    for name,fields,values in (("transactions.csv",COLUMNS,rows),("labels.csv",("transaction_id","label","pattern"),labels)):
        with (output/name).open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(values)
    return rows,labels

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path);p.add_argument("--seed",type=int,default=42);p.add_argument("--days",type=int,default=120)
    a=p.parse_args();r,l=write_dataset(a.output,a.seed,a.days);print(VERSION,len(r),"transactions;",sum(x["label"] for x in l),"injected candidates")
