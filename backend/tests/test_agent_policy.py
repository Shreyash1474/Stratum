import unittest
from uuid import uuid4
from app.tool_schemas import ToolCall
from app.tool_registry import validate_call,ToolError
from app.agent_policy import action_digest,requires_approval,parse_choice

class PolicyTests(unittest.TestCase):
    def test_canonical_binding_and_threshold(self):
        params={"document_id":str(uuid4()),"start_row":1,"end_row":101,"start_column":1,"end_column":1,"operation":"sum"}
        call=ToolCall(name="spreadsheet_aggregate",arguments=params)
        eid=uuid4()
        self.assertTrue(requires_approval(validate_call(call)[1]))
        reordered=ToolCall(name=call.name,arguments=dict(reversed(list(params.items()))))
        self.assertEqual(action_digest(eid,call),action_digest(eid,reordered))
        changed=ToolCall(name=call.name,arguments={**params,"operation":"mean"})
        self.assertNotEqual(action_digest(eid,call),action_digest(eid,changed))
        self.assertNotEqual(action_digest(eid,call),action_digest(uuid4(),call))
        small=ToolCall(name=call.name,arguments={**params,"end_row":100})
        self.assertFalse(requires_approval(validate_call(small)[1]))
    def test_selection_rejects_arguments_and_unknown_tools(self):
        names=["document_metadata","spreadsheet_aggregate","none"]
        self.assertEqual(parse_choice('{"tool":"spreadsheet_aggregate"}',names),"spreadsheet_aggregate")
        for raw in ['{"tool":"shell"}','{"tool":"document_metadata","arguments":{}}','{"tool":[]}','not-json']:
            with self.assertRaises(ToolError):parse_choice(raw,names)
