import os,unittest
from unittest.mock import patch
from app.llm import Config,Provider,ProviderError,Gateway

def groq():
    return Config(provider="groq",model="openai/gpt-oss-120b",key="test-key",endpoint="",external=True,
                  max_context=32768,max_output=2048,daily_limit=80,streaming=False)

class GatewayTests(unittest.TestCase):
    def test_groq_payload(self):
        with patch("app.llm.request",return_value={"choices":[{"finish_reason":"stop","message":{"content":'{"ok":true}'}}],"usage":{"total_tokens":100}}) as req:
            raw,usage=Provider(groq()).generate("Return JSON","Question",{"type":"object"},None,lambda:None)
            self.assertEqual(raw,'{"ok":true}')
            self.assertEqual(usage["total_tokens"],100)
            self.assertEqual(req.call_args.args[1],"/chat/completions")
            self.assertEqual(req.call_args.args[2]["response_format"]["type"],"json_schema")
            self.assertEqual(req.call_args.args[2]["reasoning_effort"],"low")
        with self.assertRaises(ProviderError):
            Config(provider="groq",endpoint="https://wrong.example",key="test-key")
    def test_groq_closed_excerpt_schema_uses_strict_mode(self):
        from app.excerpt_grounding import schema_for
        schema=schema_for({"S1":{"evidence_id":"E-test","quote":"Original source."}})
        response={"choices":[{"finish_reason":"stop","message":{"content":'{"status":"insufficient_evidence","claims":[]}'}}]}
        with patch("app.llm.request",return_value=response) as req:
            Provider(groq()).generate("Return JSON","Question",schema,None,lambda:None)
            fmt=req.call_args.args[2]["response_format"]["json_schema"]
            self.assertTrue(fmt["strict"])
            self.assertEqual(fmt["schema"],schema)
    def test_fallback_is_explicit_and_budget_callback_matches(self):
        with patch.dict(os.environ,{"LLM_FALLBACK_ENABLED":"true","LLM_FALLBACK_API_KEY":"backup-test-key"}):
            seen=[]
            def generate(self,system,prompt,schema,cancel,before,*,server_excerpt_ids=False):
                before()
                if self.cfg.provider=="groq":raise ProviderError("daily_limit")
                return "{}",{}
            with patch.object(Provider,"generate",generate):
                g=Gateway(groq())
                _,usage=g.generate("s","p",{},None,lambda cfg:seen.append(cfg.provider))
            self.assertEqual(seen,["groq","gemini"])
            self.assertEqual(usage["provider"],"gemini")
    def test_no_fallback_on_invalid_credentials_or_scope(self):
        with patch.dict(os.environ,{"LLM_FALLBACK_ENABLED":"true","LLM_FALLBACK_API_KEY":"backup-test-key"}):
            g=Gateway(groq())
            with patch.object(Provider,"generate",side_effect=ProviderError("invalid_credentials")) as fake:
                with self.assertRaises(ProviderError):g.generate("s","p",{},None,lambda cfg:None)
                self.assertEqual(fake.call_count,1)
            with patch.object(Provider,"generate",side_effect=PermissionError("scope changed")) as fake:
                with self.assertRaises(PermissionError):g.generate("s","p",{},None,lambda cfg:None)
                self.assertEqual(fake.call_count,1)
    def test_disabled_fallback(self):
        with patch.dict(os.environ,{"LLM_FALLBACK_ENABLED":"false","LLM_FALLBACK_API_KEY":"backup-test-key"}):
            self.assertIsNone(Gateway(groq()).backup)
