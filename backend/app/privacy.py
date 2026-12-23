"""Bounded, local, best-effort sensitive-data detection. No source values in errors."""
import json
import os
import re
from dataclasses import dataclass
from threading import Lock

from app.entities import MODEL, pipeline

VERSION = "stratum-privacy:2"
TYPES = ("email", "phone", "person", "government_id", "bank_account", "payment_card", "custom_id")
MAX_CHARS = 120_000
MAX_ITEMS = 800
MAX_TEXT_CHARS = 24_000
MAX_HITS = 3000
LOCK = Lock()
DEFAULT_LABELS = "employee id,medical record id"
EMAIL = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}(?![\w-]|\.[A-Z0-9])", re.I)
# Contextual patterns deliberately avoid treating dates, ordinary invoice IDs, or
# unlabelled business numbers as account/telephone/government identifiers.
RULES = [
    ("government_id", r"\b(?:aadhaar|aadhar|government (?:id|identifier)|national id|passport(?: number)?|ssn|social security(?: number)?|pan(?: number)?)(?:\s*[:=]\s*|\s+)(?P<value>[A-Z0-9][A-Z0-9-]{3,24})\b"),
    ("government_id", r"\b(?:aadhaar|aadhar)\s*[:=]?\s*(?P<value>\d{4}[ -]?\d{4}[ -]?\d{4})\b"),
    ("government_id", r"(?<![\w-])(?P<value>\d{3}-\d{2}-\d{4})(?![\w-])"),
    ("government_id", r"(?<!\w)(?P<value>[A-Z]{5}\d{4}[A-Z])(?!\w)"),
    ("bank_account", r"\b(?:bank\s+account(?:\s+(?:number|no\.?))?|account\s+(?:number|no\.?))\s*[:=]?\s*(?P<value>\d(?:[ -]?\d){5,33})(?!\d)"),
    ("bank_account", r"\b(?:IBAN)\s*[:=]?\s*(?P<value>[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30})(?![A-Z0-9])"),
    ("phone", r"\b(?:phone|telephone|mobile|tel|contact number)\s*[:=]?\s*(?P<value>\+?\d(?:[ ().-]?\d){6,14})(?!\d)"),
    ("phone", r"(?<![\w+])(?P<value>\+\d{1,3}[ -]?(?:\d[ ().-]?){6,13}\d)(?!\d)"),
    ("payment_card", r"(?<![\w-])(?P<value>\d(?:[ -]?\d){12,18})(?![\w-]|[ -]?\d)")
]
RULES = [(k,re.compile(p,re.I)) for k,p in RULES]

class PrivacyError(RuntimeError):
    pass

@dataclass(frozen=True,order=True)
class Hit:
    start: int
    end: int
    kind: str
    method: str = "rule"

def custom_labels():
    labels=tuple(x.strip().lower() for x in os.getenv("PII_CUSTOM_LABELS",DEFAULT_LABELS).split(",") if x.strip())
    if len(labels)>12 or any(not re.fullmatch(r"[a-z][a-z0-9 _-]{1,39}",x) for x in labels):
        raise PrivacyError("privacy_configuration_invalid")
    return labels

def luhn(value):
    digits=[int(c) for c in value if c.isascii() and c.isdigit()]
    if not 13<=len(digits)<=19 or len(set(digits))==1:
        return False
    return sum((n*2-9 if n>=5 else n*2) if i%2 else n for i,n in enumerate(reversed(digits)))%10==0

def rule_hits(source, kinds=TYPES):
    hits=[]
    if "email" in kinds:
        hits.extend(Hit(*m.span(),"email") for m in EMAIL.finditer(source))
    for kind,pattern in RULES:
        if kind not in kinds:continue
        for m in pattern.finditer(source):
            a,b=m.span("value")
            if kind=="payment_card" and not luhn(source[a:b]):continue
            if kind=="government_id" and not any(c.isdigit() for c in source[a:b]):continue
            hits.append(Hit(a,b,kind))
    if "custom_id" in kinds:
        for label in custom_labels():
            pattern=r"(?<!\w)"+re.escape(label)+r"\s*[:=]\s*(?P<value>[A-Z0-9][A-Z0-9_/-]{2,63})(?![\w/-])"
            hits.extend(Hit(*m.span("value"),"custom_id") for m in re.finditer(pattern,source,re.I))
    # Keep the longest same-type span; preserve different-type overlaps.
    if len(hits)>MAX_HITS:raise PrivacyError("privacy_scope_exceeds_limit")
    kept=[];end_by_type={}
    for h in sorted(set(hits),key=lambda v:(v.kind,v.start,-v.end)):
        if h.end>end_by_type.get(h.kind,-1):
            kept.append(h);end_by_type[h.kind]=h.end
    return sorted(kept)

def detect_many(sources, kinds=TYPES):
    if not kinds or not set(kinds)<=set(TYPES):
        raise PrivacyError("privacy_types_invalid")
    if len(sources)>MAX_ITEMS or sum(map(len,sources))>MAX_CHARS or any(len(s)>MAX_TEXT_CHARS for s in sources):
        raise PrivacyError("privacy_scope_exceeds_limit")
    if not LOCK.acquire(blocking=False):
        raise PrivacyError("privacy_busy")
    try:
        results=[rule_hits(s,kinds) for s in sources]
        if "person" in kinds:
            # Real local NER, serialized to bound memory and avoid shared-pipeline races.
            for hits,doc in zip(results,pipeline().pipe(sources,batch_size=2)):
                hits.extend(Hit(e.start_char,e.end_char,"person","spacy") for e in doc.ents if e.label_=="PERSON")
                hits.sort()
        if sum(map(len,results))>MAX_HITS:raise PrivacyError("privacy_scope_exceeds_limit")
        return results
    except PrivacyError:raise
    except Exception:raise PrivacyError("privacy_detector_unavailable") from None
    finally:LOCK.release()

def redact(source,hits):
    # Union all intersecting spans, rather than discarding a partially overlapping hit.
    merged=[]
    for h in sorted(hits):
        if merged and h.start<merged[-1][1]:
            a,b,kinds=merged[-1];merged[-1]=(a,max(b,h.end),kinds|{h.kind})
        else:merged.append((h.start,h.end,{h.kind}))
    pieces=[];cursor=0
    for a,b,kinds in merged:
        pieces.extend((source[cursor:a],"[REDACTED:"+ "+".join(sorted(kinds))+"]"));cursor=b
    pieces.append(source[cursor:])
    return "".join(pieces)

def strings(value):
    if isinstance(value,str):
        yield value
    elif isinstance(value,dict):
        for k,v in value.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(value,list):
        for v in value:yield from strings(v)
    elif isinstance(value,(int,float)) and not isinstance(value,bool):
        yield str(value)

def excerpt_ner_parts(decoded, schema):
    """Omit only server-issued source-ID scalar values from PERSON inference.

    Called only by the internal excerpt generation path. All values, including
    these IDs, still pass structural PII rules. No user input can set this flag.
    Verify exact structure; malformed internal payloads fail closed.
    """
    if not isinstance(decoded,dict) or set(decoded)!={"question","authorized_excerpts"} or not isinstance(decoded["question"],str):
        raise PrivacyError("privacy_payload_invalid")
    excerpts=decoded["authorized_excerpts"]
    if not isinstance(excerpts,list) or not excerpts:
        raise PrivacyError("privacy_payload_invalid")
    ids=[]
    parts=["question",decoded["question"],"authorized_excerpts"]
    for i,entry in enumerate(excerpts,1):
        if (not isinstance(entry,dict) or set(entry)!={"source_id","title","version","content"}
                or entry["source_id"]!=f"S{i}" or not isinstance(entry["title"],str)
                or type(entry["version"]) is not int or not isinstance(entry["content"],str)):
            raise PrivacyError("privacy_payload_invalid")
        ids.append(entry["source_id"])
        for k,v in entry.items():
            parts.append(k)
            if k!="source_id":parts.extend(strings(v))
    try:
        enum=schema["properties"]["claims"]["items"]["properties"]["references"]["items"]["enum"]
    except (KeyError,TypeError):raise PrivacyError("privacy_payload_invalid") from None
    if enum!=ids:raise PrivacyError("privacy_payload_invalid")
    return parts

# Exact fiscal-quarter abbreviation immediately followed by a financial metric.
# Do not suppress PERSON spans containing a name, or isolated aliases like Q3.
FINANCIAL_QUARTER_FOLLOW=re.compile(r"\s+(?:(?:service|operating|net|gross|total)\s+)?(?:revenue|expenses?|profit|loss|income|sales|earnings|turnover|margin)\b",re.I)

def fiscal_quarter_false_positive(source,hit):
    return (hit.kind=="person" and hit.method=="spacy"
            and re.fullmatch(r"Q[1-4]",source[hit.start:hit.end]) is not None
            and (hit.start==0 or not source[hit.start-1].isalnum())
            and FINANCIAL_QUARTER_FOLLOW.match(source,hit.end) is not None)

def outbound_check(system,prompt,schema,*,server_excerpt_ids=False):
    """Block rather than silently rewrite the source grounding contract.

    Inspect decoded JSON strings (not just escaped serialization). All supported
    types are mandatory for hosted inference; preview type choices cannot bypass it.
    """
    try:
        try:decoded=json.loads(prompt)
        except ValueError:decoded=prompt
        parts=list(strings(decoded))
        static=[system,*strings(schema)]
        if len(parts)+len(static)>MAX_ITEMS or sum(map(len,parts+static))>MAX_CHARS:
            raise PrivacyError("privacy_scope_exceeds_limit")
        # System and schema are server-owned at all current call sites; apply
        # structural rules there as defense in depth. NER scans user/evidence values.
        if any(rule_hits(s) for s in static+parts):
            raise PrivacyError("privacy_sensitive_data_detected")
        ner_parts=excerpt_ner_parts(decoded,schema) if server_excerpt_ids else parts
        for source,hits in zip(ner_parts,detect_many(ner_parts)):
            if any(not fiscal_quarter_false_positive(source,h) for h in hits):
                raise PrivacyError("privacy_sensitive_data_detected")
    except PrivacyError:raise
    except Exception:raise PrivacyError("privacy_detector_unavailable") from None
