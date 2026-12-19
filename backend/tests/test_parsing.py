import tempfile
import unittest
from pathlib import Path
from app.parsing import parse,validate
from app.demo_data import generate

class ParserTests(unittest.TestCase):
    def test_all_demo_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            manifest=generate(root)
            self.assertEqual(len(manifest),74)
            self.assertEqual(len({item["tenant"] for item in manifest}),2)
            kinds=set()
            for item in manifest:
                file=root/item["path"]
                sections=parse(file.name,file.read_bytes())
                self.assertTrue(sections,item["path"])
                if item.get("scanned"):
                    self.assertIn("STRATUM SCANNED DEMO"," ".join(content for _,content in sections))
                    self.assertIn("OCR",sections[0][0])
                else:
                    self.assertIn(item.get("duplicate_of",item["id"])," ".join(content for _,content in sections))
                kinds.add(file.suffix)
            self.assertEqual(len(kinds),7)
    def test_local_storage_integrity(self):
        from uuid import uuid4
        from unittest.mock import patch
        from app import storage
        org,doc=uuid4(),uuid4()
        with tempfile.TemporaryDirectory() as folder, patch.object(storage,"root",Path(folder)):
            storage.put("local",org,doc,b"source bytes")
            self.assertEqual(storage.read("local",org,doc),b"source bytes")
            with self.assertRaises(FileNotFoundError):
                storage.read("local",uuid4(),doc)
            storage.remove("local",org,doc)
            with self.assertRaises(FileNotFoundError):
                storage.read("local",org,doc)
    def test_bad_signature(self):
        with self.assertRaises(ValueError):
            validate("fake.pdf",b"fake")
    def test_unsupported_extension(self):
        with self.assertRaises(ValueError):
            validate("run.exe",b"MZ")
    def test_bad_text(self):
        with self.assertRaises(ValueError):
            validate("bad.txt",b"hey\x00world")
    def test_empty(self):
        with self.assertRaises(ValueError):
            validate("empty.txt",b"")
    def test_csv_provenance(self):
        self.assertEqual(parse("data.csv",b"metric,value\nrevenue,1200")[1],("CSV row 2","column 1=revenue | column 2=1200"))

if __name__=="__main__":unittest.main()
