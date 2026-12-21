"""Source-faithful local NER and conservative enterprise rules."""
from decimal import Decimal
from datetime import date
from functools import lru_cache
import re
import unicodedata

MODEL = "en_core_web_sm:3.8.0"
RULES = "stratum-enterprise-ner:1"
MAX_CHARS = 120000
MAX_SECTION_CHARS = 12000
MAX_SECTIONS = 800
MAX_ENTITIES = 3000
GENERAL = {"PERSON":"person","ORG":"organization","GPE":"location","LOC":"location","FAC":"location",
           "DATE":"date","MONEY":"money","PERCENT":"percentage"}
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
DATE = r"\d{4}-\d{2}-\d{2}"
ID = r"(?=[A-Z0-9/-]*\d)[A-Z0-9]+(?:[-/][A-Z0-9]+)*"
PATTERNS = [
    ("contract_id", rf"\b(?:CON|CTR|CONTRACT)-{ID}\b"),
    ("invoice_id", rf"\b(?:INV|INVOICE)-{ID}\b"),
    ("purchase_order_id", rf"\b(?:PO|PURCHASE-ORDER)-{ID}\b"),
    ("policy_id", rf"\b(?:POL|POLICY)-{ID}\b"),
    ("supplier_id", rf"\b(?:SUP|SUPPLIER|VENDOR)-{ID}\b"),
    ("contract_effective_date", rf"\b(?:contract\s+)?effective\s+date\s*[:=]?\s*(?P<value>{DATE})\b"),
    ("contract_expiration_date", rf"\b(?:contract\s+)?(?:expiration|expiry)\s+date\s*[:=]?\s*(?P<value>{DATE})\b"),
    ("fiscal_quarter", r"\b(?:FY\s*)?\d{4}[- ]Q[1-4]\b|\bQ[1-4](?:\s+FY\s*\d{4}|\s+\d{4})?\b"),
    ("currency_amount", rf"(?<!\w)(?:INR|USD|EUR|GBP|JPY|CAD|AUD|₹|€|£|\$)\s*{NUMBER}(?!\d|[.,]\d)|\b{NUMBER}\s*(?:INR|USD|EUR|GBP|JPY|CAD|AUD)\b"),
    ("percentage", rf"(?<![\w.,]){NUMBER}\s*%(?!\w)"),
    ("email", r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}(?![\w-]|\.[A-Z0-9])"),
]
COMPILED = [(k,re.compile(p,re.IGNORECASE)) for k,p in PATTERNS]
TYPES = tuple(sorted(set(GENERAL.values()) | {k for k,_ in PATTERNS}))

@lru_cache(maxsize=1)
def pipeline():
    import spacy
    nlp=spacy.load("en_core_web_sm",exclude=["tagger","parser","attribute_ruler","lemmatizer","senter"])
    if nlp.meta.get("version")!="3.8.0" or "ner" not in nlp.pipe_names:
        raise RuntimeError("Unexpected NER model")
    return nlp

def normalize(kind, value):
    clean=" ".join(unicodedata.normalize("NFKC",value).split())
    if kind.endswith("_id"):return clean.upper()
    if kind=="email":
        local,domain=clean.rsplit("@",1);return local+"@"+domain.lower()
    if kind=="fiscal_quarter":
        q=re.search(r"Q[1-4]",clean.upper()).group()
        year=re.search(r"\d{4}",clean)
        return (year.group()+"-" if year else "")+q
    if kind in {"contract_effective_date","contract_expiration_date"}:
        return date.fromisoformat(clean).isoformat()
    if kind in {"currency_amount","percentage"}:
        if kind=="percentage":return format(Decimal(clean.replace("%","").strip().replace(",","")),"f")+"%"
        unit=re.search(r"INR|USD|EUR|GBP|JPY|CAD|AUD|₹|€|£|\$",clean,re.I).group().upper()
        unit={"₹":"INR","€":"EUR","£":"GBP"}.get(unit,unit)
        amount=Decimal(re.search(NUMBER,clean).group().replace(",",""))
        return unit+" "+format(amount,"f")
    # No fuzzy name merging or guessed date/currency semantics.
    return clean

def rules(source):
    found=[]
    for kind,pattern in COMPILED:
        for m in pattern.finditer(source):
            start,end=m.span("value") if "value" in pattern.groupindex else m.span()
            value=source[start:end]
            try: norm=normalize(kind,value)
            except (ValueError,ArithmeticError):continue
            if any(start<e["end_offset"] and end>e["start_offset"] for e in found):continue
            found.append(dict(entity_type=kind,original_text=value,normalized_value=norm,start_offset=start,end_offset=end,
                              extraction_method="rule",model_identifier=RULES))
    return sorted(found,key=lambda e:e["start_offset"])

def extract(source, doc):
    found=rules(source)
    for ent in doc.ents:
        kind=GENERAL.get(ent.label_)
        if not kind or any(ent.start_char<e["end_offset"] and ent.end_char>e["start_offset"] for e in found):continue
        value=source[ent.start_char:ent.end_char]
        try:norm=normalize(kind,value)
        except (ValueError,ArithmeticError):norm=value
        found.append(dict(entity_type=kind,original_text=value,normalized_value=norm,start_offset=ent.start_char,
                          end_offset=ent.end_char,extraction_method="spacy",model_identifier=MODEL))
    return sorted(found,key=lambda e:(e["start_offset"],e["end_offset"],e["entity_type"]))

def extract_sections(sections):
    inputs=[];metadata=[];remaining=MAX_CHARS;truncated=False
    for i,row in enumerate(sections):
        if i>=MAX_SECTIONS or remaining<=0:
            truncated=True;break
        source=row["content"];part=source[:min(remaining,MAX_SECTION_CHARS)]
        if len(part)<len(source):
            truncated=True
            part=re.sub(r"\S+$","",part)
        remaining-=len(part);inputs.append(part);metadata.append(row)
    found=[]
    for source,row,doc in zip(inputs,metadata,pipeline().pipe(inputs,batch_size=8)):
        for entity in extract(source,doc):
            if len(found)>=MAX_ENTITIES:return found,True
            found.append(dict(entity,section_position=row["position"],locator=row["locator"]))
    return found,truncated
