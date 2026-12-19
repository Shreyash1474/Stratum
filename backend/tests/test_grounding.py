import json,unittest
from app.grounding import validate_output,GroundingError

SOURCE={"evidence_id":"E-test","document_id":"d","chunk_id":"c","vector_id":"v","parent_id":None,
        "title":"Quarterly finance","version":2,"content":"Q3 revenue INR 1200000.","provenance":{"sources":[{"locator":"Page 2","page":2}]}}
def output(text="Q3 revenue was INR 1,200,000.",evidence="E-test",quote="Q3 revenue INR 1200000."):
    return json.dumps({"status":"answered","claims":[{"text":text,"references":[{"evidence_id":evidence,"quote":quote}]}],
                       "limitations":[],"follow_up_questions":[]})
class GroundingTests(unittest.TestCase):
    def test_server_citations(self):
        r=validate_output(output(),[SOURCE])
        self.assertEqual(r["citations"][0]["provenance"]["sources"][0]["page"],2)
        self.assertTrue(r["answer"].endswith("[1]"))
        self.assertTrue(r["citations"][0]["preview_url"].startswith("/api/v1/citations/"))
    def test_invalid_ids_quotes_numbers(self):
        for raw in (output(evidence="E-fake"),output(quote="invented quote"),output(text="Q3 revenue was INR 999."),output(quote="  ")):
            with self.assertRaises(GroundingError):validate_output(raw,[SOURCE])
    def test_abstention(self):
        r=validate_output(json.dumps({"status":"insufficient_evidence","claims":[],"limitations":[],"follow_up_questions":[]}),[])
        self.assertEqual(r["status"],"insufficient_evidence")
        self.assertFalse(r["citations"])
if __name__=="__main__":unittest.main()
