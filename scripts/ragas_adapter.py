"""RAGAS 0.2.15 adapters; no direct provider clients or credentials."""
import os
os.environ["RAGAS_DO_NOT_TRACK"]="true"
os.environ["LANGCHAIN_TRACING_V2"]="false"
os.environ["LANGSMITH_TRACING"]="false"
os.environ["HF_HUB_OFFLINE"]="1"
os.environ["TRANSFORMERS_OFFLINE"]="1"

import asyncio
import copy
import hashlib
import json
import math
from importlib.metadata import version
from langchain_core.outputs import Generation, LLMResult
from ragas.llms import BaseRagasLLM
from ragas.embeddings import BaseRagasEmbeddings
from ragas.run_config import RunConfig
from ragas.metrics import Faithfulness, ResponseRelevancy, LLMContextPrecisionWithReference, LLMContextRecall, AnswerCorrectness

PIN="0.2.15"
if version("ragas")!=PIN:raise RuntimeError("RAGAS version mismatch")
NAMES=("faithfulness","answer_relevancy","llm_context_precision_with_reference","context_recall","answer_correctness")

def checksum(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def schema_for(model):
    # Inline local Pydantic references; preserve actual validation shape.
    root=model.model_json_schema()
    defs=root.get("$defs",{})
    def expand(v,stack=()):
        if isinstance(v,list):return [expand(x,stack) for x in v]
        if not isinstance(v,dict):return v
        if "$ref" in v:
            key=v["$ref"].removeprefix("#/$defs/")
            if key not in defs or key in stack:raise ValueError("Unsupported schema reference")
            return {**expand(defs[key],stack+(key,)),**expand({k:x for k,x in v.items() if k!="$ref"},stack)}
        return {k:expand(x,stack) for k,x in v.items() if k not in ("$defs","title")}
    return expand(root)

class BridgeError(RuntimeError):pass

class Budget:
    def __init__(self,limit,provider):
        self.limit=limit;self.provider=provider;self.calls=[];self.embeddings=[];self.reserved=0
        self.uncertain=False
        self.halt_reason=None
    def invoke(self,bridge,prompt,schema):
        # Bound uncertain transport outcomes, even when accounting cannot be read.
        bound=2 if self.provider=="gemini" else 1
        if self.halt_reason:raise BridgeError(self.halt_reason)
        if self.uncertain or self.reserved+bound>self.limit:
            self.halt_reason="experiment_budget"
            raise BridgeError(self.halt_reason)
        record={"prompt_sha256":checksum(prompt),"schema_sha256":checksum(schema),"requests":None}
        self.calls.append(record)
        try:r=bridge({"op":"judge",**prompt,"schema":schema})
        except Exception:
            self.uncertain=True;raise BridgeError("bridge_transport") from None
        requests=r.get("requests")
        if type(requests) is not int or not 0<=requests<=bound:
            self.uncertain=True;record["error"]="unknown_accounting";raise BridgeError("unknown_accounting")
        self.reserved+=requests;record["requests"]=requests
        record["usage"]=r.get("usage",{})
        if r.get("outcome")!="pass":
            record["error"]=r.get("error","bridge_error")
            if record["error"] in {"rate_limited","daily_limit"}:self.halt_reason=record["error"]
            raise BridgeError(record["error"])
        return r["output"]

def structured_input(template,rendered):
    """Recover exactly the validated input from the real RAGAS rendering.

    Match the complete round-trip, not just an arbitrary JSON substring.
    This also rejects repair prompts or injected additions.
    """
    if not isinstance(rendered,str) or len(rendered)>24000:
        raise BridgeError("invalid_ragas_rendering")
    decoder=json.JSONDecoder()
    matches=[]
    fields=set(template.input_model.model_fields)
    for index,char in enumerate(rendered):
        if char!="{":continue
        try:
            raw,_=decoder.raw_decode(rendered[index:])
            if not isinstance(raw,dict) or set(raw)!=fields:continue
            data=template.input_model.model_validate(raw)
            if template.to_string(data)!=rendered:continue
            matches.append(data.model_dump(mode="json"))
        except (ValueError,TypeError):
            continue
    if len(matches)!=1:raise BridgeError("ragas_input_roundtrip")
    values=matches[0]
    return {"instruction":template.instruction,"fields":list(values),"values":list(values.values())}

class JudgeLLM(BaseRagasLLM):
    def __init__(self,bridge,budget):
        super().__init__(run_config=RunConfig(max_retries=1,max_workers=1,timeout=180))
        self.bridge=bridge;self.budget=budget;self.prompts=[]
        self.multiple_completion_supported=True
    def bind_prompts(self,metric):
        self.prompts=list(metric.get_prompts().values())
    def generate_text(self,prompt,n=1,temperature=None,stop=None,callbacks=None):
        if type(n) is not int or not 1<=n<=3 or stop:raise BridgeError("unsupported_generation")
        rendered=prompt.to_string()
        lead=rendered.lstrip()
        if lead.startswith("Instruction:"):lead=lead[len("Instruction:"):].lstrip()
        matches=[p for p in self.prompts if lead.startswith(p.instruction.strip())]
        if len(matches)!=1:raise BridgeError("unrecognized_ragas_prompt")
        template=matches[0];model=template.output_model;schema=schema_for(model)
        structured=structured_input(template,rendered)
        generations=[]
        for _ in range(n):
            returned=self.budget.invoke(self.bridge,structured,schema)
            # Validate real provider output; never substitute fabricated claims.
            try:validated=model.model_validate(returned)
            except Exception:raise BridgeError("ragas_output_validation") from None
            generations.append(Generation(text=validated.model_dump_json()))
        return LLMResult(generations=[generations])
    async def agenerate_text(self,prompt,n=1,temperature=None,stop=None,callbacks=None):
        # No independent transports or concurrency; calls are bounded and serial.
        return self.generate_text(prompt,n,temperature,stop,callbacks)
    def is_finished(self,response):
        return bool(response.generations) and all(g.text for row in response.generations for g in row)

class LocalEmbeddings(BaseRagasEmbeddings):
    def __init__(self,bridge,budget,dimension):
        super().__init__()
        self.set_run_config(RunConfig(max_retries=1,max_workers=1,timeout=180))
        self.bridge=bridge;self.budget=budget;self.dimension=dimension
    def encode(self,texts,query):
        out=[]
        for i in range(0,len(texts),8):
            batch=texts[i:i+8]
            result=self.bridge({"op":"embed","texts":batch,"query":query})
            vectors=result["vectors"]
            if len(vectors)!=len(batch) or any(len(v)!=self.dimension or not all(math.isfinite(x) for x in v) or abs(math.sqrt(sum(x*x for x in v))-1)>0.01 for v in vectors):raise BridgeError("embedding_shape")
            self.budget.embeddings.append({"count":len(batch),"query":query})
            out.extend(vectors)
        return out
    def embed_documents(self,texts):return self.encode(texts,False)
    def embed_query(self,text):return self.encode([text],True)[0]
    async def aembed_documents(self,texts):return self.embed_documents(texts)
    async def aembed_query(self,text):return self.embed_query(text)

def metrics_for(llm,emb):
    metrics=[Faithfulness(llm=llm),ResponseRelevancy(llm=llm,embeddings=emb),
             LLMContextPrecisionWithReference(llm=llm),LLMContextRecall(llm=llm),
             AnswerCorrectness(llm=llm,embeddings=emb)]
    for m in metrics:
        # Upstream examples include real person names. Use the actual RAGAS
        # metrics and instructions, with a versioned no-example configuration.
        prompts=copy.deepcopy(m.get_prompts())
        for p in prompts.values():p.examples=[]
        m.set_prompts(**prompts)
        m.init(RunConfig(max_retries=1,max_workers=1,timeout=180))
    if tuple(m.name for m in metrics)!=NAMES:raise RuntimeError("Metric names changed")
    return metrics

def inventory(metrics):
    return {m.name:{"class":type(m).__name__,"prompts":{k:{"instruction_sha256":checksum(p.instruction),"schema_sha256":checksum(schema_for(p.output_model)),"examples":len(p.examples)} for k,p in m.get_prompts().items()}} for m in metrics}
