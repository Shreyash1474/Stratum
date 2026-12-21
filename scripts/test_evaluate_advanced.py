"""Independent checks of evaluation arithmetic and labeled corpus."""
import json
import unittest
from evaluate_advanced import LABELS, validate, metrics, summarize

class EvaluationTests(unittest.TestCase):
    def test_labels(self):
        data=json.loads(LABELS.read_text())
        validate(data)
        self.assertEqual(len(data["cases"]),36)
        self.assertEqual(sum(bool(c["relevant"]) for c in data["cases"]),30)
    def test_metrics_dedup_and_substrings(self):
        ids={"a":"1","b":"2"}
        refs=[{"document":"a","contains":"annual audit"},{"document":"b","contains":"quarterly audit"}]
        r={"evidence":[{"document_id":"1","content":"Annual audit"},{"document_id":"1","content":"other"},
                       {"document_id":"3","content":"Quarterly audit"}]}
        self.assertEqual(metrics(r,refs,ids),{"precision_at_5":.2,"recall_at_5":.5,"mrr_at_5":1,"labeled_evidence_coverage":.5})
        self.assertEqual(metrics({"evidence":[]},refs,ids)["mrr_at_5"],0)
    def test_cohorts(self):
        common={"id":"A27","split":"held_out","kind":"compound","precision_at_5":.2,"recall_at_5":1,
                "mrr_at_5":1,"labeled_evidence_coverage":1,"context_tokens":100,"corrections":0,"latency_ms":20,"wall_ms":30}
        rows=[{**common,"mode":m} for m in ("baseline","decomposition","multi_hop")]
        result=summarize(rows)
        self.assertEqual({x["mode"] for x in result if x["cohort"]=="all_positive"},{"baseline"})
        self.assertEqual({x["mode"] for x in result if x["cohort"]=="linked_pair"},{"baseline","decomposition","multi_hop"})

if __name__=="__main__":
    unittest.main()
