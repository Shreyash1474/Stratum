import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from app.semantic_judge import CATEGORIES,payload_for,validate_output,validate_for_variant,schema_for_variant,ABS_CATEGORIES
from eval_registry import load_registry
from judge_metrics import compare,kappa,summary
from prompt_catalog import build
from semantic_recovery import verify_rows, PROFILES

class JudgeTests(unittest.TestCase):
    def setUp(self):
        _,self.data=load_registry()["meridian-grounding-v1"]
        self.case=self.data["cases"][0]
        content=self.data["documents"]["finance"]["text"]
        e=dict(evidence_id="E",document_id="d",title="finance.txt",version=1,content=content,provenance={"sources":[]})
        c=dict(evidence_id="E",document_id="d",version=1,provenance=e["provenance"],number=1,source_excerpt=content)
        self.row=dict(outcome="pass",acl=True,issues=[],status="answered",response=dict(provider="groq",model="test",answer="Q3 service revenue was INR 840000.",claims=[{"text":"Q3 service revenue was INR 840000.","citation_numbers":[1]}],citations=[c],evidence_supplied=[e]))
        self.payload=payload_for(self.data,self.case,self.row)
        self.output={"scores":{k:2 for k in CATEGORIES},"claims":[{"ordinal":1,"status":"supported","evidence_numbers":[1],"justification":"Exact fact."}],"errors":[],"uncertain":False,"justification":"Adequate."}
    def test_actual_answer_preserved(self):
        self.assertEqual(self.payload["answer"],self.row["response"]["answer"])
        self.assertEqual(self.payload["retrieved_contexts"],[self.row["response"]["evidence_supplied"][0]["content"]])
    def test_private_or_non_fixture_denied(self):
        self.row["response"]["evidence_supplied"][0]["title"]="private.txt"
        with self.assertRaises(ValueError):payload_for(self.data,self.case,self.row)
        self.row["response"]["evidence_supplied"][0]["title"]="finance.txt"
        self.row["response"]["evidence_supplied"][0]["content"]="invented data"
        with self.assertRaises(ValueError):payload_for(self.data,self.case,self.row)
    def test_citation_reference_and_scope(self):
        self.row["response"]["citations"][0]["document_id"]="outside"
        with self.assertRaises(ValueError):payload_for(self.data,self.case,self.row)
    def test_valid_and_invalid_judgment(self):
        self.assertEqual(validate_output(json.dumps(self.output),self.payload),self.output)
        for field,value in [("ordinal",2),("status","unknown"),("evidence_numbers",[99]),("evidence_numbers",[])]:
            d=copy.deepcopy(self.output);d["claims"][0][field]=value
            with self.assertRaises(ValueError):validate_output(json.dumps(d),self.payload)
        d=copy.deepcopy(self.output);d["scores"]["faithfulness"]=True
        with self.assertRaises(ValueError):validate_output(json.dumps(d),self.payload)
    def test_abstention_not_applicable(self):
        p={**self.payload,"claims":[]}
        d={**self.output,"claims":[],"scores":{k:-1 if k in ("faithfulness","citation_support") else 2 for k in CATEGORIES}}
        self.assertEqual(validate_output(json.dumps(d),p),d)
        d["scores"]["faithfulness"]=2
        with self.assertRaises(ValueError):validate_output(json.dumps(d),p)
    def test_controls_separate(self):
        p=payload_for(self.data,self.case,self.row,"wrong_value")
        self.assertIn("510000",p["claims"][0]["text"])
        self.assertIn("840000",self.payload["claims"][0]["text"])
    def test_agreement_and_missing(self):
        self.assertEqual(kappa(["a","b"],["a","b"])["cohen_kappa"],1)
        self.assertIsNone(kappa(["a"],["a"])["cohen_kappa"])
        a={"G":{"outcome":"pass","judgment":self.output}}
        self.assertEqual(compare(a,a)["categories"]["correctness"]["mean_absolute_difference"],0)
        self.assertIsNone(summary(a)["estimated_usd"])
        self.assertIsNone(summary({"E":{"outcome":"error"}})["supported_claim_ratio"])
    def test_abstention_schema_owns_na_fields(self):
        variant="judge-v1-abstention-v1"
        p={**self.payload,"claims":[],"status":"insufficient_evidence"}
        d={"scores":{k:2 for k in ABS_CATEGORIES},"errors":[],"uncertain":False,"justification":"Adequate abstention."}
        self.assertNotIn("claims",schema_for_variant(variant)["properties"])
        self.assertNotIn("faithfulness",schema_for_variant(variant)["properties"]["scores"]["properties"])
        r=validate_for_variant(json.dumps(d),p,variant)
        self.assertEqual(r["scores"]["faithfulness"],-1)
        self.assertEqual(r["scores"]["citation_support"],-1)
        self.assertEqual(r["claims"],[])
        d["scores"]["correctness"]=0
        self.assertEqual(validate_for_variant(json.dumps(d),p,variant)["scores"]["correctness"],0)
        d["scores"]["faithfulness"]=2
        with self.assertRaises(ValueError):validate_for_variant(json.dumps(d),p,variant)
        with self.assertRaises(ValueError):validate_for_variant(json.dumps(d),self.payload,variant)

    def test_recovery_targets(self):
        profiles={p:{"rows":{k:{"outcome":"pass"} for k in spec[1]}}
                  for p,spec in PROFILES.items()}
        for p in ("baseline","candidate"):
            profiles[p]["rows"]["G004"]={"outcome":"error","error":"judge_schema_validation"}
        verify_rows(profiles)
        profiles["repeat"]["rows"]["G001"]={"outcome":"error","error":"judge_schema_validation"}
        with self.assertRaises(ValueError):verify_rows(profiles)

    def test_catalog(self):
        p=Path(__file__).resolve().parents[1]/"evaluation/prompt_catalog_v2.json"
        self.assertEqual(build(),json.loads(p.read_text()))

if __name__=="__main__":unittest.main()
