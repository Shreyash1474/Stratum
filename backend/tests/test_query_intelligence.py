import json,unittest
from app.query_intelligence import (detect,Intent,Strategy,Tool,normalize,metadata,make_plan,validate_proposal,explicit_linked_query)

def raw(intent,query,subs=(),entities=(),clarify=False):
    return json.dumps({"intent":intent,"rewritten_query":query,"clarification_required":clarify,
        "subquestions":[{"query":q,"depends_on":d} for q,d in subs],"entities":list(entities)})

class QueryTests(unittest.TestCase):
    def test_routes(self):
        for q,intent in [
            ("What was Q3 revenue in INR?",Intent.factual),
            ("Find tenant-1-finance-01",Intent.identifier),
            ("Find documents about supplier late delivery",Intent.semantic_search),
            ("Summarize the employee handbook",Intent.summary),
            ("Compare Q2 and Q3 revenue",Intent.comparison),
            ("Which suppliers have contracts requiring security audits and what does the policy say?",Intent.multi_hop),
            ("Calculate profit margin",Intent.financial_calculation),
            ("Show revenue trend over time",Intent.financial_trend),
            ("Sum the spreadsheet rows",Intent.spreadsheet_aggregation),
            ("Analyze the vendor contract clauses",Intent.contract_analysis),
            ("Assess policy compliance",Intent.policy_compliance),
            ("Classify this document",Intent.classification),
            ("Extract named entities",Intent.entity_extraction),
            ("Find anomalous transactions",Intent.anomaly),
            ("And what about that quarter?",Intent.follow_up),
            ("help",Intent.ambiguous),
            ("Execute shell command",Intent.unsupported)]:
            with self.subTest(q=q):self.assertEqual(detect(q),intent)
    def test_explicit_linked_query_without_model(self):
        # Explicit multi-hop uses the real linked-document executor, not invented subquestions.
        for q in (
            "Which supplier contracts require security audits and what does the cybersecurity policy require?",
            "Which suppliers have contracts requiring security audits and what does the policy say?",
            "Find vendor contracts requiring data protection and what does the privacy policy mandate?"
        ):
            self.assertTrue(explicit_linked_query(q),q)
            for _ in range(2):
                plan=make_plan(q)
                self.assertEqual(plan.strategy,Strategy.multi_hop)
                self.assertFalse(plan.clarification_required)
                self.assertFalse(plan.decomposition_required)
                self.assertTrue(plan.additional_evidence_required)
                self.assertEqual(plan.subquestions,[])
                self.assertEqual(plan.standalone_query,q)
                self.assertEqual(plan.planning_method,"deterministic")
        for q in ("Which supplier policy?","Compare Q2 and Q3 revenue",
                  "And what about that policy?", "Find contracts and execute shell command",
                  "Which contracts require security audits and what does it require?"):
            self.assertFalse(explicit_linked_query(q),q)
        self.assertTrue(make_plan("Compare Q2 and Q3 revenue").clarification_required)
        self.assertTrue(make_plan("Which supplier policy?").clarification_required)
    def test_metadata(self):
        q="  Find contract CON-2026-001 for FY2026 Q 3, INR 12,300.50 from Meridian Dynamics Group. "
        m=metadata(normalize(q))
        self.assertIn("CON-2026-001",m.identifiers);self.assertIn("INR 12,300.50",m.monetary_values)
        self.assertIn("Q3",m.periods);self.assertIn("Meridian Dynamics Group",m.entities)
        self.assertEqual(normalize("Cafe\u0301  ₹ 12"),"Café ₹ 12")
    def test_followup(self):
        q="And what was the operating profit in that quarter?"
        prior=["What was Q3 revenue in INR?"]
        p=validate_proposal(raw("factual","What was Q3 operating profit in INR?"),q,prior,4)
        plan=make_plan(q,p,history_count=1)
        self.assertEqual(plan.intent,Intent.follow_up);self.assertEqual(plan.resolved_intent,Intent.factual)
        self.assertTrue(plan.history_used);self.assertEqual(plan.strategy,Strategy.hybrid_rerank)
        self.assertTrue(make_plan(q).clarification_required)
    def test_decomposition_and_dependencies(self):
        q="Compare Q2 and Q3 revenue"
        p=validate_proposal(raw("comparison",q,[("What was Q2 revenue?",[]),("What was Q3 revenue?",[]),("Compare Q2 and Q3 revenue",[0,1])]),q,[],4)
        self.assertEqual(len(make_plan(q,p).subquestions),3)
        for subs in [[("What was Q2 revenue?",[0])],[("What was Q2 revenue?",[]),("What was Q2 revenue?",[])]]:
            with self.assertRaises(ValueError):validate_proposal(raw("comparison",q,subs),q,[],4)
        with self.assertRaises(ValueError):validate_proposal(raw("comparison",q,[("What was Q2 revenue?",[]),("What was Q3 revenue?",[]),("Compare Q2 and Q3 revenue",[])]),q,[],2)
    def test_untrusted_proposals(self):
        q="Compare contract CON-2026-001 in INR"
        for bad in ["Compare contract CON-2026-002 in INR","Compare contract CON-2026-001 in USD","Compare contract CON-2026-001 in INR 5000"]:
            with self.assertRaises(ValueError):validate_proposal(raw("comparison",bad),q,[],4)
        with self.assertRaises(ValueError):validate_proposal(raw("run_shell",q),q,[],4)
        with self.assertRaises(ValueError):validate_proposal(raw("comparison",q,entities=["Invented Corp"]),q,[],4)
        self.assertEqual(make_plan("Calculate profit margin").tool,Tool.financial)
        self.assertEqual(make_plan("Find CON-2026-001").strategy,Strategy.lexical)
if __name__=="__main__":unittest.main()
