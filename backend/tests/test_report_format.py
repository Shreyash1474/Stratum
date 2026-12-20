import csv,io,unittest
from app.report_format import markdown,numerical_csv,safe_cell

class ReportFormatTests(unittest.TestCase):
    def fixture(self):
        return {"report_id":"r","title":"Report <script>alert(1)</script>","analysis_execution_id":"a",
            "generated_at":"2026-12-20T00:00:00Z","request_description":"[click](https://example.org)",
            "executive_summary":"Exact output","findings":["-10 INR"],"citations":[{"title":"=cmd","version":1,
            "locator":"CSV!A1:C2","document_id":"doc","sha256":"aaa","quote":"<img src=x onerror=alert(1)>"}],
            "limitations":["Synthetic fixture"],"items_requiring_review":[],"model_identifiers":[],
            "numerical_calculations":{"calculation_id":"calc","formula":"SUM(cost)","reporting_periods":["Q3"],
            "unit":"INR","currency":"INR","source":{"title":"=cmd","version":1,"sheet":"CSV","locator":"A1:C2"},
            "results":[{"label":"  =1+1","value":"-10.25","inputs":[{"column":"cost","cell":"B2","value":"-10.25"}],"denominator_inputs":[]}],
            "shared_denominator_inputs":[]}}
    def test_markdown_literal_and_provenance(self):
        s=markdown(self.fixture())
        self.assertNotIn("<script>",s)
        self.assertNotIn("<img",s)
        self.assertNotIn("[click](",s)
        self.assertIn("B2",s)
        self.assertIn("SHA",s)
    def test_csv_safe_and_numeric_exact(self):
        row=next(csv.DictReader(io.StringIO(numerical_csv(self.fixture()))))
        self.assertEqual(row["label"],"'  =1+1")
        self.assertEqual(row["document"],"'=cmd")
        self.assertEqual(row["value"],"-10.25")
        self.assertEqual(row["input_cells"],"B2")
        for s in ["=1","+1","-1","@x","\tA","  =HYPERLINK(x)"]:self.assertTrue(safe_cell(s).startswith("'"))
    def test_no_csv_for_nonfinancial_or_invalid(self):
        r=self.fixture();r["numerical_calculations"]["results"][0]["value"]="=1"
        with self.assertRaises(ValueError):numerical_csv(r)
        r["numerical_calculations"]=None
        with self.assertRaises(ValueError):numerical_csv(r)
