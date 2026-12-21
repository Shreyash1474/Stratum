import unittest
from app.workflow_trace import summary,NODES

class TraceTests(unittest.TestCase):
    def sample(self):
        return {"trace":[{"node":n,"elapsed_ms":i,"secret":"never persist"} for i,n in enumerate(NODES)],
                "graph_steps":4,"tool_calls":1,"budgets":{"max_steps":20,"max_tool_calls":1,"max_seconds":90,"concurrent_requests_per_process":2},
                "result":{"content":"private data"},"query":"private query"}
    def test_allowlisted(self):
        value=summary(self.sample())
        self.assertEqual([x["node"] for x in value["nodes"]],list(NODES))
        self.assertNotIn("private",str(value))
        self.assertNotIn("secret",str(value))
    def test_bad_trace(self):
        for node,time in [("unknown",1),("validate_tool",float("nan")),("validate_tool",-1)]:
            data=self.sample();data["trace"][1]={"node":node,"elapsed_ms":time}
            with self.assertRaises(ValueError):summary(data)
