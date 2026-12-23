import copy
import unittest
from eval_registry import load_registry,validate_enterprise
from chunk_matrix import resource_report,embedding_input,embedding_pair,DATASET

class ChunkTests(unittest.TestCase):
    def test_dataset_groups_and_source_sections(self):
        meta,data=load_registry()[DATASET]
        self.assertEqual(meta["splits"],{"development":8,"held_out":2,"validation":2})
        self.assertTrue(all(len(d["text"].split())>200 for d in data["documents"].values() if d["visibility"]=="organization"))
        corrupt=copy.deepcopy(data);corrupt["cases"][1]["relevant"][0]["locator"]="Text block 1"
        with self.assertRaises(ValueError):validate_enterprise(corrupt)
    def test_raw_vector_estimate(self):
        inventory={"a":{"model_tokens":[100,120],"chunk_count":2,"parent_count":1,"child_utf8_bytes":500,
                        "parent_utf8_bytes":300,"provenance_spans":2,"rebuild_to_index_seconds":2.5},
                   "private":{"chunk_count":1}}
        r=resource_report(inventory,384)
        self.assertEqual(r["estimated_raw_float32_vector_bytes"],3072)
        self.assertEqual(r["child_chunks"],2)
        self.assertEqual(r["max_model_tokens"],120)
        self.assertEqual(r["parent_chunks"],1)
    def test_same_passage_inputs(self):
        row={"id":"c1","document_id":"d1","document_version":1,"content":"Finance approves the adjustment.","provenance":{"sources":[{"locator":"Text block 1"}]}}
        case={"id":"C1","query":"Who approves?","relevant":[{"document":"a","contains":"Finance approves","version":1,"locator":"Text block 1"}]}
        r=embedding_input([case],{"a":"d1"},{"a":[row]})
        self.assertEqual(r["passages"],[{"id":"c1","text":row["content"]}])
        self.assertEqual(r["queries"][0]["known"],{"c1":1})
    def test_pair_missing_candidate(self):
        self.assertIsNone(embedding_pair({"status":"completed"},{"status":"skipped"}))
    def test_paired_metric(self):
        metric={"recall":1,"precision":.2,"mrr":1,"ndcg":1}
        r=embedding_pair({"status":"completed","metrics":{"a":{"5":metric}}},{"status":"completed","metrics":{"a":{"5":metric}}})
        self.assertEqual(r["recall"]["mean_delta"],0)

if __name__=="__main__":unittest.main()
