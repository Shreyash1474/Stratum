import csv,io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from app.anomaly_data import dataset,COLUMNS
from app.anomaly_features import features,parse,InputError,FEATURES
from app.anomaly_train import train
from app import anomaly_model as model

def encode(rows,fields=COLUMNS):
    s=io.StringIO(newline="");w=csv.DictWriter(s,fieldnames=fields);w.writeheader();w.writerows(rows)
    return s.getvalue().encode()

class AnomalyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.temp.name)
        cls.meta=train(cls.path)
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def test_reproducible_and_temporal(self):
        a,labels=dataset();b,l=dataset()
        self.assertEqual((a,labels),(b,l))
        self.assertTrue(any(x["label"] for x in labels))
        self.assertNotIn("label",a[0])
        f=features(a[:80]);g=features(a[:100])
        self.assertEqual(f,g[:len(f)])
        self.assertEqual(f[0]["row"],32)
        self.assertLess(self.meta["splits"]["train"]["last"],self.meta["splits"]["validation"]["first"])
        self.assertLess(self.meta["splits"]["validation"]["last"],self.meta["splits"]["test"]["first"])
    def test_duplicate_invoice_and_repeat_are_historical(self):
        a,_=dataset();rows=[dict(r) for r in a[:40]]
        rows[31]["supplier"]=rows[30]["supplier"];rows[31]["invoice_id"]=rows[30]["invoice_id"];rows[31]["amount"]=rows[30]["amount"]
        r=features(rows)[1]
        self.assertEqual(r["row"],33)
        self.assertIn("invoice_seen_for_supplier",r["rules"])
        self.assertIn("identical_supplier_payment_within_7_days",r["rules"])
        self.assertEqual(r["vector"][FEATURES.index("duplicate_invoice")],1)
    def test_reject_schema_currency_formula_and_chronology(self):
        rows,_=dataset();rows=rows[:40]
        self.assertEqual(parse(encode(rows)),rows)
        for key,value in (("currency","USD"),("amount","=1+2"),("budget_amount","0"),("transaction_date","2025-12-30"),("transaction_id",rows[0]["transaction_id"])):
            bad=[dict(r) for r in rows];bad[-1][key]=value
            with self.assertRaises(InputError):parse(encode(bad))
        with self.assertRaises(InputError):parse(encode([{**r,"label":"0"} for r in rows],(*COLUMNS,"label")))
        with self.assertRaises(InputError):parse(encode(rows).replace(b"\r\n",b"\r\n\r\n",1))
    def test_actual_models_threshold_and_registry(self):
        rows,_=dataset(77)
        with patch.object(model,"ARTIFACTS",self.path):
            model.metadata.cache_clear();model.load.cache_clear()
            try:
                results={}
                for n in model.MODELS:
                    r=model.evaluate_rows(rows[:100],n)
                    self.assertEqual(r["scored"],70)
                    self.assertTrue(all(np.isfinite(x["score"]) for x in r["results"]))
                    self.assertEqual(r["flagged"],sum(x["score"]>=r["threshold"] for x in r["results"]))
                    self.assertEqual(model.evaluate_rows(rows[:100],n,"default"),r)
                    results[n]=r
                self.assertNotEqual([r["score"] for r in results["isolation_forest"]["results"]],[r["score"] for r in results["robust_statistics"]["results"]])
                with patch.dict(os.environ,{"ANOMALY_MODEL":"isolation_forest"}):self.assertEqual(model.evaluate_rows(rows[:100])["model_id"],"isolation_forest")
                with patch.dict(os.environ,{"ANOMALY_MODEL":"robust_statistics"}):self.assertEqual(model.evaluate_rows(rows[:100])["model_id"],"robust_statistics")
            finally:model.metadata.cache_clear();model.load.cache_clear()
        for n,v in self.meta["models"].items():
            self.assertEqual(v["test"]["tp"]+v["test"]["fn"],self.meta["splits"]["test"]["positives"])
            self.assertLessEqual(v["thresholds"]["more"],v["thresholds"]["default"])
            self.assertLessEqual(v["thresholds"]["default"],v["thresholds"]["fewer"])
        self.assertTrue((self.path/"evaluation.csv").exists())
        self.assertTrue((self.path/"experiment.md").exists())
    def test_checksum_rejection(self):
        path=self.path/"robust_statistics.json";before=path.read_bytes()
        try:
            path.write_bytes(before+b" ")
            with self.assertRaisesRegex(RuntimeError,"checksum"):model.verified_path(self.path,self.meta,"robust_statistics")
        finally:path.write_bytes(before)
if __name__=="__main__":unittest.main()
