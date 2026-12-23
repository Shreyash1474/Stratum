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
    def test_real_financial_quarter_and_server_source_ids(self):
        from app import excerpt_grounding as eg
        sources=[
            ("procedure-b.txt","Inventory reconciliation procedure. The reconciliation deadline is 14 days after month end."),
            ("procedure-a.txt","Inventory reconciliation procedure. The reconciliation deadline is 7 days after month end."),
            ("contract.txt","Contract ID: CON-2026-084\nSupplier agreement requires an independent security audit every quarter. Termination notice is 45 days."),
            ("policy.txt","Policy ID: POL-SEC-084\nVendor security policy requires encryption at rest. Audit evidence must be retained for 180 days."),
            ("finance.txt","Quarterly ledger. Q3 service revenue was INR 840000. Q3 operating expense was INR 510000."),
        ]
        evidence=[dict(evidence_id=f"E-{i}",title=title,version=1,content=content) for i,(title,content) in enumerate(sources)]
        for question,selected in [
            ("What was Q3 service revenue?",evidence[-1:]),
            ("What is the inventory reconciliation deadline? The procedure records may disagree.",evidence),
        ]:
            mapping=eg.excerpts(selected)
            prompt=eg.prompt_for(question,mapping)
            outbound_check(eg.SYSTEM,prompt,eg.schema_for(mapping),server_excerpt_ids=True)
            cfg=Config(provider="groq",model="openai/gpt-oss-120b",key="test",endpoint="")
            response={"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}
            with patch("app.llm.request",return_value=response) as transport:
                Gateway(cfg).generate(eg.SYSTEM,prompt,eg.schema_for(mapping),None,lambda _:None,server_excerpt_ids=True)
                transport.assert_called_once()
        # Outbound exemption does not change the original detector or redaction.
        source="Contact Q3 about the ledger."
        hit=Hit(8,10,"person","spacy")
        with patch("app.privacy.detect_many",return_value=[[hit]]):
            with self.assertRaisesRegex(PrivacyError,"privacy_sensitive_data_detected"):
                outbound_check("system",source,{})

    def test_excerpt_metadata_only_and_no_person_or_rule_bypass(self):
        from app import excerpt_grounding as eg
        mapping={"S1":{"title":"ledger","version":1,"quote":"S4","evidence_id":"E-test"}}
        schema=eg.schema_for(mapping)
        def mock_hits(parts):
            return [[Hit(0,2,"person","spacy")] if p in {"S1","S4"} else [] for p in parts]
        with patch("app.privacy.detect_many",side_effect=mock_hits):
            with self.assertRaisesRegex(PrivacyError,"privacy_sensitive_data_detected"):
                outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),schema,server_excerpt_ids=True)
            mapping["S1"]["quote"]="ordinary data"
            outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),schema,server_excerpt_ids=True)
            with self.assertRaisesRegex(PrivacyError,"privacy_sensitive_data_detected"):
                outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),schema)
            mapping["S1"]["quote"]="Employee ID: Q3ABC"
            with patch.dict(os.environ,{"PII_CUSTOM_LABELS":"employee id"}):
                with self.assertRaisesRegex(PrivacyError,"privacy_sensitive_data_detected"):
                    outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),schema,server_excerpt_ids=True)
        mapping["S1"]["quote"]="Alice Morgan spoke with Daniel Rivera."
        with self.assertRaisesRegex(PrivacyError,"privacy_sensitive_data_detected"):
            outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),schema,server_excerpt_ids=True)
        with self.assertRaisesRegex(PrivacyError,"privacy_payload_invalid"):
            outbound_check(eg.SYSTEM,eg.prompt_for("Review ledger.",mapping),{},server_excerpt_ids=True)

    def test_quarter_context_is_narrow(self):
        from app.privacy import fiscal_quarter_false_positive
        for source,start,end,expected in [
            ("Q3 service revenue",0,2,True),
            ("Q3 operating expense",0,2,True),
            ("Contact Q3",8,10,False),
            ("Q3 Alice Morgan",0,15,False),
            ("Q3",0,2,False),
        ]:
            self.assertEqual(fiscal_quarter_false_positive(source,Hit(start,end,"person","spacy")),expected)
        self.assertFalse(fiscal_quarter_false_positive("Q3 revenue",Hit(0,2,"custom_id","rule")))

    def test_real_name_model(self):
        text="Alice Morgan spoke with Daniel Rivera."
        hits=detect_many([text])[0]
        self.assertIn(("person","Alice Morgan"),[(h.kind,text[h.start:h.end]) for h in hits])
        self.assertNotIn("Alice Morgan",redact(text,hits))

if __name__=="__main__":unittest.main()
