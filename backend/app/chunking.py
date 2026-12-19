"""Deterministic, provenance-preserving chunk representation.
Lexical counts are planning estimates, not model tokenizer counts.
The embedding stage must enforce the actual model token budget.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import math
import os
import re
from typing import Callable, Sequence
from uuid import UUID, uuid5

TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]",re.UNICODE)
TOKEN_METHOD = "unicode_lexical_v1"
STRATEGIES = {"fixed","recursive","structural","table","parent_child","semantic"}
MAX_CHUNKS=12000

@dataclass(frozen=True)
class Section:
    position: int
    locator: str
    content: str

@dataclass(frozen=True)
class Config:
    strategy: str="structural"
    max_tokens: int=256
    overlap: int=32
    semantic_threshold: float=0.55
    def __post_init__(self):
        if self.strategy not in STRATEGIES:
            raise ValueError("Unknown chunk strategy")
        if not 32<=self.max_tokens<=1024 or not 0<=self.overlap<self.max_tokens//2:
            raise ValueError("Invalid token size or overlap")
        if not 0<=self.semantic_threshold<=1:
            raise ValueError("Invalid semantic threshold")

def default_config()->Config:
    return Config(os.getenv("CHUNK_STRATEGY","structural"),
                  int(os.getenv("CHUNK_SIZE","256")),
                  int(os.getenv("CHUNK_OVERLAP","32")),float(os.getenv("CHUNK_SEMANTIC_THRESHOLD","0.55")))

def tokens(s: str)->int:
    return len(TOKEN_PATTERN.findall(s))

def digest(text: str)->str:
    return sha256(text.encode("utf-8")).hexdigest()

def spans(text: str,limit: int,overlap: int,recursive: bool)->list[tuple[int,int]]:
    """Split exact character spans using lexical token windows and a hard character bound."""
    matches=list(TOKEN_PATTERN.finditer(text))
    if not matches:
        return []
    cap=limit*12
    result=[]
    start=0
    while start<len(matches):
        first=matches[start].start()
        last=min(start+limit,len(matches))
        end=matches[last-1].end()
        if end-first>cap:
            # Cap oversized unbroken tokens explicitly; overlap cannot apply inside one token.
            if matches[start].end()-first>cap:
                result.extend((i,min(i+cap,matches[start].end())) for i in range(first,matches[start].end(),cap))
                start+=1
                continue
            while last>start+1 and matches[last-1].end()-first>cap:
                last-=1
            end=matches[last-1].end()
        if recursive and last<len(matches):
            floor=start+max(1,(last-start)*2//3)
            for candidate in range(last,floor,-1):
                gap=text[matches[candidate-1].end():matches[candidate].start()] if candidate<len(matches) else ""
                if "\n" in gap or matches[candidate-1].group() in (".","?","!",";"):
                    last=candidate
                    end=matches[last-1].end()
                    break
        result.append((first,end))
        if last==len(matches):
            break
        start=max(start+1,last-overlap)
    return result

def locator_metadata(locator: str)->dict:
    out={"locator":locator}
    m=re.fullmatch(r"Page (\d+)(?: \(OCR\))?",locator)
    if m:
        out.update(page=int(m[1]),ocr="OCR" in locator)
    m=re.fullmatch(r"CSV row (\d+)",locator)
    if m:
        out.update(row_start=int(m[1]),row_end=int(m[1]),table="csv")
    m=re.fullmatch(r"Table (\d+), row (\d+)",locator)
    if m:
        out.update(table="docx:"+m[1],row_start=int(m[2]),row_end=int(m[2]))
    m=re.fullmatch(r"(.+)!([A-Z]+)(\d+):([A-Z]+)(\d+)",locator)
    if m:
        out.update(sheet=m[1],table="sheet:"+m[1],row_start=int(m[3]),row_end=int(m[5]),
                   cell_range=f"{m[2]}{m[3]}:{m[4]}{m[5]}")
    m=re.fullmatch(r"Paragraph (\d+) / (.+)",locator)
    if m:
        out.update(paragraph=int(m[1]),paragraph_style=m[2])
    return out

def cosine(a,b):
    na=math.sqrt(sum(x*x for x in a));nb=math.sqrt(sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/(na*nb) if na and nb else 0.0

def semantic_spans(text:str,limit:int,overlap:int,threshold:float,embed:Callable):
    sentence_ranges=[(m.start(),m.end()) for m in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)|[^\n]+",text) if m.group().strip()]
    if len(sentence_ranges)<2:
        return spans(text,limit,overlap,True)
    # A long sentence is segmented before model inference to prevent oversized inputs.
    ranges=[]
    for start,end in sentence_ranges:
        ranges.extend((start+a,start+b) for a,b in spans(text[start:end],min(limit,128),0,True))
    if not ranges:return []
    vectors=embed([text[a:b] for a,b in ranges])
    if len(vectors)!=len(ranges):raise ValueError("Semantic embedding result count mismatch")
    grouped=[]
    start,end=ranges[0]
    for i,(a,b) in enumerate(ranges[1:],1):
        if cosine(vectors[i-1],vectors[i])<threshold or tokens(text[start:b])>limit or b-start>limit*12:
            grouped.append((start,end));start=a
        end=b
    grouped.append((start,end))
    # Semantic groups retain boundaries; overlap is not applied between unrelated topics.
    return grouped

def build_chunks(document_id: str, sections: Sequence[Section], config: Config, embed=None)->list[dict]:
    if config.strategy=="semantic" and embed is None:
        raise ValueError("Semantic chunking requires a configured embedding provider")
    namespace=UUID(str(document_id))
    chunks=[]
    counters={"parent":0,"child":0}
    headings=[]
    table_headers={}
    def emit(kind,section,begin,end,content,meta,parent=None,header=None):
        n=counters[kind];counters[kind]+=1
        h=digest(content)
        key=f"chunk-v1:{config.strategy}:{config.max_tokens}:{config.overlap}:{config.semantic_threshold}:{kind}:{section.position}:{begin}:{end}:{h}"
        identifier=str(uuid5(namespace,key))
        refs=[{**meta,"section_position":section.position,"start_char":begin,"end_char":end}]
        if header:
            refs.insert(0,{**locator_metadata(header.locator),"section_position":header.position,
                          "start_char":0,"end_char":len(header.content),"role":"first_row_context"})
        chunks.append({"id":identifier,"parent_id":parent,"kind":kind,"position":n,"strategy":config.strategy,
                       "content":content,"content_hash":h,"token_count":tokens(content),"char_count":len(content),
                       "token_count_method":TOKEN_METHOD,"provenance":{"sources":refs,"heading_path":list(headings)}})
        if len(chunks)>MAX_CHUNKS:raise ValueError("Chunk count limit exceeded")
        return identifier
    for section in sections:
        raw=section.content
        if not tokens(raw):continue
        meta=locator_metadata(section.locator)
        style=meta.get("paragraph_style","")
        heading=re.match(r"Heading (\d+)",style)
        markdown=re.match(r"^(#{1,6})\s+(.+)",raw)
        if heading or markdown:
            level=int(heading[1]) if heading else len(markdown[1])
            label=(raw if heading else markdown[2]).splitlines()[0][:300]
            headings=headings[:max(0,level-1)]
            headings.append(label)
        table=meta.get("table")
        if table and config.strategy in {"structural","table","parent_child"}:
            header=table_headers.get(table)
            if header is None and meta.get("row_start")==1:
                table_headers[table]=section
            content=raw if not header else header.content+"\n"+raw
            # Do not silently cut a record or lose its column labels.
            if tokens(content)>config.max_tokens or len(content)>config.max_tokens*12:
                raise ValueError(f"Table row exceeds chunk budget at {section.locator}")
            parent=None
            if config.strategy=="parent_child":
                parent=emit("parent",section,0,len(raw),content,meta,header=header)
            emit("child",section,0,len(raw),content,meta,parent,header)
            continue
        if config.strategy=="parent_child":
            for a,b in spans(raw,min(config.max_tokens*3,2048),0,True):
                parent=emit("parent",section,a,b,raw[a:b],meta)
                for x,y in spans(raw[a:b],config.max_tokens,config.overlap,True):
                    emit("child",section,a+x,a+y,raw[a+x:a+y],meta,parent)
        else:
            pieces=semantic_spans(raw,config.max_tokens,config.overlap,config.semantic_threshold,embed) if config.strategy=="semantic" else spans(raw,config.max_tokens,config.overlap,config.strategy!="fixed")
            for a,b in pieces:
                emit("child",section,a,b,raw[a:b],meta)
    if not chunks:raise ValueError("No indexable chunk content")
    return chunks
