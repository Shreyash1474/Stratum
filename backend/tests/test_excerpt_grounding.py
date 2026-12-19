import unittest,json
from app.excerpt_grounding import excerpts,schema_for,validate_source_output
from app.grounding import GroundingError
from test_grounding import SOURCE

def answer(text,refs):
    return json.dumps({"status":"answered","claims":[{"text":text,"references":refs}]})
class ExcerptGroundingTests(unittest.TestCase):
    def test_server_quotes_from_selected_refs(self):
        policy={**SOURCE,"content":"Policy ID: POL-SEC-009\nSupplier security audits require annual independent assessments and quarterly reports."}
        mapping=excerpts([policy])
        self.assertEqual(schema_for(mapping)["properties"]["claims"]["items"]["properties"]["references"]["items"]["enum"],["S1"])
        r=validate_source_output(answer("Policy POL-SEC-009 requires quarterly reports.",["S1"]),[policy],mapping)
        self.assertEqual(r["citation_mode"],"server_excerpt_ids")
        self.assertEqual(r["citations"][0]["source_excerpt"],policy["content"])
    def test_unknown_ids_numbers_and_malformed_claims(self):
        mapping=excerpts([SOURCE])
        for raw in (answer("Revenue INR 1200000.",["S9"]),answer("Revenue INR 999.",["S1"]),answer("ID POL-SEC-009.",["S1"])):
            with self.assertRaises(GroundingError):validate_source_output(raw,[SOURCE],mapping)
    def test_no_access_beyond_supplied_sources_and_no_text_loss(self):
        source={**SOURCE,"content":" ".join(["document"]*250)}
        mapping=excerpts([source])
        self.assertEqual(" ".join(r["quote"] for r in mapping.values()),source["content"])
        self.assertTrue(all(len(r["quote"])<=900 and r["quote"] in source["content"] for r in mapping.values()))
        # Even a forged server mapping cannot bypass the old verbatim guard.
        tampered={"S1":{**mapping["S1"],"quote":"forged evidence"}}
        with self.assertRaises(GroundingError):validate_source_output(answer("A claim",["S1"]),[source],tampered)
