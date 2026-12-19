"""Reproduce observed Groq quote omission without weakening grounding."""
import unittest,json
from app.grounding import validate_output,GroundingError
from test_grounding import SOURCE,output

POLICY={**SOURCE,"content":"Policy ID: POL-SEC-009\nCybersecurity policy: Supplier security audits require annual independent assessments and quarterly reports."}
QUOTE="Cybersecurity policy: Supplier security audits require annual independent assessments and quarterly reports."

class IdentifierGroundingTests(unittest.TestCase):
    def test_observed_omission(self):
        r=validate_output(output("Policy POL-SEC-009 requires annual independent assessments and quarterly reports.",quote=QUOTE),[POLICY])
        self.assertEqual(r["identifier_citation_completions"],1)
        self.assertEqual(r["citations"][1]["source_excerpt"],"Policy ID: POL-SEC-009")
        self.assertTrue(r["citations"][1]["server_added_identifier_quote"])
    def test_no_invented_identifier_or_number(self):
        for text in ("Policy POL-FAKE-009 requires annual assessments.","Policy POL-SEC-009 requires 999 reports."):
            with self.assertRaises(GroundingError):validate_output(output(text,quote=QUOTE),[POLICY])
    def test_no_uncited_evidence_or_invalid_quote(self):
        unrelated={**POLICY,"evidence_id":"E-uncited"}
        with self.assertRaises(GroundingError):validate_output(output("Policy POL-SEC-009 applies.",quote=SOURCE["content"]),[SOURCE,unrelated])
        with self.assertRaises(GroundingError):validate_output(output("Policy POL-SEC-009 applies.",quote="fabricated quote"),[POLICY])
