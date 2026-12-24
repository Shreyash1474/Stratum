"""Durable selection tests, no provider or database calls."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ragas_matrix import recovery_selection,NAMES,PIN

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.meta={"id":"fixture","sha256":"sha"}
        self.source={"G001":"a","G003":"b","G008":"c"}
        self.judge={"provider":"groq","model":"model"}
        self.embedding={"model":"bge"}
        self.inv={"prompts":"inventory"}
        self.cfg={"dataset_sha256":"sha","cases":list(self.source),"source_runs":self.source,
                  "semantic_baseline_run":"base","ragas":PIN,"prompt_variant":"upstream-instructions-no-examples-v2-structured",
                  "prompt_inventory":self.inv,"judge":self.judge,"embedding":self.embedding,
                  "selected_metrics":{k:list(NAMES) for k in self.source}}
        passed={"outcome":"pass","score":1.0}
        failed={"outcome":"error","error":"rate_limited"}
        self.old={"id":"old","complete":True,"config":self.cfg,"rows":{
            "G001":{"metrics":{n:passed for n in NAMES}},
            "G003":{"metrics":{n:passed if n=="context_recall" else failed for n in NAMES}},
            "G008":{"metrics":{n:failed for n in NAMES}}}}
    def select(self,cases):
        record={"status":"completed" if self.old["complete"] else "paused","dataset_id":"fixture","config":self.cfg}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json";p.write_text(json.dumps(self.old))
            with patch("ragas_matrix.runner.store",return_value=record),patch("ragas_matrix.runner.latest",return_value=self.old["rows"]):
                return recovery_selection(p,self.meta,SimpleNamespace(cases=cases),self.source,"base",self.judge,self.embedding,self.inv)[1]
    def test_only_nine_failures(self):
        targets=self.select(list(self.source))
        self.assertNotIn("G001",targets)
        self.assertNotIn("context_recall",targets["G003"])
        self.assertEqual(sum(map(len,targets.values())),9)
    def test_paused_not_executed(self):
        self.old["complete"]=False
        self.old["stop_reason"]="rate_limited"
        del self.old["rows"]["G008"]
        self.assertEqual(sum(map(len,self.select(["G003","G008"]).values())),9)
        del self.old["stop_reason"]
        with self.assertRaises(ValueError):self.select(["G003","G008"])
    def test_nonretryable_failure(self):
        self.old["rows"]["G003"]["metrics"]["faithfulness"]={"outcome":"error","error":"unknown"}
        with self.assertRaises(ValueError):self.select(["G003"])

if __name__=="__main__":unittest.main()
