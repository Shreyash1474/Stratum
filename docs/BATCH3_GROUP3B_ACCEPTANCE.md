# Group 3B Final Acceptance

Status: PASSED

- Advanced retrieval acceptance passed.
- Four paired retrieval questions achieved Recall@5 = 1.0.
- Access control and corrective retrieval verified.
- Groq GPT-OSS 120B primary inference verified.
- Explicit linked-question deterministic routing verified.
- Server-owned excerpt citations verified.
- Two consecutive live multi-hop generation runs passed.
- Both runs succeeded on the first attempt.
- Zero validation errors in both runs.
- Token usage: 719 and 749.
- Both linked documents cited and citation previews verified.

Limitations:
- Small fictional evaluation corpus.
- Gemini fallback unit-tested, not live-verified.
- HyDE and optional model-assisted assessment not live-verified.
- Semantic entailment is not guaranteed by excerpt validation.
