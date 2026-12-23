import json
import shutil
import tempfile
import unittest
from pathlib import Path
from eval_registry import DIR,load_registry,validate_enterprise
from evaluation_run import latest,report,compare,evaluate

class RegistryTests(unittest.TestCase):
    def test_catalog(self):
        entries=load_registry()
        self.assertEqual(sum(m["count"] for m,d in entries.values()),188)
        m,d=entries["meridian-enterprise-v1"]
        self.assertEqual(m["splits"],{"development":25,"validation":25,"held_out":27})
        self.assertEqual(len(d["cases"]),77)

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("registry.json","enterprise_v1.json","advanced_questions.json","questions.json","chunking_v1.json","grounding_v1.json"):
                shutil.copyfile(DIR/name,root/name)
            with (root/"enterprise_v1.json").open("a") as fp: fp.write(" ")
            with self.assertRaises(ValueError): load_registry(root)

    def test_source_and_split(self):
        d=json.loads((DIR/"enterprise_v1.json").read_text())
        d["cases"][0]["relevant"][0]["contains"]="Nonexistent source text"
        with self.assertRaises(ValueError): validate_enterprise(d)
        d=json.loads((DIR/"enterprise_v1.json").read_text())
        d["cases"][0]["split"]="held_out"
        with self.assertRaises(ValueError): validate_enterprise(d)

    def test_latest_and_compare(self):
        config={"cases":["E001"],"split":"development","dataset_sha256":"x"}
        a={"id":"a","dataset_id":"d","config":config,"status":"completed","attempts":[{"case_id":"E001","result":{"outcome":"fail"}},{"case_id":"E001","result":{"outcome":"pass"}}]}
        b={**a,"id":"b","attempts":[{"case_id":"E001","result":{"outcome":"fail"}}]}
        self.assertEqual(report(a)["passed"],1)
        self.assertEqual(compare(a,b)["regressions"],["E001"])
        with self.assertRaises(ValueError): compare(a,{**b,"attempts":[]})

    def test_routing_adapter(self):
        class Client:
            def request(self,path,method,body,timeout):
                assert body["use_model"] is False
                return {"intent":"classification","tool":"classification"}
        c={"adapter":"routing","query":"Classify this document","expected_intent":"classification","expected_tool":"classification"}
        self.assertEqual(evaluate(Client(),c,{},set(),{"timeout":5})["outcome"],"pass")

if __name__=="__main__": unittest.main()
