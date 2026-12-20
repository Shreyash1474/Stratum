"""Real LangGraph routing with isolated workers; live acceptance is separate."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from app.agent_graph import AgentRequest,run,Budget
from app.tool_registry import ToolError

class GraphTests(unittest.TestCase):
    def user(self):return {"organization_id":uuid4(),"user_id":uuid4(),"role":"member"}
    def test_routes_and_isolation(self):
        user=self.user()
        with patch("app.agent_graph.require_membership"),patch("app.agent_graph.execute",return_value={"value":"12"}) as tool:
            r=run(user,AgentRequest(route="tool",tool={"name":"document_metadata","arguments":{"document_id":str(uuid4())}}))
            self.assertEqual(r["tool_calls"],1)
            self.assertEqual([n["node"] for n in r["trace"]],["authorize","validate_tool","execute_tool","finalize"])
            self.assertEqual(tool.call_args.args[0],user)
            r2=run(user,AgentRequest(route="knowledge",query="What is revenue?"),
                knowledge_worker=lambda *a,**kw:{"status":"insufficient_evidence","citations":[]})
            self.assertEqual(r2["tool_calls"],0)
            self.assertNotEqual(r["execution_id"],r2["execution_id"])
    def test_unknown_tool_and_deadline(self):
        with patch("app.agent_graph.require_membership"):
            with self.assertRaises(ToolError):
                run(self.user(),AgentRequest(route="tool",tool={"name":"python","arguments":{}}))
        budget=Budget(0)
        self.assertTrue(budget.is_set())
        with self.assertRaises(ToolError):budget.check()
