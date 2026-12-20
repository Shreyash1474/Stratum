import unittest
from uuid import uuid4
from app.contract_intelligence import AnalysisRequest, extract, compare, model_selections
from pydantic import ValidationError

def doc(content):
    return extract({"id":uuid4(),"filename":"agreement.txt","version":1,"sha256":"a"*64},[{"locator":"Text block 1","content":content}])[0]

class ClauseTests(unittest.TestCase):
    def test_heading_source_and_missing(self):
        d=doc("Contract title: Example\nContract ID: CON-01\n2. Payment terms: Net 30\nAudit rights:\nAnnual audit required.\nNotice period: 30 days")
        self.assertEqual(d["fields"]["payment"][0]["value"],"Net 30")
        self.assertEqual(d["fields"]["audit"][0]["quote"],"Audit rights:\nAnnual audit required.")
        self.assertEqual(d["fields"]["audit"][0]["source"]["locator"],"Text block 1")
        self.assertEqual(d["fields"]["indemnification"],[])
        self.assertEqual(d["fields"]["identifier"][0]["value"],"CON-01")
    def test_comparison_and_policy(self):
        p=doc("Audit rights: Annual audit required.\nSecurity requirements: Encryption required.\nPayment terms: Net 30")
        c=doc("Audit rights: Annual audit required.\nPayment terms: Net 60")
        rows={x["field"]:x for x in compare([p,c],"policy")}
        self.assertEqual(rows["audit"]["status"],"evidence_supports_requirement")
        self.assertEqual(rows["security"]["status"],"requirement_not_found")
        self.assertEqual(rows["payment"]["status"],"human_review_required")
        rows={x["field"]:x for x in compare([p,c],"contract")}
        self.assertEqual(rows["payment"]["status"],"different_wording_review")
    def test_model_ids_not_quotes(self):
        self.assertEqual(model_selections('{"selections":[{"id":"1","field":"audit"}]}',{"1":None}),[("1","audit")])
        for bad in ['{"selections":[{"id":"2","field":"audit"}]}','{"selections":[{"id":"1","field":"audit","quote":"fabricated"}]}','{"selections":[{"id":"1","field":"bogus"}]}']:
            with self.assertRaises(ValueError):model_selections(bad,{"1":None})
    def test_request_bounds(self):
        x=uuid4()
        with self.assertRaises(ValidationError):AnalysisRequest(mode="policy",document_ids=[x])
        with self.assertRaises(ValidationError):AnalysisRequest(mode="contract",document_ids=[x,x])
        with self.assertRaises(ValidationError):AnalysisRequest(mode="contract",document_ids=[x],allow_external=True)
