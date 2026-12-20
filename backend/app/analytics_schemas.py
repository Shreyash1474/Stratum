"""Typed business analysis; only explicit spreadsheet ranges and operations."""
from typing import Literal
from uuid import UUID
from pydantic import Field,model_validator
from app.tool_schemas import Strict,DocumentArgs,RangeArgs,Source

Operation=Literal["sum","mean","median","min","max","count","supplier_expenditure","department_expenditure",
    "cost_distribution","percentage_change","quarter_over_quarter","year_over_year","gross_profit",
    "gross_margin","operating_profit","operating_margin","expense_revenue_ratio","budget_variance","budget_variance_percent"]

class Filter(Strict):
    column:str=Field(min_length=1,max_length=80)
    operator:Literal["eq","in"]="eq"
    values:list[str]=Field(min_length=1,max_length=20)
    @model_validator(mode="after")
    def correct(self):
        if self.operator=="eq" and len(self.values)!=1:raise ValueError("eq_requires_one_value")
        if any(not v or len(v)>200 for v in self.values):raise ValueError("invalid_filter_value")
        return self

class FinanceArgs(RangeArgs):
    operation:Operation
    value_column:str=Field(min_length=1,max_length=80)
    comparison_column:str|None=Field(default=None,max_length=80)
    group_by:str|None=Field(default=None,max_length=80)
    period_column:str|None=Field(default=None,max_length=80)
    current_period:str|None=Field(default=None,max_length=40)
    previous_period:str|None=Field(default=None,max_length=40)
    currency_column:str|None=Field(default=None,max_length=80)
    currency:str|None=Field(default=None,pattern=r"^[A-Z]{3}$")
    unit:Literal["money","number","percent"]="number"
    filters:list[Filter]=Field(default_factory=list,max_length=5)
    sort:Literal["label","ascending","descending"]="label"
    limit:int=Field(default=30,ge=1,le=30)

class AnalyticsSource(Source):
    organization_id:UUID
    workbook:str
    sheet:str|None=None

class SheetInfo(Strict):
    name:str
    rows:int
    columns:int

class WorkbookResult(Strict):
    source:AnalyticsSource
    sheets:list[SheetInfo]

class TableCell(Strict):
    address:str
    raw:str|None
    kind:Literal["blank","number","text","formula","boolean","date","error"]
    number_format:str|None=None

class ColumnInfo(Strict):
    name:str
    original:str
    address:str
    kinds:dict[str,int]
    missing:int

class TableResult(Strict):
    source:AnalyticsSource
    columns:list[ColumnInfo]
    row_count:int
    duplicate_rows:list[int]
    header_candidates:list[int]
    preview:list[list[TableCell]]
    limitations:list[str]

class InputValue(Strict):
    column:str
    cell:str
    raw:str
    value:str
    number_format:str|None=None
    period:str|None=None
    period_cell:str|None=None
    currency_cell:str|None=None
    group_cell:str|None=None

class Point(Strict):
    label:str
    value:str
    inputs:list[InputValue]
    denominator_inputs:list[InputValue]=Field(default_factory=list)
    numerator:str|None=None
    denominator:str|None=None

class ChartData(Strict):
    title:str
    x_label:str
    y_label:str
    unit:str
    points:list[dict[str,str]]
    source:AnalyticsSource

class FinanceResult(Strict):
    source:AnalyticsSource
    calculation_id:UUID
    operation:Operation
    formula:str
    value_column:str
    comparison_column:str|None
    currency:str|None
    currency_origin:Literal["source_column","user_declared","not_applicable"]
    unit:str
    reporting_periods:list[str]
    selected_rows:int
    excluded_rows:int
    total_groups:int
    results:list[Point]
    shared_denominator_inputs:list[InputValue]=Field(default_factory=list)
    warnings:list[str]
    limitations:list[str]
    chart:ChartData
