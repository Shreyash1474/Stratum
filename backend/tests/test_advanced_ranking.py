import unittest
from app.advanced_ranking import variants,coverage,mmr_order,linked_policy_ids,conflicts

def row(i,content,doc=None):
    return {"vector_id":str(i),"document_id":str(doc or i),"content":content,"title":""}

class AdvancedRankingTests(unittest.TestCase):
    def test_variants_keep_identifier(self):
        q="What are the late delivery penalties in CON-2026-001?"
        v=variants(q)
        self.assertTrue(v)
        self.assertLessEqual(len(v),3)
        self.assertTrue(all("CON-2026-001" in x for x in v))
        self.assertTrue(any("missed delivery deadline" in x for x in v))
    def test_period_and_coverage(self):
        rows=[row(1,"Q3 operating profit (INR): 400000"),row(2,"Q2 revenue (INR): 1000000")]
        qs=["What was Q2 revenue?","What was Q3 operating profit?"]
        self.assertEqual(coverage(qs,rows)["status"],"sufficient")
        self.assertEqual(coverage(qs,rows[:1])["status"],"partial")
        self.assertEqual(coverage(["What was Q4 revenue?"],rows)["status"],"irrelevant")
        self.assertEqual(coverage(qs,[])["status"],"missing")
        self.assertEqual({r["vector_id"] for r in mmr_order(rows,qs)[:2]},{"1","2"})
    def test_links_and_conflicts(self):
        self.assertEqual(linked_policy_ids(row(1,"This contract is governed by policy POL-SEC-009.")),["POL-SEC-009"])
        self.assertEqual(linked_policy_ids(row(1,"Policy ID: POL-SEC-009")),[])
        self.assertTrue(conflicts([row(1,"Q3 revenue (INR): 1200000"),row(2,"Q3 revenue (INR): 1300000")]))
        self.assertFalse(conflicts([row(1,"Q3 revenue (INR): 1200000"),row(2,"Q2 revenue (INR): 1300000")]))
