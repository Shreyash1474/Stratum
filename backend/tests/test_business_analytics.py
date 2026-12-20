"""Deterministic financial truth and refusal on ambiguous source data."""
import io,unittest
from decimal import Decimal
from uuid import uuid4
from openpyxl import Workbook
from app.analytics_schemas import FinanceArgs,AnalyticsSource
from app.business_analytics import read_table,compute,inspect,sheets
from app.spreadsheet_tools import InvalidCells

DATA=b"Period,Department,Revenue,Cost,Budget,Currency\n2026-Q2,HR,100,60,70,INR\n2026-Q3,HR,120,72,80,INR\n2026-Q2,IT,200,140,150,INR\n2026-Q3,IT,240,168,170,INR\n"
class FinanceTests(unittest.TestCase):
    def source(self):
        return AnalyticsSource(document_id=uuid4(),organization_id=uuid4(),version=2,title="finance.csv",locator="CSV!A1:F5",workbook="finance.csv",sheet="CSV")
    def args(self,**kw):
        return FinanceArgs(**{"document_id":uuid4(),"start_row":1,"end_row":5,"start_column":1,"end_column":6,"operation":"sum",
            "value_column":"revenue","unit":"money","currency_column":"currency","period_column":"period",**kw})
    def calc(self,data=DATA,**kw):
        a=self.args(**kw)
        return compute(a,read_table(data,"csv",a),self.source())
    def test_financial_formulas(self):
        f=[{"column":"period","values":["2026-Q3"]}]
        cases={"sum":"360","mean":"180","median":"180","min":"120","max":"240","count":"2",
            "gross_profit":"120","gross_margin":"33.33333333333333333333333333","operating_profit":"120",
            "operating_margin":"33.33333333333333333333333333","expense_revenue_ratio":"66.66666666666666666666666667"}
        for op,expected in cases.items():
            out=self.calc(operation=op,filters=f,comparison_column="cost" if op in {"gross_profit","gross_margin","operating_profit","operating_margin","expense_revenue_ratio"} else None)
            self.assertAlmostEqual(Decimal(out.results[0].value),Decimal(expected),places=20)
            self.assertTrue(out.results[0].inputs[0].cell)
        out=self.calc(operation="budget_variance",value_column="cost",comparison_column="budget",filters=f)
        self.assertEqual(Decimal(out.results[0].value),Decimal(-10))
        self.assertEqual(Decimal(self.calc(operation="budget_variance_percent",value_column="cost",comparison_column="budget",filters=f).results[0].value),Decimal(-4))
    def test_growth_group_and_distribution(self):
        r=self.calc(operation="quarter_over_quarter",previous_period="2026-Q2",current_period="2026-Q3")
        self.assertEqual(Decimal(r.results[0].value),20)
        self.assertEqual({i.cell for i in r.results[0].inputs},{"C3","C5"})
        self.assertEqual({i.cell for i in r.results[0].denominator_inputs},{"C2","C4"})
        f=[{"column":"period","values":["2026-Q3"]}]
        r=self.calc(operation="department_expenditure",value_column="cost",group_by="department",filters=f)
        self.assertEqual({p.label:Decimal(p.value) for p in r.results},{"HR":Decimal(72),"IT":Decimal(168)})
        r=self.calc(operation="cost_distribution",value_column="cost",group_by="department",filters=f)
        self.assertEqual({p.label:Decimal(p.value) for p in r.results},{"HR":Decimal(30),"IT":Decimal(70)})
        self.assertEqual(len(r.shared_denominator_inputs),2)
    def test_reject_invalid_sources(self):
        f=[{"column":"period","values":["2026-Q3"]}]
        for data,kw in [(DATA.replace(b"240,168,170,INR",b"240,168,170,USD"),{"filters":f}),
                        (DATA.replace(b"240,168",b"=120+120,168"),{"filters":f}),
                        (DATA.replace(b"240,168",b",168"),{"filters":f}),
                        (DATA.replace(b"2026-Q3,IT,240,168,170,INR",b"2026-Q3,HR,120,72,80,INR"),{"filters":f}),
                        (DATA,{}),(DATA,{"operation":"quarter_over_quarter","previous_period":"2026-Q3","current_period":"2026-Q2"})]:
            with self.assertRaises(InvalidCells):self.calc(data,**kw)
    def test_xlsx_percent_date_and_inventory(self):
        wb=Workbook();ws=wb.active;ws.title="Rates"
        ws.append(["Period","Margin"]);ws.append(["2026-Q3",.25]);ws["B2"].number_format="0.0%";buf=io.BytesIO();wb.save(buf)
        a=self.args(sheet="Rates",end_row=2,end_column=2,unit="percent",currency_column=None,value_column="margin")
        data=buf.getvalue();matrix=read_table(data,"xlsx",a)
        self.assertEqual(sheets(data,"xlsx")[0].name,"Rates")
        self.assertEqual(inspect(matrix,a,self.source()).columns[1].kinds,{"number":1})
        self.assertEqual(Decimal(compute(a,matrix,self.source()).results[0].value),25)
