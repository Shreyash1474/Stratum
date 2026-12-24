"""Frozen prompt inventory: checksum actual templates and schema/callsite source."""
import ast
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"backend/app"
sys.path.insert(0,str(ROOT/"backend"))
from app.semantic_judge import PROMPTS,schema_for_variant,digest

def sha(s):return hashlib.sha256(s.encode()).hexdigest()

SPECS=[
    ("query-planning","classification, rewriting and decomposition","query_intelligence.py","SYSTEM","PROPOSAL_SCHEMA","query and prior user questions","conditional"),
    ("grounded-generation","legacy quote-based grounded answer","grounding.py","SYSTEM","SCHEMA","question and authorized evidence","provider-dependent"),
    ("excerpt-generation","server-owned citation IDs","excerpt_grounding.py","SYSTEM","schema_for","question and authorized excerpts","provider-dependent"),
    ("evidence-assessment","advisory evidence coverage","advanced_retrieval.py","Classify whether the supplied untrusted","MODEL_ASSESS_SCHEMA","query and authorized excerpts","opt-in"),
    ("hyde","hypothetical retrieval passage","advanced_retrieval.py","Generate only a short hypothetical","HYDE_SCHEMA","query","opt-in"),
    ("tool-selection","read-only tool proposal","agent_planner.py","Select one listed read-only tool","schema","request and available tools","opt-in"),
    ("clause-selection","contract extraction and policy comparison candidate selection","contract_intelligence.py","Classify candidate source lines","schema","candidate source lines","opt-in"),
]

def resolve(file,template,schema_name):
    text=(APP/file).read_text()
    tree=ast.parse(text)
    assignments=[n for n in ast.walk(tree) if isinstance(n,ast.Assign)]
    values=[n.value for n in assignments if any(isinstance(t,ast.Name) and t.id==template for t in n.targets)]
    if not values:values=[n for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith(template)]
    if len(values)!=1 or not isinstance(values[0],ast.Constant):raise ValueError("Template not unique: "+file)
    schemas=[n.value for n in assignments if any(isinstance(t,ast.Name) and t.id==schema_name for t in n.targets)]
    if not schemas:schemas=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==schema_name]
    if len(schemas)!=1:raise ValueError("Schema not unique: "+file)
    version=next((n.value.value for n in assignments if any(isinstance(t,ast.Name) and t.id=="PROMPT_VERSION" for t in n.targets) and isinstance(n.value,ast.Constant)),None)
    if file=="contract_intelligence.py":version="clause-candidate-v1"
    return values[0].value,ast.dump(schemas[0],include_attributes=False),version,sha(text)

def build():
    items=[]
    for pid,purpose,file,template,sch,inp,active in SPECS:
        system,shape,version,module=resolve(file,template,sch)
        checksum=sha(system)
        items.append({"prompt_id":pid,"version":version or "source-"+checksum[:12],"purpose":purpose,"template_sha256":checksum,
            "output_schema_source_sha256":sha(shape),"source_module_sha256":module,"source_file":"backend/app/"+file,"input_contract":inp,
            "status":active,"model_configuration":"runtime provider config; exact model recorded in evaluation run","cataloged_at":"2026-12-24"})
    for v,prompt in PROMPTS.items():
        items.append({"prompt_id":"semantic-judge","version":v,"purpose":"structured claim and answer judging","template_sha256":sha(prompt),
                      "output_schema_source_sha256":digest(schema_for_variant(v)),"source_module_sha256":sha((APP/"semantic_judge.py").read_text()),
                      "source_file":"backend/app/semantic_judge.py","input_contract":"archived synthetic question, answer, context, reference facts and citations",
                      "status":"evaluation-only","model_configuration":"runtime explicit judge model or configured generation model","cataloged_at":"2026-12-24"})
    return {"schema_version":1,"prompts":items,"limitations":"Source checksums include dynamic schema and module revision, not a claim of immutable production routing. Historical prompts remain in Git; judge variants selected only for evaluation."}

if __name__=="__main__":
    path=ROOT/"evaluation/prompt_catalog_v2.json"
    data=build()
    if sys.argv[1:]==["--write"]:
        if path.exists():raise SystemExit("Create a new version instead of overwriting a frozen catalog")
        path.write_text(json.dumps(data,indent=2)+"\n")
    else:
        if json.loads(path.read_text())!=data:raise SystemExit("Prompt source differs from frozen catalog; version change required")
        print("PASS: frozen prompt catalog",len(data["prompts"]),"entries")
