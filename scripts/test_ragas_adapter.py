"""API-contract tests; mocked transport only, never report mocked scores."""
import json
import copy
import sys
from pathlib import Path
import unittest
from pydantic import BaseModel
from langchain_core.prompt_values import StringPromptValue
from ragas_adapter import Budget, BridgeError, JudgeLLM, LocalEmbeddings, metrics_for, inventory, schema_for, structured_input, NAMES, Faithfulness, ResponseRelevancy, LLMContextPrecisionWithReference, LLMContextRecall, AnswerCorrectness

class Output(BaseModel):
    label:int

class Input(BaseModel):
    text:str

class Prompt:
    instruction="Choose label"
    output_model=Output
    input_model=Input
    def to_string(self,data):return self.instruction+"\nInput: "+data.model_dump_json()


class AdapterTests(unittest.TestCase):
    def test_actual_metric_inventory(self):
        budget=Budget(10,"groq")
        def no_call(msg):raise AssertionError("Unexpected transport")
        llm=JudgeLLM(no_call,budget)
        emb=LocalEmbeddings(no_call,budget,384)
        ms=metrics_for(llm,emb)
        self.assertEqual(tuple(inventory(ms)),NAMES)
        for metric in ms:
            for p in metric.get_prompts().values():
                self.assertEqual(p.examples,[])
                self.assertEqual(schema_for(p.output_model)["type"],"object")
        self.assertEqual(budget.calls,[])
    def test_output_validation_budget_and_n(self):
        def call(msg):return {"outcome":"pass","output":{"label":2},"requests":1,"usage":{}}
        budget=Budget(2,"groq")
        llm=JudgeLLM(call,budget)
        llm.prompts=[Prompt()]
        result=llm.generate_text(StringPromptValue(text=Prompt().to_string(Input(text="trial"))),n=2)
        self.assertEqual([json.loads(x.text) for x in result.generations[0]],[{"label":2},{"label":2}])
        self.assertEqual(budget.reserved,2)
        with self.assertRaises(BridgeError):llm.generate_text(StringPromptValue(text=Prompt().to_string(Input(text="trial"))))
        with self.assertRaises(BridgeError):llm.generate_text(StringPromptValue(text="Unknown prompt"))
    def test_privacy_error_retained(self):
        b=Budget(3,"groq")
        with self.assertRaisesRegex(BridgeError,"privacy_sensitive_data_detected"):
            b.invoke(lambda m:{"outcome":"error","requests":0,"error":"privacy_sensitive_data_detected"},{"instruction":"test"},{"type":"object"})
        self.assertEqual(b.reserved,0)
    def test_rate_limit_stops_before_another_request(self):
        b=Budget(10,"groq")
        calls=[]
        def f(m):
            calls.append(m)
            return {"outcome":"error","requests":1,"error":"rate_limited"}
        for _ in range(2):
            with self.assertRaisesRegex(BridgeError,"rate_limited"):
                b.invoke(f,{"instruction":"test"},{})
        self.assertEqual(len(calls),1)
        self.assertEqual(b.reserved,1)
        self.assertEqual(b.halt_reason,"rate_limited")

    def test_unknown_accounting_stops(self):
        b=Budget(3,"groq")
        with self.assertRaises(BridgeError):b.invoke(lambda m:{},{"instruction":"test"},{})
        self.assertTrue(b.uncertain)
        with self.assertRaises(BridgeError):b.invoke(lambda m:None,{"instruction":"test"},{})
    def test_actual_template_roundtrip_and_static_allowlist(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
        from app.ragas_bridge import validate_request
        seen=0
        for metric in (Faithfulness(),ResponseRelevancy(),LLMContextPrecisionWithReference(),LLMContextRecall(),AnswerCorrectness()):
            for prompt in metric.get_prompts().values():
                p=copy.deepcopy(prompt)
                self.assertTrue(p.examples)
                data=p.examples[0][0]
                p.examples=[]
                rendered=p.to_string(data)
                extracted=structured_input(p,rendered)
                msg={**extracted,"schema":schema_for(p.output_model)}
                system,user,_=validate_request(msg)
                self.assertEqual(dict(zip(extracted["fields"],json.loads(user))),data.model_dump(mode="json"))
                self.assertIn(p.instruction,system)
                with self.assertRaises(BridgeError):structured_input(p,rendered+"tampered")
                with self.assertRaises(ValueError):validate_request({**msg,"instruction":p.instruction+"tampered"})
                with self.assertRaises(ValueError):validate_request({**msg,"fields":["untrusted"]*len(msg["fields"])})
                seen+=1
        self.assertEqual(seen,7)
    def test_embeddings_mode(self):
        calls=[]
        def f(m):
            calls.append(m)
            return {"vectors":[[1.0,0.0] for _ in m["texts"]]}
        b=Budget(3,"groq")
        emb=LocalEmbeddings(f,b,2)
        self.assertEqual(emb.embed_query("q"),[1.0,0.0])
        self.assertEqual(emb.embed_documents(["d"]),[[1.0,0.0]])
        self.assertEqual([c["query"] for c in calls],[True,False])
        self.assertEqual(b.reserved,0)

if __name__=="__main__":unittest.main()
