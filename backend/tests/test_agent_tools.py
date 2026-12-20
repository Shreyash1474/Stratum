import io
import unittest
from uuid import uuid4
from unittest.mock import patch
from openpyxl import Workbook
from pydantic import ValidationError
from app.tool_schemas import AggregateArgs,ToolCall
from app.spreadsheet_tools import read_cells,aggregate,InvalidCells
from app.tool_registry import validate_call,ToolError,REGISTRY

class ToolTests(unittest.TestCase):
    def args(self,**override):
        return AggregateArgs(**{"document_id":uuid4(),"start_row":2,"end_row":4,
            "start_column":2,"end_column":2,"operation":"sum",**override})
    def test_exact_decimal_and_formula_rejection(self):
        data=b"Name,Amount\nA,0.1\nB,0.2\nC,0.3\n"
        cells=read_cells(data,"csv",self.args())
        self.assertEqual(aggregate(cells,"sum")["value"],"0.6")
        self.assertEqual(aggregate(cells,"mean")["value"],"0.2")
        with self.assertRaises(InvalidCells):
            aggregate(read_cells(b"Name,Amount\nA,10\nB,=1+1\nC,20\n","csv",self.args()),"sum")
    def test_xlsx_and_blank(self):
        book=Workbook();book.active.title="Finance"
        for row in [("Name","Amount"),("A",10),("B",None),("C",20)]:book.active.append(row)
        data=io.BytesIO();book.save(data)
        result=aggregate(read_cells(data.getvalue(),"xlsx",self.args(sheet="Finance")),"sum")
        self.assertEqual(result["value"],"30")
        self.assertEqual(result["blank_count"],1)
        self.assertEqual(result["numeric_count"],2)
        with self.assertRaises(InvalidCells):read_cells(data.getvalue(),"xlsx",self.args())
    def test_schema_and_allowlist(self):
        for call in [ToolCall(name="shell",arguments={}),ToolCall(name="document_metadata",arguments={"document_id":str(uuid4()),"tenant_id":str(uuid4())})]:
            with self.assertRaises(ToolError):validate_call(call)
        with self.assertRaises(ValidationError):self.args(end_row=4000,end_column=150)
        self.assertTrue(all(s.side_effect=="none" for s in REGISTRY.values()))
    def test_invalid_range_and_numeric_type(self):
        with self.assertRaises(InvalidCells):read_cells(b"A,B\nC,1\n","csv",self.args())
        with self.assertRaises(InvalidCells):
            aggregate(read_cells(b"A,B\nC,1\nD,NaN\nE,2\n","csv",self.args()),"sum")

if __name__=="__main__":unittest.main()
