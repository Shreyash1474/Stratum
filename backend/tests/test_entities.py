import unittest
from app.entities import rules,pipeline,extract,extract_sections,MODEL
from types import SimpleNamespace

SAMPLE="Contract CON-2026-001; invoice INV-481; PO-271; POL-SEC-009; SUP-55. Effective date: 2026-01-01. Expiration date: 2027-01-01. Q3 FY2026. INR 1,200.50; 20%; Contact finance@example.com."
class EntityTests(unittest.TestCase):
    def test_rules_and_offsets(self):
        rows=rules(SAMPLE)
        values={r["entity_type"]:r["normalized_value"] for r in rows}
        self.assertEqual(values,{"contract_id":"CON-2026-001","invoice_id":"INV-481","purchase_order_id":"PO-271",
          "policy_id":"POL-SEC-009","supplier_id":"SUP-55","contract_effective_date":"2026-01-01",
          "contract_expiration_date":"2027-01-01","fiscal_quarter":"2026-Q3","currency_amount":"INR 1200.50",
          "percentage":"20%","email":"finance@example.com"})
        for row in rows:self.assertEqual(SAMPLE[row["start_offset"]:row["end_offset"]],row["original_text"])
        self.assertFalse(rules("Supplier-agreement and contract-review. Effective date: 2026-02-30."))
        self.assertEqual(rules("Amount: USD 125.")[0]["normalized_value"],"USD 125")
    def test_actual_spacy(self):
        source="Barack Obama visited Paris and met Microsoft executives on Monday."
        doc=pipeline()(source)
        results=extract(source,doc)
        kinds={e["entity_type"] for e in results if e["model_identifier"]==MODEL}
        self.assertTrue({"person","location"}<=kinds,results)
        for e in results:self.assertEqual(source[e["start_offset"]:e["end_offset"]],e["original_text"])
    def test_source_preservation_and_bounds(self):
        rows,truncated=extract_sections([{"position":2,"locator":"Sheet1!A2:F2","content":SAMPLE}])
        self.assertFalse(truncated)
        self.assertTrue(all(e["locator"]=="Sheet1!A2:F2" and e["section_position"]==2 for e in rows))
        self.assertEqual(len({(e["start_offset"],e["end_offset"],e["entity_type"]) for e in rows}),len(rows))
