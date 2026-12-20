"""Deterministic source-cell analytics; no evaluation of formulas or external links."""
import csv,io,re
from collections import Counter,defaultdict
from datetime import date,datetime
from decimal import Decimal,localcontext
from uuid import uuid4
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from app.spreadsheet_tools import number,InvalidCells
from app.analytics_schemas import (TableCell,ColumnInfo,TableResult,FinanceResult,InputValue,Point,ChartData,SheetInfo)

LIMITATIONS=["Explicit rectangular range only; coverage of the whole workbook is not assumed.",
             "Raw cell values and number formats are retained; Excel display rendering and formula recalculation are not performed.",
             "No currency conversion; semantic meaning of selected financial columns is user-specified."]
GROWTH={"percentage_change","quarter_over_quarter","year_over_year"}
PAIR={"gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"}
MONEY=PAIR|{"supplier_expenditure","department_expenditure","cost_distribution","quarter_over_quarter","year_over_year"}
RATIO={"gross_margin","operating_margin","expense_revenue_ratio","budget_variance_percent","cost_distribution"}|GROWTH

def fail(code):raise InvalidCells(code)

def normalized(value):
    return re.sub(r"[^a-z0-9]+","_",value.casefold()).strip("_")

def source_cell(i,j,value,fmt=None,kind=None):
    if value is None or value=="":kind="blank";raw=None
    else:
        raw=value.isoformat() if isinstance(value,(date,datetime)) else str(value)
        if len(raw)>2000:fail("cell_too_large")
        if kind is None:
            if isinstance(value,bool):kind="boolean"
            elif isinstance(value,(int,float,Decimal)):kind="number"
            elif isinstance(value,(date,datetime)):kind="date"
            elif raw.startswith("="):kind="formula"
            else:kind="text"
    return TableCell(address=f"{get_column_letter(j)}{i}",raw=raw,kind=kind,number_format=fmt)

def sheets(data,fmt):
    if fmt=="csv":
        rows=0;cols=0
        for row in csv.reader(io.StringIO(data.decode("utf-8-sig"))):
            rows+=1;cols=max(cols,len(row))
            if rows>4000 or cols>150:fail("worksheet_bounds_exceeded")
        return [SheetInfo(name="CSV",rows=rows,columns=cols)]
    book=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
    try:
        if len(book.worksheets)>50:fail("too_many_sheets")
        return [SheetInfo(name=s.title,rows=s.max_row or 0,columns=s.max_column or 0) for s in book.worksheets]
    finally:book.close()

def read_table(data,fmt,args):
    matrix=[]
    if fmt=="csv":
        if args.sheet is not None:fail("csv_has_no_sheet")
        for i,row in enumerate(csv.reader(io.StringIO(data.decode("utf-8-sig"))),1):
            if i<args.start_row:continue
            if i>args.end_row:break
            if len(row)>150:fail("worksheet_bounds_exceeded")
            cells=[]
            for j in range(args.start_column,args.end_column+1):
                v=row[j-1] if j<=len(row) else None
                kind=None
                if v:
                    try:number(v);kind="number"
                    except InvalidCells:pass
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):
                        try:date.fromisoformat(v);kind="date"
                        except ValueError:pass
                cells.append(source_cell(i,j,v,kind=kind))
            matrix.append(cells)
    elif fmt=="xlsx":
        book=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            if not args.sheet or args.sheet not in book.sheetnames:fail("explicit_sheet_required")
            sheet=book[args.sheet]
            if not sheet.max_row or not sheet.max_column or sheet.max_row>4000 or sheet.max_column>150:fail("worksheet_bounds_unknown_or_exceeded")
            if args.end_row>sheet.max_row or args.end_column>sheet.max_column:fail("range_outside_sheet")
            for i,row in enumerate(sheet.iter_rows(min_row=args.start_row,max_row=args.end_row,min_col=args.start_column,max_col=args.end_column),args.start_row):
                cells=[]
                for j,c in enumerate(row,args.start_column):
                    kind="formula" if c.data_type=="f" else "error" if c.data_type=="e" else None
                    cells.append(source_cell(i,j,c.value,getattr(c,"number_format",None),kind))
                matrix.append(cells)
        finally:book.close()
    else:fail("spreadsheet_required")
    if len(matrix)!=args.end_row-args.start_row+1:fail("range_outside_sheet")
    if len(matrix)<2:fail("table_requires_header_and_data")
    return matrix

def header(row):
    if any(c.kind!="text" or not c.raw for c in row):return None
    keys=[normalized(c.raw) for c in row]
    if any(not k or len(k)>80 for k in keys) or len(set(keys))!=len(keys):return None
    return keys

def table(matrix,start_row):
    names=header(matrix[0])
    if names is None:fail("invalid_or_duplicate_headers")
    mapped=[dict(zip(names,row)) for row in matrix[1:]]
    seen=set();duplicates=[]
    for i,row in enumerate(matrix[1:],start_row+1):
        signature=tuple((c.raw,c.kind,c.number_format) for c in row)
        if signature in seen:duplicates.append(i)
        seen.add(signature)
    return names,mapped,duplicates

def inspect(matrix,args,source):
    names,rows,duplicates=table(matrix,args.start_row)
    columns=[]
    for name,c in zip(names,matrix[0]):
        kinds=Counter(r[name].kind for r in rows)
        columns.append(ColumnInfo(name=name,original=c.raw,address=c.address,kinds=dict(kinds),missing=kinds.get("blank",0)))
    return TableResult(source=source,columns=columns,row_count=len(rows),duplicate_rows=duplicates,
        header_candidates=[args.start_row+i for i,row in enumerate(matrix[:5]) if header(row)],
        preview=matrix[:6],limitations=LIMITATIONS+["Header candidates are heuristic; first selected row is the explicit header."])

def field(row,key):
    c=row[key]
    if c.kind in ("blank","formula","error","boolean") or c.raw is None:fail("missing_or_invalid_dimension")
    return c.raw

def value(cell,unit):
    if cell.kind=="number" and cell.raw is not None:
        n=number(cell.raw)
        # Percent formatted XLSX cells store fractions; currency/number calculations
        # must never unknowingly consume a percentage field.
        percent="%" in (cell.number_format or "")
        if unit=="percent":
            if not percent:fail("ambiguous_percent_unit")
            return n*100
        if percent:fail("incompatible_unit")
        return n
    if unit=="percent" and cell.kind=="text" and cell.raw and cell.raw.endswith("%"):
        return number(cell.raw[:-1])
    fail("missing_formula_or_non_numeric_value")

def ratio(a,b):
    if b==0:fail("division_by_zero")
    if b<0:fail("negative_ratio_base")
    return a/b*100

def period_check(operation,previous,current):
    if not previous or not current or previous==current:fail("distinct_periods_required")
    if operation=="quarter_over_quarter":
        p=re.fullmatch(r"(\d{4})-Q([1-4])",previous);c=re.fullmatch(r"(\d{4})-Q([1-4])",current)
        if not p or not c or int(c[1])*4+int(c[2])-int(p[1])*4-int(p[2])!=1:fail("consecutive_quarters_required")
    elif operation=="year_over_year":
        p=re.fullmatch(r"(\d{4})(-Q[1-4])?",previous);c=re.fullmatch(r"(\d{4})(-Q[1-4])?",current)
        if not p or not c or p[2]!=c[2] or int(c[1])-int(p[1])!=1:fail("matching_year_over_year_period_required")

def compute(args,matrix,source):
    names,rows,duplicates=table(matrix,args.start_row)
    op=args.operation
    keys=[args.value_column,args.comparison_column,args.group_by,args.period_column,args.currency_column]+[f.column for f in args.filters]
    if any(k is not None and k not in names for k in keys):fail("unknown_column")
    if duplicates:fail("duplicate_rows_in_selected_table")
    if op in MONEY and args.unit!="money":fail("money_unit_required")
    if args.unit=="money" and not args.currency and not args.currency_column:fail("currency_required")
    if args.unit!="money" and (args.currency or args.currency_column):fail("currency_incompatible_with_unit")
    if op in PAIR:
        if not args.comparison_column or args.comparison_column==args.value_column:fail("distinct_comparison_column_required")
    elif args.comparison_column:fail("unexpected_comparison_column")
    if op in GROWTH:
        if not args.period_column or args.group_by:fail("explicit_period_column_no_group_required")
        period_check(op,args.previous_period,args.current_period)
    elif args.previous_period or args.current_period:fail("unexpected_period_pair")
    if op in {"supplier_expenditure","department_expenditure","cost_distribution"} and not args.group_by:fail("group_by_required")
    if args.group_by and args.group_by in {args.value_column,args.comparison_column,args.currency_column}:fail("invalid_group")
    if args.period_column and args.period_column in {args.value_column,args.comparison_column,args.currency_column}:fail("invalid_period_column")
    selected=[]
    for row in rows:
        if all(field(row,f.column) in f.values for f in args.filters):
            if op not in GROWTH or field(row,args.period_column) in {args.previous_period,args.current_period}:selected.append(row)
    if not selected:fail("no_matching_rows")
    cur=args.currency
    if args.currency_column:
        currencies={field(r,args.currency_column) for r in selected}
        if len(currencies)!=1:fail("mixed_currencies")
        actual=next(iter(currencies))
        if not re.fullmatch(r"[A-Z]{3}",actual) or (cur and cur!=actual):fail("invalid_or_mismatched_currency")
        cur=actual
    periods=sorted({field(r,args.period_column) for r in selected}) if args.period_column else []
    if op not in GROWTH and len(periods)>1 and args.group_by!=args.period_column:fail("mixed_reporting_periods")
    def input_for(row,key):
        c=row[key];v=value(c,args.unit)
        # Common currency display formats must agree with explicit currency.
        fmt=c.number_format or ""
        if args.unit=="money" and any(sym in fmt for sym in ("$","€","£","₹","¥")):
            symbols={"€":"EUR","£":"GBP","₹":"INR"}
            if any(sym in fmt and symbols[sym]!=cur for sym in symbols):fail("currency_format_mismatch")
        return InputValue(column=key,cell=c.address,raw=c.raw,value=str(v),number_format=c.number_format,
            period=field(row,args.period_column) if args.period_column else None,
            period_cell=row[args.period_column].address if args.period_column else None,
            currency_cell=row[args.currency_column].address if args.currency_column else None,
            group_cell=row[args.group_by].address if args.group_by else None)
    def nums(inputs):return [Decimal(x.value) for x in inputs]
    def total(inputs):return sum(nums(inputs),Decimal(0))
    def decimal_text(n):return format(n,"f")
    v=args.value_column;b=args.comparison_column
    if op in GROWTH:
        formula=f"(SUM({v} current) - SUM({v} previous)) / SUM({v} previous) × 100"
    elif op in {"gross_profit","operating_profit","budget_variance"}:formula=f"SUM({v}) - SUM({b})"
    elif op in {"gross_margin","operating_margin"}:formula=f"(SUM({v}) - SUM({b})) / SUM({v}) × 100"
    elif op=="expense_revenue_ratio":formula=f"SUM({b}) / SUM({v}) × 100"
    elif op=="budget_variance_percent":formula=f"(SUM({v}) - SUM({b})) / SUM({b}) × 100"
    elif op=="cost_distribution":formula=f"SUM({v} group) / SUM({v} all selected) × 100"
    else:formula=f"{('sum' if op.endswith('expenditure') else op).upper()}({v})"
    points=[];all_inputs=[]
    with localcontext() as ctx:
        ctx.prec=100
        if op in GROWTH:
            present=[input_for(r,v) for r in selected if field(r,args.period_column)==args.current_period]
            previous=[input_for(r,v) for r in selected if field(r,args.period_column)==args.previous_period]
            if not present or not previous:fail("missing_reporting_period")
            num=total(present)-total(previous);den=total(previous)
            if den<0:fail("negative_growth_base")
            points.append(Point(label=f"{args.previous_period} → {args.current_period}",value=decimal_text(ratio(num,den)),
                inputs=present,denominator_inputs=previous,numerator=decimal_text(num),denominator=decimal_text(den)))
        else:
            groups=defaultdict(list)
            for r in selected:groups[field(r,args.group_by) if args.group_by else "Total"].append(r)
            all_inputs=[input_for(r,v) for r in selected] if op=="cost_distribution" else []
            if any(Decimal(x.value)<0 for x in all_inputs):fail("negative_cost_distribution")
            for label,records in groups.items():
                inputs=[input_for(r,v) for r in records]
                values=nums(inputs);other=[];num=None;den=None
                a=total(inputs)
                if op in PAIR:
                    other=[input_for(r,b) for r in records];z=total(other)
                    if op in {"gross_profit","operating_profit","budget_variance"}:result=a-z
                    elif op in {"gross_margin","operating_margin"}:num=a-z;den=a;result=ratio(num,den)
                    elif op=="expense_revenue_ratio":num=z;den=a;result=ratio(num,den)
                    else:num=a-z;den=z;result=ratio(num,den)
                elif op=="cost_distribution":
                    num=a;den=total(all_inputs);result=ratio(num,den)
                elif op in {"sum","supplier_expenditure","department_expenditure"}:result=a
                elif op=="mean":result=a/len(values)
                elif op=="median":
                    ordered=sorted(values);mid=len(ordered)//2
                    result=ordered[mid] if len(ordered)%2 else (ordered[mid-1]+ordered[mid])/2
                elif op=="min":result=min(values)
                elif op=="max":result=max(values)
                elif op=="count":result=Decimal(len(values))
                else:fail("unknown_operation")
                points.append(Point(label=label,value=decimal_text(result),inputs=inputs+other,
                    numerator=decimal_text(num) if num is not None else None,denominator=decimal_text(den) if den is not None else None))
        count=len(points)
        points.sort(key=lambda p:p.label if args.sort=="label" else Decimal(p.value),reverse=args.sort=="descending")
        points=points[:args.limit]
    unit="percent" if op in RATIO else "count" if op=="count" else (cur if args.unit=="money" else args.unit)
    warnings=[]
    if len(selected)!=len(rows):warnings.append(f"{len(rows)-len(selected)} rows excluded by explicit filters or period selection.")
    if count>len(points):warnings.append(f"Showing {len(points)} of {count} groups; calculations use all selected rows.")
    if args.unit=="money" and not args.currency_column:warnings.append("Currency explicitly declared by caller, not independently verified from a currency column.")
    if not args.period_column:warnings.append("No reporting period column selected; period coverage is unverified.")
    return FinanceResult(source=source,calculation_id=uuid4(),operation=op,formula=formula,value_column=v,comparison_column=b,
        currency=cur,currency_origin="source_column" if args.currency_column else "user_declared" if cur else "not_applicable",
        unit=unit,reporting_periods=periods,selected_rows=len(selected),excluded_rows=len(rows)-len(selected),
        total_groups=count,results=points,shared_denominator_inputs=all_inputs,warnings=warnings,limitations=LIMITATIONS,
        chart=ChartData(title=op.replace("_"," ").title(),x_label=args.group_by or "Calculation",y_label=unit,unit=unit,
          points=[{"label":p.label,"value":p.value} for p in points],source=source))
