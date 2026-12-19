import math
import unittest
from app.ranking import tokenize,bm25,rrf

class RankingTests(unittest.TestCase):
    def test_bm25_formula(self):
        scores=dict(bm25("contract",[("a","contract contract"),("b","contract policy policy"),("c","benefit")]))
        average=2
        idf=math.log1p((3-2+.5)/(2+.5))
        self.assertAlmostEqual(scores["a"],idf*2*2.5/(2+1.5))
        self.assertAlmostEqual(scores["b"],idf*2.5/(1+1.5*(.25+.75*3/average)))
        self.assertNotIn("c",scores)

    def test_normalization_and_rare_terms(self):
        self.assertEqual(tokenize("ＰＯ-842"),["po","842"])
        result=bm25("ZXQ-842",[("a","contract ZXQ-842"),("b","contract ZXQ-123"),("c","contract")])
        self.assertEqual(result[0][0],"a")
        self.assertEqual(bm25("missing",[("a","contract")]),[])

    def test_rrf(self):
        scores=rrf([["a","b"],["c","b"]],60)
        self.assertEqual(scores[0][0],"b")
        self.assertAlmostEqual(scores[0][1],2/62)
        self.assertEqual([item[0] for item in scores[1:]],["a","c"])
        self.assertEqual(len(rrf([["a","a"],["a"]],60)),1)
        self.assertEqual(rrf([["a"],["b"]],60,[1,2])[0][0],"b")

if __name__=="__main__":unittest.main()
