import unittest
from app.query_intelligence import make_plan,Strategy,contract_policy_parts
from app.advanced_ranking import coverage,linked_policy_ids,mmr_order,relevant_compound_rows

A={"vector_id":"a","document_id":"a","title":"Supplier Agreement A","content":"Contract title: Supplier Agreement A\nContract ID: CON-2026-001\nAudit rights: Annual independent security audit required.\nSecurity requirements: Encryption at rest required."}
B={"vector_id":"b","document_id":"b","title":"Supplier Agreement B","content":"Contract title: Supplier Agreement B\nContract ID: CON-2026-002\nAudit rights: Quarterly security audit required."}
P={"vector_id":"p","document_id":"p","title":"Vendor Security Policy","content":"Policy title: Vendor Security Policy\nPolicy ID: POL-SEC-009\nAudit requirements: Annual independent security audit required.\nSecurity requirements: Encryption at rest required."}
QUERY="Which supplier contracts require security audits and what does the cybersecurity policy require?"
EXACT="What security audits does supplier contract CON-2026-001 require, and what additional requirements are specified by cybersecurity policy POL-SEC-009?"

class ContractPolicyTests(unittest.TestCase):
    def test_split_and_coverage(self):
        for q in (QUERY,EXACT):
            plan=make_plan(q)
            self.assertEqual(plan.strategy,Strategy.multi_hop)
            self.assertFalse(plan.clarification_required)
            parts=contract_policy_parts(q)
            self.assertEqual(len(parts),2)
            roles=["contract","policy"]
            c=coverage(parts,[A,B,P],roles)
            self.assertEqual(c["status"],"sufficient")
            self.assertEqual(c["groups"][1]["supporting_ids"],["p"])
            self.assertEqual(coverage(parts,[A,B],roles)["status"],"partial")
            self.assertEqual(coverage(parts,[P],roles)["status"],"partial")
            ordered=mmr_order([B,P,A],parts,roles=roles)
            self.assertIn("p",[x["vector_id"] for x in ordered[:2]])
        self.assertEqual(coverage(contract_policy_parts(EXACT),[B,P],["contract","policy"])["status"],"partial")
        self.assertEqual(linked_policy_ids(A),[])
        self.assertEqual(linked_policy_ids(P),[])
    def test_scope_not_inferred(self):
        fake={"vector_id":"f","document_id":"f","title":"Notes","content":"Supplier contract CON-2026-001 requires security audit. Cybersecurity policy POL-SEC-009 requires security audit."}
        self.assertEqual(coverage(contract_policy_parts(EXACT),[fake],["contract","policy"])["covered_groups"],0)
        self.assertEqual(make_plan("Find CON-2026-001").strategy,Strategy.lexical)
        self.assertEqual(contract_policy_parts("Which supplier contracts are governed by POL-SEC-009?"),[])

    def test_evidence_minimization_not_privacy_filter(self):
        private_demo={"vector_id":"noise","document_id":"noise","title":"Employee contact list",
                      "content":"Employee: Fictional Person\nEmail: staff@example.invalid\nContract Reference: CON-2026-001"}
        irrelevant={"vector_id":"other","document_id":"other","title":"Contract list","content":"Contract ID: CON-2026-006\nPayment terms: Net 30"}
        relevant_sensitive=dict(A,content=A["content"]+"\nEmail: staff@example.invalid")
        q=contract_policy_parts(QUERY)
        self.assertEqual(relevant_compound_rows([private_demo,A,P,B,irrelevant],q,["contract","policy"]),[A,P,B])
        # Do not strip or silently exclude sensitive relevant evidence.
        self.assertEqual(relevant_compound_rows([relevant_sensitive],q,["contract","policy"]),[relevant_sensitive])
        self.assertEqual(relevant_compound_rows([private_demo],q,None),[private_demo])
