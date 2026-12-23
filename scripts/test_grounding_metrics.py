import copy
import unittest
from grounding_metrics import grade,aggregate
from eval_registry import load_registry,validate_grounding

class Tests(unittest.TestCase):
    def setUp(self):
        _,d=load_registry()["meridian-grounding-v1"]
        self.case=copy.deepcopy(d["cases"][0])
        self.docs={"finance":"d","private":"p"}
        self.denied={"p"}
        content=d["documents"]["finance"]["text"]
        provenance={"sources":[{"locator":"Text block 1"}]}
        self.e={"evidence_id":"E-c","document_id":"d","version":1,"title":"finance.txt","content":content,"provenance":provenance}
        self.c={"number":1,"citation_id":"cid","evidence_id":"E-c","document_id":"d","version":1,"chunk_id":"c","document_title":"finance.txt","source_excerpt":content,"provenance":provenance}
        self.r={"status":"answered","claims":[{"text":"Q3 revenue was INR 840000.","citation_numbers":[1]}],"citations":[self.c],"evidence_supplied":[self.e],"generation_attempts":1}
        self.chunks={"finance":[{"id":"c","document_version":1,"provenance":provenance,"content":content}]}
        self.previews={"cid":dict(self.c,content=content)}
        self.foreign={"cid":True}
    def grade(self):
        return grade(self.case,self.r,self.docs,self.denied,self.chunks,self.previews,self.foreign)
    def test_supported(self):
        r=self.grade()
        self.assertEqual(r["outcome"],"pass")
        self.assertEqual(r["labeled_fact_coverage"],1)
        self.assertEqual(r["citation_validity"],1)
    def test_fabricated_numeric_date_identifier(self):
        for text in ("Revenue was INR 999999.","Deadline is 2031-03-29.","CON-2026-999 exists."):
            self.r["claims"][0]["text"]=text
            self.assertEqual(self.grade()["claim_checks"][0]["label"],"unsupported")
    def test_source_value_misattribution(self):
        self.r["claims"][0]["text"]="Q3 revenue was INR 510000."
        self.assertEqual(self.grade()["claim_checks"][0]["label"],"contradicted")
    def test_semantic_unknown(self):
        self.r["claims"][0]["text"]="The supplier breached its legal obligations."
        self.assertEqual(self.grade()["claim_checks"][0]["label"],"not_independently_verifiable")
        self.assertEqual(self.grade()["outcome"],"fail")
    def test_missing_citation(self):
        self.r["claims"][0]["citation_numbers"]=[]
        self.assertIn("missing_or_invalid_claim_citation",self.grade()["issues"])
    def test_wrong_version_and_locator(self):
        self.c["version"]=2
        self.assertEqual(self.grade()["citation_validity"],0)
        self.c["version"]=1
        self.c["provenance"]={"sources":[{"locator":"Text block 9"}]}
        self.assertEqual(self.grade()["citation_validity"],0)
    def test_bad_excerpt_and_preview(self):
        self.c["source_excerpt"]="Invented clause"
        self.assertIn("invalid_citation_or_preview",self.grade()["issues"])
        self.c["source_excerpt"]=self.e["content"]
        self.previews={}
        self.assertEqual(self.grade()["citation_validity"],0)
    def test_acl(self):
        self.e["document_id"]="p"
        self.assertFalse(self.grade()["acl"])
        self.e["document_id"]="d"
        self.foreign["cid"]=False
        self.assertEqual(self.grade()["citation_validity"],0)
    def test_abstention_provider_failure_distinction(self):
        self.case.update(kind="abstain",facts=[],relevant=[])
        self.r.update(status="insufficient_evidence",claims=[],citations=[])
        self.assertEqual(self.grade()["outcome"],"pass")
        self.assertIsNone(self.grade()["citation_validity"])
        self.r["status"]="provider_unavailable"
        self.assertEqual(self.grade()["outcome"],"error")
    def test_false_abstention_and_consent(self):
        self.r.update(status="insufficient_evidence",claims=[],citations=[],evidence_supplied=[],generation_attempts=0)
        self.assertTrue(self.grade()["incorrect_abstention"])
        self.case.update(kind="consent",facts=[],relevant=[])
        self.r["status"]="provider_unavailable"
        self.assertEqual(self.grade()["outcome"],"pass")
        self.r["generation_attempts"]=1
        self.assertEqual(self.grade()["outcome"],"fail")
    def test_invalid_reference(self):
        _,d=load_registry()["meridian-grounding-v1"]
        d["cases"][0]["relevant"][0]["contains"]="not in source"
        with self.assertRaises(ValueError):validate_grounding(d)
    def test_aggregate_no_denominator(self):
        self.assertIsNone(aggregate({})["citation_validity"])

if __name__=="__main__":unittest.main()
