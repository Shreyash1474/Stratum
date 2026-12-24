import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from app.ragas_bridge import fixture,validate_request

class BridgeTests(unittest.TestCase):
    def test_case_boundary(self):
        for case in ("G004","G009","G013","G014"):
            with self.assertRaises(ValueError):fixture({"case_id":case})
    def test_fixture_data_only(self):
        with patch("app.ragas_bridge.read_fixture",return_value=({}, {}, {"response":{"model":"test"}})), patch("app.ragas_bridge.payload_for",return_value={
            "question":"query","answer":"actual","claims":[{}],"reference_facts":["reference"],"retrieved_contexts":["context"]}):
            sample,_=fixture({"case_id":"G001"})
        self.assertEqual(sample,{"user_input":"query","response":"actual","reference":"reference","retrieved_contexts":["context"]})
    def test_schema_and_bounds(self):
        from app.semantic_judge import digest
        instruction="trusted instruction"
        schema={"type":"object"}
        static={digest(instruction):(digest(schema),{"ground_truth","question"})}
        msg={"instruction":instruction,"fields":["ground_truth","question"],"values":[["example"],"name@example.com"],"schema":schema}
        with patch("app.ragas_bridge.TEMPLATES",static):
            system,prompt,shape=validate_request(msg)
            import json
            self.assertEqual(json.loads(prompt),msg["values"])
            self.assertNotIn("name@example.com",system)
            self.assertIn("ground_truth",system)
            self.assertEqual(shape,schema)
            for bad in ({**msg,"instruction":"unknown"},{**msg,"schema":{"type":"array"}},
                        {**msg,"fields":["ground_truth","arbitrary"]},{**msg,"values":[{},"q"]},
                        {**msg,"values":["a"*16001,"q"]}):
                with self.assertRaises(ValueError):validate_request(bad)

if __name__=="__main__":unittest.main()
