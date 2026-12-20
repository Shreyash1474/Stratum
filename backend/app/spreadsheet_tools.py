"""Original-cell arithmetic (not lossy extracted text). Never evaluates formulas."""
import csv
import io
import re
from decimal import Decimal, localcontext, InvalidOperation
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from app.tool_schemas import Cell

DECIMAL=re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")

class InvalidCells(ValueError):
    pass

def number(value):
    if len(value)>80 or not DECIMAL.fullmatch(value):
        raise InvalidCells("non_numeric_cell")
    try:
        d=Decimal(value)
    except InvalidOperation:
        raise InvalidCells("non_numeric_cell") from None
    if not d.is_finite() or abs(d.adjusted())>30 or len(d.as_tuple().digits)>30:
        raise InvalidCells("numeric_range_exceeded")
    return d

def cell(row,col,value,kind=None):
    address=f"{get_column_letter(col)}{row}"
    if value is None or value=="":
        return Cell(address=address,value=None,kind="blank")
    s=str(value)
    if len(s)>2000:
        raise InvalidCells("cell_too_large")
    if kind is None:
        if isinstance(value,bool):kind="boolean"
        elif isinstance(value,(int,float,Decimal)):kind="number"
        elif isinstance(value,str):
            kind="formula" if value.startswith("=") else "text"
        else:kind="other"
    return Cell(address=address,value=s,kind=kind)

def read_cells(data,fmt,args):
    """Sheet and rectangular bounds are explicit. Missing rows are not silently counted."""
    out=[]
    if fmt=="csv":
        if args.sheet is not None:raise InvalidCells("csv_has_no_sheet")
        rows=csv.reader(io.StringIO(data.decode("utf-8-sig")))
        for i,row in enumerate(rows,1):
            if i<args.start_row:continue
            if i>args.end_row:break
            for j in range(args.start_column,args.end_column+1):
                v=row[j-1] if j<=len(row) else None
                kind=None
                if v is not None and v!="" and DECIMAL.fullmatch(v):kind="number"
                out.append(cell(i,j,v,kind))
    elif fmt=="xlsx":
        # Formula strings (including external links) are never evaluated or fetched.
        book=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            if args.sheet is None or args.sheet not in book.sheetnames:
                raise InvalidCells("explicit_sheet_required")
            sheet=book[args.sheet]
            if not sheet.max_row or not sheet.max_column or sheet.max_row>4000 or sheet.max_column>150:
                raise InvalidCells("worksheet_bounds_unknown_or_exceeded")
            if args.end_row>sheet.max_row or args.end_column>sheet.max_column:
                raise InvalidCells("range_outside_sheet")
            for i,row in enumerate(sheet.iter_rows(min_row=args.start_row,max_row=args.end_row,
                    min_col=args.start_column,max_col=args.end_column),args.start_row):
                for j,c in enumerate(row,args.start_column):
                    kind="formula" if c.data_type=="f" else "other" if c.data_type=="e" else None
                    out.append(cell(i,j,c.value,kind))
        finally:book.close()
    else:raise InvalidCells("spreadsheet_required")
    expected=(args.end_row-args.start_row+1)*(args.end_column-args.start_column+1)
    if len(out)!=expected:raise InvalidCells("range_outside_sheet")
    return out

def aggregate(cells,operation):
    numeric=[];blank=0
    for c in cells:
        if c.kind=="blank":
            blank+=1;continue
        if c.kind!="number" or c.value is None:raise InvalidCells("range_contains_non_numeric_or_formula")
        numeric.append((c,number(c.value)))
    if not numeric:raise InvalidCells("no_numeric_cells")
    with localcontext() as ctx:
        ctx.prec=100
        nums=[n for _,n in numeric]
        if operation=="sum":value=sum(nums)
        elif operation=="mean":value=sum(nums)/len(nums)
        elif operation=="min":value=min(nums)
        elif operation=="max":value=max(nums)
        elif operation=="count":value=Decimal(len(nums))
        else:raise InvalidCells("unknown_operation")
        return {"operation":operation,"value":format(value,"f"),"numeric_count":len(nums),"blank_count":blank,
                "numeric_cells":[c for c,_ in numeric]}
