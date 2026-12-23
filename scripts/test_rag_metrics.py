import math
import unittest
from rag_metrics import ranking_metrics,paired_delta,distribution
from rag_matrix import score_case,qrels,paired,eligible

def fixture():
    ref={"document":"a","contains":"Current approval is Finance Director.","version":1,"locator":"Text block 1"}
    row={"id":"chunk-a","chunk_id":"chunk-a","document_id":"doc-a","document_version":1,"version":1,
         "content":ref["contains"],"provenance":{"sources":[{"locator":ref["locator"]}]}}
    return ref,row

class MetricTests(unittest.TestCase):
    def test_binary_rank(self):
        r=ranking_metrics(["x","a","a","b"],{"a":1,"b":1},5)
        self.assertAlmostEqual(r["precision"],.4)
        self.assertAlmostEqual(r["recall"],1)
        self.assertAlmostEqual(r["mrr"],.5)
        self.assertAlmostEqual(r["ap"],(.5+2/3)/2)
        self.assertAlmostEqual(r["dcg"],1/math.log2(3)+1/math.log2(4))
        self.assertEqual(r["hit_rate"],1)
    def test_graded_rank(self):
        r=ranking_metrics(["b","a"],{"a":3,"b":1},2)
        self.assertAlmostEqual(r["ndcg"],(1+7/math.log2(3))/(7+1/math.log2(3)))
        self.assertEqual(r["recall"],1)
        self.assertLess(r["ndcg"],1)
    def test_empty_unknown(self):
        self.assertIsNone(ranking_metrics([],{},5))
        r=ranking_metrics([],{"a":1},5)
        self.assertEqual(r["failure_rate"],1)
        self.assertEqual(r["ndcg"],0)
        self.assertEqual(ranking_metrics(["z"],{"a":1,"z":0},1)["judged_at_k"],1)
        with self.assertRaises(ValueError):ranking_metrics([],{"a":-1},5)
    def test_bootstrap(self):
        a={"x":.2,"y":.4,"z":.6};b={"x":.3,"y":.5,"z":.7}
        r=paired_delta(a,b)
        self.assertAlmostEqual(r["mean_delta"],.1)
        self.assertTrue(all(abs(x-.1)<1e-10 for x in r["bootstrap_95_interval"]))
        self.assertEqual(r,paired_delta(a,b))
        self.assertIsNone(paired_delta({"x":.2},{"x":.3})["bootstrap_95_interval"])
        with self.assertRaises(ValueError):paired_delta(a,{"x":.3})
        self.assertIsNone(distribution([]))
    def test_label_provenance(self):
        ref,row=fixture()
        docs={"a":"doc-a"}
        self.assertEqual(qrels([ref],docs,{"a":[row]}),({"doc-a":1},{"chunk-a":1},0))
        self.assertEqual(qrels([ref],docs,{"a":[dict(row,version=2)]})[2],1)
        self.assertEqual(qrels([ref],docs,{"a":[dict(row,provenance={"sources":[{"locator":"wrong"}]})]})[2],1)
    def test_rank_vs_context_and_acl(self):
        ref,row=fixture()
        r={"results":[row],"lexical_results":[row],"dense_results":[],"reranked_results":[row],
           "evidence":[],"context_tokens":0,"context_budget":1024,"effective_mode":"lexical",
           "timings_ms":{"total":2},"advanced_trace":{"branch_count":1,"corrections":[],"coverage":{"status":"missing"},"links":[],"branches":[]}}
        class Fake:
            def request(self,*args,**kwargs):return r
        c={"query":"who approves?","relevant":[ref]}
        res=score_case(Fake(),c,"lexical",{"a":"doc-a"},set(),{"a":[row]})
        self.assertEqual(res["document_metrics"]["1"]["recall"],1)
        self.assertEqual(res["labeled_evidence_coverage"],0)
        self.assertEqual(res["outcome"],"fail")
        r["evidence"]=[row]
        self.assertEqual(score_case(Fake(),c,"lexical",{"a":"doc-a"},set(),{"a":[row]})["outcome"],"pass")
        self.assertEqual(score_case(Fake(),c,"lexical",{"a":"doc-a"},{"doc-a"},{"a":[row]})["failure"],"security_or_bounds")
    def test_exact_cohort(self):
        self.assertFalse(eligible({"id":"E001"},"decomposition"))
        self.assertTrue(eligible({"id":"E061","subquestions":["a","b"]},"decomposition"))
        self.assertTrue(eligible({"id":"A27"},"multi_hop"))
        self.assertEqual(paired({"a":{"outcome":"error"}},{"a":{"outcome":"pass"}})["excluded_case_ids"],["a"])

if __name__=="__main__":unittest.main()
