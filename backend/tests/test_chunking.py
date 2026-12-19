import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from app.chunking import Config,Section,build_chunks,tokens
from app.demo_data import generate
from app.parsing import parse

class ChunkTests(unittest.TestCase):
    def test_all_demo_corpus(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); manifest=generate(root)
            for item in manifest:
                p=root/item["path"]
                sections=[Section(i,loc,content) for i,(loc,content) in enumerate(parse(p.name,p.read_bytes()))]
                doc_id=str(uuid4())
                chunks=build_chunks(doc_id,sections,Config())
                self.assertTrue(chunks,item["path"])
                self.assertEqual(chunks,build_chunks(doc_id,sections,Config()))
                self.assertEqual(len(chunks),len({c["id"] for c in chunks}))
                for c in chunks:
                    self.assertLessEqual(c["token_count"],256)
                    self.assertEqual(c["char_count"],len(c["content"]))
                    for source in c["provenance"]["sources"]:
                        section=sections[source["section_position"]]
                        fragment=section.content[source["start_char"]:source["end_char"]]
                        self.assertIn(fragment,c["content"])
                        self.assertEqual(section.locator,source["locator"])
    def test_bounds_overlap_and_long_token(self):
        s=Section(0,"Page 7"," ".join("word"+str(i) for i in range(200)))
        c=build_chunks(str(uuid4()),[s],Config("fixed",64,8))
        self.assertEqual(c[0]["content"].split()[-8:],c[1]["content"].split()[:8])
        self.assertTrue(all(x["token_count"]<=64 for x in c))
        self.assertEqual(c[0]["provenance"]["sources"][0]["page"],7)
        huge="x"*2000
        chunks=build_chunks(str(uuid4()),[Section(0,"Text block 1",huge)],Config("recursive",64,8))
        self.assertEqual("".join(x["content"] for x in chunks),huge)
        self.assertTrue(all(x["char_count"]<=768 for x in chunks))
    def test_table_context(self):
        secs=[Section(0,"Metrics!A1:B1","A1=Metric | B1=INR"),Section(1,"Metrics!A2:B2","A2=Revenue | B2=1200000")]
        chunks=build_chunks(str(uuid4()),secs,Config("table",64,8))
        row=chunks[1]
        self.assertIn("B1=INR",row["content"])
        self.assertIn("B2=1200000",row["content"])
        self.assertEqual(row["provenance"]["sources"][1]["cell_range"],"A2:B2")
        self.assertEqual(row["provenance"]["sources"][1]["sheet"],"Metrics")
    def test_parent_child_and_heading(self):
        sections=[Section(0,"Paragraph 1 / Heading 1","Remote policy"),Section(1,"Paragraph 2 / Normal"," ".join("token"+str(i) for i in range(250)))]
        result=build_chunks(str(uuid4()),sections,Config("parent_child",64,8))
        parents={c["id"]:c for c in result if c["kind"]=="parent"}
        for item in result:
            if item["kind"]=="child":
                self.assertIn(item["parent_id"],parents)
                self.assertIn(item["content"],parents[item["parent_id"]]["content"])
                self.assertEqual(item["provenance"]["heading_path"],["Remote policy"])
    def test_semantic_strategy_contract(self):
        text="Remote work policy. Employees work remotely. Revenue increased."
        section=Section(0,"Text block 1",text)
        def fake_embedding(sentences):
            return [[1.,0.] if "Revenue" not in s else [0.,1.] for s in sentences]
        result=build_chunks(str(uuid4()),[section],Config("semantic",64,8),embed=fake_embedding)
        self.assertEqual(len(result),2)
        self.assertIn("Revenue",result[1]["content"])
        with self.assertRaises(ValueError):build_chunks(str(uuid4()),[section],Config("semantic",64,8))
    def test_oversized_record_rejected(self):
        with self.assertRaises(ValueError):
            build_chunks(str(uuid4()),[Section(0,"CSV row 1"," ".join(["value"]*70))],Config("table",64,8))

if __name__=="__main__":unittest.main()
