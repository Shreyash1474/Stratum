import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.classifier_data import dataset,assert_split_integrity
from app import classifier
from app.classifier_train import train

class ClassifierTests(unittest.TestCase):
    def test_groups_and_actual_models(self):
        rows=dataset();assert_split_integrity(rows)
        self.assertEqual(len(rows),288)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            meta=train(path)
            self.assertEqual(meta["split_counts"],{"train":144,"validation":48,"test":96})
            self.assertEqual(len(meta["models"]),2)
            for m in meta["models"].values():
                self.assertEqual(sum(map(sum,m["test"]["confusion_matrix"])),96)
            with patch.object(classifier,"ARTIFACTS",path):
                classifier.metadata.cache_clear();classifier.model.cache_clear()
                try:
                    r=classifier.classify("Invoice number INV-123. Quantity, unit price, subtotal, GST, payment due and remittance instructions for accounts payable.")
                    self.assertEqual(r["candidate_category"],"invoice")
                    self.assertEqual(classifier.classify("hi")["status"],"uncertain")
                    self.assertEqual(classifier.classify("invoice "*5000)["status"],"uncertain")
                    path.joinpath(meta["selected"]+".joblib").write_bytes(b"not trusted")
                    classifier.model.cache_clear()
                    with self.assertRaises(RuntimeError):classifier.model()
                finally:
                    classifier.metadata.cache_clear();classifier.model.cache_clear()

if __name__=="__main__":unittest.main()
