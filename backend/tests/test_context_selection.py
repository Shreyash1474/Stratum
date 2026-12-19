import unittest
from app.context_selection import select_evidence,near_duplicate

def item(id,content,cost,expanded=False,document_id="d"):
    return {"chunk_id":id,"document_id":document_id,"content":content,"context_tokens":cost,
            "expanded":expanded,"provenance":{"sources":[]}}

class ContextSelectionTests(unittest.TestCase):
    def test_budget_parent_fallback_and_omission(self):
        child=item("c","child evidence",40)
        parent=item("c","larger parent content",120,True)
        selected,used,omitted=select_evidence([(parent,child),(item("d","another",80),None)],100,3,3)
        self.assertEqual(used,40)
        self.assertEqual(selected[0]["content"],child["content"])
        self.assertEqual([o["reason"] for o in omitted],["parent_expansion_skipped","token_budget"])

    def test_numbers_sources_and_duplicates(self):
        a=item("a","annual revenue of 100 INR for the enterprise finance division",10)
        b=item("b",a["content"],10)
        c=item("c",a["content"].replace("100","200"),10)
        d=item("d",a["content"],10,document_id="different")
        self.assertTrue(near_duplicate(a,b))
        self.assertFalse(near_duplicate(a,c))
        self.assertFalse(near_duplicate(a,d))
        selected,used,omitted=select_evidence([(x,None) for x in (a,b,c,d)],100,4,1)
        self.assertEqual([x["chunk_id"] for x in selected],["a","d"])

if __name__=="__main__":unittest.main()
