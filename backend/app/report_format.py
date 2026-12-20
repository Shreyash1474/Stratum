"""Render only trusted structured report snapshots; no generated HTML or formulas."""
import csv
import html
import io
import re
from decimal import Decimal, InvalidOperation

def md_text(value):
    # Untrusted document strings must remain literal text, not link/HTML markup.
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~\-])",r"\\\1",html.escape(" ".join(str(value).split()),quote=False))

def markdown(report):
    m=md_text
    lines=["# "+m(report["title"]),"", "Report ID: "+m(report["report_id"]),
           "Analysis execution ID: "+m(report["analysis_execution_id"]),
           "Generated: "+m(report["generated_at"]), "",
           "## Request",m(report["request_description"]), "",
           "## Executive summary",m(report["executive_summary"]), "",
           "## Findings"]
    lines.extend("- "+m(x) for x in report["findings"])
    lines += ["","## Supporting evidence and citations"]
    for c in report["citations"]:
        lines.append("- "+m(c.get("title") or c.get("document_title"))+" · version "+m(c["version"])+" · "+m(c["locator"])+" · "+m(c["document_id"]))
        if c.get("sha256"):lines.append("  - SHA-256: "+m(c["sha256"]))
        if c.get("quote"):lines.append("  - Source excerpt: "+m(c["quote"]))
    calc=report.get("numerical_calculations")
    if calc:
        lines += ["","## Numerical calculations","Calculation ID: "+m(calc["calculation_id"]),
                  "Formula: "+m(calc["formula"]), "Periods: "+m(", ".join(calc["reporting_periods"])),
                  "Unit: "+m(calc["unit"])+" · Currency: "+m(calc["currency"] or "not applicable")]
        for p in calc["results"]:
            lines.append("- "+m(p["label"])+": "+m(p["value"]))
            for name in ("inputs","denominator_inputs"):
                for e in p[name]:
                    lines.append("  - "+m(name)+" · "+m(e["column"])+" · "+m(e["cell"])+" · "+m(e["value"]))
        for e in calc["shared_denominator_inputs"]:
            lines.append("- Shared denominator · "+m(e["cell"])+" · "+m(e["value"]))
    lines+=["","## Items requiring review"]
    lines.extend("- "+m(x) for x in report["items_requiring_review"])
    lines+=["","## Limitations"]
    lines.extend("- "+m(x) for x in report["limitations"])
    lines+=["","## Models",m(report["model_identifiers"] or "Deterministic calculation/extraction; no hosted model used.")]
    return "\n".join(lines)+"\n"

def safe_cell(value):
    s=str(value if value is not None else "")
    if s.lstrip()[:1] in ("=","+","-","@") or s[:1] in ("\t","\r","\n"):
        return "'"+s
    return s

def numerical_csv(report):
    c=report["numerical_calculations"]
    if not c:raise ValueError("not_numerical_report")
    out=io.StringIO(newline="")
    writer=csv.writer(out)
    writer.writerow(["calculation_id","label","value","unit","currency","reporting_periods","document","version","sheet","range","input_cells","denominator_cells","shared_denominator_cells"])
    src=c["source"]
    for point in c["results"]:
        value=point["value"]
        # Only the server-validated decimal result is allowed to be a bare number.
        try:
            if not Decimal(value).is_finite() or not re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?",value):
                raise ValueError("invalid_numeric_value")
        except InvalidOperation:raise ValueError("invalid_numeric_value") from None
        cells=lambda xs: ",".join(e["cell"] for e in xs)
        row=[c["calculation_id"],point["label"],value,c["unit"],c["currency"],", ".join(c["reporting_periods"]),
             src["title"],src["version"],src["sheet"],src["locator"],cells(point["inputs"]),cells(point["denominator_inputs"]),cells(c["shared_denominator_inputs"])]
        writer.writerow([v if i==2 else safe_cell(v) for i,v in enumerate(row)])
    return out.getvalue()
