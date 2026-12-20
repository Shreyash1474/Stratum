"""Strict, finite, read-only tool contracts; no model-controlled execution code."""
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")

class DocumentArgs(Strict):
    document_id:UUID

class SectionArgs(DocumentArgs):
    offset:int=Field(default=0,ge=0,le=4000)
    limit:int=Field(default=5,ge=1,le=10)

class SearchArgs(Strict):
    query:str=Field(min_length=1,max_length=1000)
    document_id:UUID|None=None
    top_k:int=Field(default=5,ge=1,le=10)

class RangeArgs(DocumentArgs):
    sheet:str|None=Field(default=None,min_length=1,max_length=31)
    start_row:int=Field(ge=1,le=4000)
    end_row:int=Field(ge=1,le=4000)
    start_column:int=Field(ge=1,le=150)
    end_column:int=Field(ge=1,le=150)

    @model_validator(mode="after")
    def bounds(self):
        if self.end_row<self.start_row or self.end_column<self.start_column:
            raise ValueError("reversed_range")
        if (self.end_row-self.start_row+1)*(self.end_column-self.start_column+1)>500:
            raise ValueError("range_exceeds_500_cells")
        return self

class AggregateArgs(RangeArgs):
    operation:Literal["sum","mean","min","max","count"]

class Source(Strict):
    document_id:UUID
    version:int=Field(ge=1)
    title:str
    locator:str
    sha256:str|None=None

class DocumentResult(Strict):
    source:Source
    department:str
    format:str
    status:str

class Section(Strict):
    source:Source
    content:str

class SectionsResult(Strict):
    sections:list[Section]
    has_more:bool

class SearchHit(Strict):
    source:Source
    vector_id:UUID
    score:float
    content:str

class SearchResult(Strict):
    hits:list[SearchHit]

class Cell(Strict):
    address:str
    value:str|None
    kind:Literal["number","text","blank","formula","boolean","other"]

class RangeResult(Strict):
    source:Source
    cells:list[Cell]
    cell_count:int

class AggregateResult(Strict):
    source:Source
    operation:Literal["sum","mean","min","max","count"]
    value:str
    numeric_count:int
    blank_count:int
    numeric_cells:list[Cell]

class ToolCall(Strict):
    name:str=Field(min_length=1,max_length=64,pattern=r"^[a-z_]+$")
    arguments:dict
