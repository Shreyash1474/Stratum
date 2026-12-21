"""Strict INR CSV contract and chronological, source-aware feature engineering."""
import csv,io,math,re
from collections import defaultdict,deque
from datetime import date
from decimal import Decimal,InvalidOperation
from statistics import median
from app.anomaly_data import COLUMNS

FEATURE_VERSION="stratum-ap-features-v1"
FEATURES=("log_amount","log_department_ratio","log_supplier_ratio","supplier_count_7d","supplier_gap_days",
          "log_supplier_spend_7d_ratio","log_department_spend_7d_ratio","duplicate_invoice","repeat_payment_7d",
          "log_budget_ratio","weekday")
MAX_ROWS=1800
WARMUP=30
class InputError(ValueError):pass

def money(value):
    if not re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?",value):raise InputError("invalid_amount")
    try:n=Decimal(value)
    except InvalidOperation:raise InputError("invalid_amount") from None
    if not 0<n<=Decimal("1000000000"):raise InputError("invalid_amount")
    return n

def parse(data):
    # Same columns as training; labels/extra fields cannot enter inference.
    try:
        reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig"),newline=""),strict=True)
        if tuple(reader.fieldnames or ())!=COLUMNS or reader.line_num!=1:raise InputError("exact_transaction_schema_required")
        rows=[]
        for r in reader:
            if len(rows)>=MAX_ROWS:raise InputError("transaction_limit_exceeded")
            if reader.line_num!=len(rows)+2:raise InputError("one_physical_csv_line_per_transaction_required")
            if None in r or any(not isinstance(v,str) or not v or len(v)>120 or v!=v.strip() or any(ord(c)<32 for c in v) or v.startswith(("=","+","-","@")) for v in r.values()):
                raise InputError("invalid_transaction_cells")
            rows.append(r)
    except (UnicodeError,csv.Error):raise InputError("invalid_csv") from None
    validate_rows(rows)
    return rows

def validate_rows(rows):
    if not WARMUP+1<=len(rows)<=MAX_ROWS:raise InputError("requires_31_to_1800_transactions")
    ids=set();last=None
    for r in rows:
        if set(r)!=set(COLUMNS):raise InputError("exact_transaction_schema_required")
        if r["currency"]!="INR":raise InputError("only_inr_supported")
        if r["transaction_id"] in ids:raise InputError("duplicate_transaction_id")
        ids.add(r["transaction_id"])
        try:d=date.fromisoformat(r["transaction_date"])
        except ValueError:raise InputError("invalid_date") from None
        if str(d)!=r["transaction_date"] or r["reporting_period"]!=d.strftime("%Y-%m"):raise InputError("invalid_reporting_period")
        if last and d<last:raise InputError("chronological_order_required")
        last=d;money(r["amount"]);money(r["budget_amount"])

def features(rows):
    validate_rows(rows)
    all_amt=[];dept_amt=defaultdict(list);supp_amt=defaultdict(list)
    supp_recent=defaultdict(deque);dept_recent=defaultdict(deque);prev_supp={};invoices=set()
    results=[]
    for i,row in enumerate(rows):
        day=date.fromisoformat(row["transaction_date"]).toordinal();dept=row["department"];supplier=row["supplier"]
        amount=float(money(row["amount"]));budget=float(money(row["budget_amount"]))
        dh,sh=dept_amt[dept],supp_amt[supplier]
        global_med=median(all_amt) if all_amt else amount
        dm=median(dh) if len(dh)>=5 else global_med
        sm=median(sh) if len(sh)>=5 else dm
        sr,dr=supp_recent[supplier],dept_recent[dept]
        for q in (sr,dr):
            while q and q[0][0]<day-6:q.popleft()
        repeat=any(a==amount for _,a in sr);duplicate=(supplier,row["invoice_id"]) in invoices
        supplier_basis="supplier" if len(sh)>=5 else "department" if len(dh)>=5 else "global"
        dept_basis="department" if len(dh)>=5 else "global"
        sf=sum(a for _,a in sr);df=sum(a for _,a in dr)
        gap=min(90,day-prev_supp[supplier]) if supplier in prev_supp else 90
        vector=[math.log1p(amount),math.log(amount/dm),math.log(amount/sm),len(sr),gap,
                math.log1p(sf/sm),math.log1p(df/dm),int(duplicate),int(repeat),math.log(amount/budget),date.fromordinal(day).weekday()]
        rules=[]
        if duplicate:rules.append("invoice_seen_for_supplier")
        if repeat:rules.append("identical_supplier_payment_within_7_days")
        if amount>=3*sm and len(sh)>=5:rules.append("amount_at_least_3x_supplier_median")
        if amount>=3*dm and len(dh)>=5:rules.append("amount_at_least_3x_department_median")
        if amount>=1.5*budget:rules.append("amount_at_least_50_percent_above_declared_transaction_budget")
        if i>=WARMUP:
            results.append({"row":i+2,"transaction":row,"vector":vector,"rules":rules,
                            "baseline":{"supplier_median":sm,"supplier_history_count":len(sh),"supplier_reference":supplier_basis,
                                "department_median":dm,"department_history_count":len(dh),"department_reference":dept_basis,
                                "supplier_count_7d":len(sr),"supplier_spend_7d":sf,"department_spend_7d":df,
                                "supplier_gap_days":gap,"amount_budget_ratio":amount/budget}})
        # Strictly prior rows, even on the same date; CSV order is declared ledger sequence.
        all_amt.append(amount);dh.append(amount);sh.append(amount);sr.append((day,amount));dr.append((day,amount))
        prev_supp[supplier]=day;invoices.add((supplier,row["invoice_id"]))
    return results
