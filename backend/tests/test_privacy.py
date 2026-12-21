import json,os,unittest
from unittest.mock import patch
from app.privacy import Hit,rule_hits,redact,detect_many,outbound_check,PrivacyError,TYPES,MAX_CHARS
from app.llm import Config,Gateway,Provider,ProviderError

class PrivacyTests(unittest.TestCase):
    def test_rules_and_mask(self):
        text="Email staff@example.invalid. Phone: +91 00000 12345. National ID: DEMO-12345. Bank account: 000012345678. Card 4111 1111 1111 1111. Employee ID: EMP-TEST42."
        with patch.dict(os.environ,{"PII_CUSTOM_LABELS":"employee id"}):
            hits=rule_hits(text)
        self.assertEqual({h.kind for h in hits},set(TYPES)-{"person"})
        masked=redact(text,hits)
        for h in hits:self.assertNotIn(text[h.start:h.end],masked)
        self.assertIn("Email [REDACTED:email].",masked)
        self.assertEqual(redact("abcdefgh",[Hit(0,4,"email"),Hit(3,7,"person")]),"[REDACTED:email+person]h")
    def test_negatives_and_configuration(self):
        self.assertEqual(rule_hits("Contract CON-2026-001 expires 2027-01-01. Revenue INR 1200000. Invalid card 4111 1111 1111 1112."),[])
        self.assertEqual(rule_hits("staff@example.invalid",("phone",)),[])
        with patch.dict(os.environ,{"PII_CUSTOM_LABELS":"[bad]"}):
            with self.assertRaisesRegex(PrivacyError,"privacy_configuration_invalid"):rule_hits("Anything")
    def test_bounded_and_fail_closed(self):
        with self.assertRaisesRegex(PrivacyError,"privacy_scope_exceeds_limit"):detect_many(["x"*(MAX_CHARS+1)])
        with patch("app.privacy.pipeline",side_effect=RuntimeError("raw error")):
            with self.assertRaisesRegex(PrivacyError,"privacy_detector_unavailable"):outbound_check("system","ordinary question",{})
    def test_json_escaped_data_and_no_transport_or_fallback(self):
        cfg=Config(provider="groq",model="openai/gpt-oss-120b",key="test",endpoint="")
        with patch.dict(os.environ,{"LLM_FALLBACK_ENABLED":"true","LLM_FALLBACK_API_KEY":"test"}):
            with patch("app.llm.request") as transport:
                gateway=Gateway(cfg)
                with self.assertRaisesRegex(ProviderError,"privacy_sensitive_data_detected"):
                    gateway.generate("system",r'{"query":"Contact staff\u0040example.invalid"}',{},None,lambda _:self.fail("Budget reserved"))
                transport.assert_not_called()
                self.assertEqual(len(gateway.attempts),1)
                self.assertEqual(gateway.attempts[0]["status"],"privacy_sensitive_data_detected")
    def test_clean_transport_and_local_boundary(self):
        cfg=Config(provider="groq",model="openai/gpt-oss-120b",key="test",endpoint="")
        response={"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}
        with patch("app.privacy.detect_many",return_value=[[]]),patch("app.llm.request",return_value=response) as transport:
            raw,_=Provider(cfg).generate("system","ordinary question",{},None,lambda:None)
            self.assertEqual(raw,"{}");transport.assert_called_once()
        local=Config(provider="openai_compatible",model="local-model",endpoint="http://localhost:8080",external=False,key="")
        with patch("app.privacy.outbound_check",side_effect=AssertionError("Local boundary changed")),patch("app.llm.request",return_value=response):
            raw,_=Provider(local).generate("system","staff@example.invalid",{},None,lambda:None)
            self.assertEqual(raw,"{}")
    def test_real_name_model(self):
        text="Alice Morgan spoke with Daniel Rivera."
        hits=detect_many([text])[0]
        self.assertIn(("person","Alice Morgan"),[(h.kind,text[h.start:h.end]) for h in hits])
        self.assertNotIn("Alice Morgan",redact(text,hits))

if __name__=="__main__":unittest.main()
