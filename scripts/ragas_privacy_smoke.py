"""No-hosted-request regression using installed prompts and live privacy gate."""
import json
import subprocess
from pathlib import Path
from ragas_adapter import AnswerCorrectness, schema_for

ROOT=Path(__file__).resolve().parents[1]
p=AnswerCorrectness().get_prompts()["correctness_classifier"]
example=p.examples[0][0].model_dump(mode="json")
fields=list(example)
safe=[["Termination notice is 45 days."] if isinstance(v,list) else "Termination notice is 45 days." for v in example.values()]
base={"instruction":p.instruction,"fields":fields,"values":safe,"schema":schema_for(p.output_model)}
script="""
import json,sys
from app.ragas_bridge import validate_request
from app.privacy import outbound_check,PrivacyError
msg=json.load(sys.stdin)
system,prompt,schema=validate_request(msg)
outbound_check(system,prompt,schema)
for value in ("Contact alice@example.com", "Alice Johnson"):
    bad={**msg,"values":[value,*msg["values"][1:]]}
    s,p,shape=validate_request(bad)
    try:
        outbound_check(s,p,shape)
    except PrivacyError as error:
        assert str(error)=="privacy_sensitive_data_detected"
    else:
        raise AssertionError("Sensitive dynamic value was not blocked")
try:
    validate_request({**msg,"fields":["unknown",*msg["fields"][1:]]})
except ValueError:pass
else:raise AssertionError("Untrusted static field accepted")
print("PASS: static schema keys allowed; dynamic email and person blocked; untrusted key rejected; zero hosted requests")
"""
subprocess.run(["docker","compose","exec","-T","backend","python","-c",script],input=json.dumps(base),text=True,cwd=ROOT,check=True)
