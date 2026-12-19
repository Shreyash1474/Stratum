"""Bounded provider adapters. Credentials and raw provider errors never leave backend."""
import json,os,re,time
from urllib.parse import urlparse
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from dataclasses import dataclass,field

class ProviderError(RuntimeError):pass
class Cancelled(RuntimeError):pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

@dataclass
class Config:
    provider:str=field(default_factory=lambda:os.getenv("LLM_PROVIDER","disabled"))
    model:str=field(default_factory=lambda:os.getenv("LLM_MODEL","gemini-3.5-flash-lite"))
    endpoint:str=field(default_factory=lambda:os.getenv("LLM_ENDPOINT",""))
    key:str=field(default_factory=lambda:os.getenv("LLM_API_KEY",""),repr=False)
    max_context:int=field(default_factory=lambda:int(os.getenv("LLM_MAX_CONTEXT","8192")))
    max_output:int=field(default_factory=lambda:int(os.getenv("LLM_MAX_OUTPUT","1024")))
    timeout:int=field(default_factory=lambda:int(os.getenv("LLM_TIMEOUT","45")))
    retries:int=field(default_factory=lambda:int(os.getenv("LLM_RETRIES","1")))
    temperature:float=field(default_factory=lambda:float(os.getenv("LLM_TEMPERATURE","0.1")))
    top_p:float=field(default_factory=lambda:float(os.getenv("LLM_TOP_P","0.9")))
    daily_limit:int=field(default_factory=lambda:int(os.getenv("LLM_DAILY_REQUESTS","30")))
    streaming:bool=field(default_factory=lambda:os.getenv("LLM_PROVIDER_STREAM","false").lower()=="true")
    external:bool=field(default_factory=lambda:os.getenv("LLM_EXTERNAL","true").lower()=="true")
    def __post_init__(self):
        if self.provider not in {"disabled","gemini","openai_compatible","anthropic"}:raise ProviderError("invalid_configuration")
        if not 128<=self.max_output<=4096 or not self.max_output+512<=self.max_context<=32768 or not 5<=self.timeout<=120 or not 0<=self.retries<=2 or not 1<=self.daily_limit<=1000:
            raise ProviderError("invalid_configuration")
        if not 0<=self.temperature<=1 or not 0<self.top_p<=1 or not re.fullmatch(r"[A-Za-z0-9_./:-]{1,150}",self.model):raise ProviderError("invalid_configuration")
        if self.provider in {"gemini","anthropic"}:
            expected="https://generativelanguage.googleapis.com/v1beta" if self.provider=="gemini" else "https://api.anthropic.com/v1"
            if self.endpoint and self.endpoint.rstrip("/")!=expected:raise ProviderError("invalid_endpoint")
            self.endpoint=expected;self.external=True
        if self.provider=="openai_compatible":
            url=urlparse(self.endpoint)
            if url.username or url.password or url.query or url.fragment or not url.hostname or url.scheme not in {"http","https"}:
                raise ProviderError("invalid_endpoint")
            if not self.external and url.hostname not in {"host.docker.internal","llm","localhost","127.0.0.1"}:
                raise ProviderError("local_endpoint_required")
            if self.external and url.scheme!="https":raise ProviderError("https_required")
            self.endpoint=self.endpoint.rstrip("/")
    def status(self):
        return {"provider":self.provider,"model":self.model,"configured":self.provider!="disabled" and (bool(self.key) or not self.external),
                "external":self.external,"max_context":self.max_context,"max_output":self.max_output,
                "daily_request_limit":self.daily_limit,"provider_streaming":self.streaming}

def check_cancel(cancel):
    if cancel is not None and cancel.is_set():raise Cancelled()

def request(cfg,path,payload=None,headers=None,cancel=None,retry=True,before=None,stream_parser=None):
    for attempt in range((cfg.retries if retry else 0)+1):
        check_cancel(cancel)
        if before:before()
        req=Request(cfg.endpoint+path,data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode(),
                    headers={"Content-Type":"application/json",**(headers or {})})
        try:
            with build_opener(NoRedirect()).open(req,timeout=cfg.timeout) as response:
                if stream_parser:return stream_parser(response,cancel)
                raw=response.read(2_000_001)
                if len(raw)>2_000_000:raise ProviderError("response_too_large")
                return json.loads(raw)
        except HTTPError as exc:
            status=exc.code
            exc.close()
            category={400:"invalid_request",401:"invalid_credentials",403:"access_denied",404:"model_unavailable",429:"rate_limited"}.get(status,"provider_unavailable")
            if status not in {429,500,502,503,504} or attempt==(cfg.retries if retry else 0):raise ProviderError(category) from None
        except (URLError,TimeoutError,OSError):
            if attempt==(cfg.retries if retry else 0):raise ProviderError("provider_unavailable") from None
        except (ValueError,TypeError,KeyError):raise ProviderError("invalid_provider_response") from None
        delay=min(2**attempt,4)
        if cancel is not None:
            if cancel.wait(delay):raise Cancelled()
        else:time.sleep(delay)
    raise ProviderError("provider_unavailable")

def gemini_sse(response,cancel):
    pieces=[];usage={};finish=None;version=None
    for line in response:
        check_cancel(cancel)
        if not line.startswith(b"data:"):continue
        raw=json.loads(line[5:])
        usage.update(raw.get("usageMetadata",{}));version=raw.get("modelVersion",version)
        for candidate in raw.get("candidates",[]):
            finish=candidate.get("finishReason",finish)
            pieces.extend(p["text"] for p in candidate.get("content",{}).get("parts",[]) if "text" in p and not p.get("thought"))
        if sum(map(len,pieces))>100000:raise ProviderError("response_too_large")
    return {"candidates":[{"content":{"parts":[{"text":"".join(pieces)}]},"finishReason":finish}],"usageMetadata":usage,"modelVersion":version}

class Provider:
    def __init__(self,cfg):self.cfg=cfg
    def headers(self):
        c=self.cfg
        if c.provider=="gemini":return {"x-goog-api-key":c.key}
        if c.provider=="anthropic":return {"x-api-key":c.key,"anthropic-version":"2023-06-01"}
        return {"Authorization":"Bearer "+c.key} if c.key else {}
    def health(self,before=None):
        c=self.cfg
        if not c.status()["configured"]:raise ProviderError("not_configured")
        path="/models/"+c.model if c.provider=="gemini" else "/models"
        request(c,path,headers=self.headers(),retry=False,before=before)
        return {**c.status(),"reachable":True}
    def generate(self,system,prompt,schema,cancel,before):
        c=self.cfg;h=self.headers()
        if not c.status()["configured"]:raise ProviderError("not_configured")
        if c.provider=="gemini":
            path="/models/"+c.model
            body={"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":"user","parts":[{"text":prompt}]}],
                  "generationConfig":{"maxOutputTokens":c.max_output,"responseFormat":{"text":{"mimeType":"APPLICATION_JSON","schema":schema}}}}
            # Deprecated temperature/top_p intentionally not sent to Gemini 3.5+.
            count=request(c,path+":countTokens",{"generateContentRequest":{"model":"models/"+c.model,**body}},h,cancel,before=before)
            input_tokens=int(count["totalTokens"])
            # Reserve a conservative schema overhead in addition to counted prompt.
            if input_tokens+len(json.dumps(schema))+c.max_output>c.max_context:raise ProviderError("prompt_budget")
            raw=request(c,path+(":streamGenerateContent?alt=sse" if c.streaming else ":generateContent"),body,h,cancel,before=before,
                        stream_parser=gemini_sse if c.streaming else None,retry=not c.streaming)
            try:
                candidate=raw["candidates"][0]
                if candidate.get("finishReason")!="STOP":raise ProviderError("incomplete_response")
                output="".join(p["text"] for p in candidate["content"]["parts"] if "text" in p and not p.get("thought"))
                u=raw.get("usageMetadata",{})
                return output,{"input_tokens":u.get("promptTokenCount",input_tokens),"output_tokens":u.get("candidatesTokenCount"),"total_tokens":u.get("totalTokenCount"),"model_version":raw.get("modelVersion",c.model)}
            except (IndexError,KeyError,TypeError):raise ProviderError("invalid_provider_response") from None
        # Portable conservative UTF-8 byte budget for endpoints without universal count API.
        full=system+"\nReturn JSON matching this schema: "+json.dumps(schema)
        if len((full+prompt).encode())+256+c.max_output>c.max_context:raise ProviderError("prompt_budget")
        if c.provider=="openai_compatible":
            raw=request(c,"/chat/completions",{"model":c.model,"messages":[{"role":"system","content":full},{"role":"user","content":prompt}],
                        "temperature":c.temperature,"top_p":c.top_p,"max_tokens":c.max_output,"stream":False,
                        "response_format":{"type":"json_object"}},h,cancel,before=before)
            choice=raw["choices"][0]
            if choice.get("finish_reason")!="stop":raise ProviderError("incomplete_response")
            u=raw.get("usage",{})
            return choice["message"]["content"],{"input_tokens":u.get("prompt_tokens"),"output_tokens":u.get("completion_tokens"),"total_tokens":u.get("total_tokens"),"model_version":raw.get("model",c.model)}
        raw=request(c,"/messages",{"model":c.model,"system":full,"messages":[{"role":"user","content":prompt}],
                    "max_tokens":c.max_output,"temperature":c.temperature},h,cancel,before=before)
        if raw.get("stop_reason")!="end_turn":raise ProviderError("incomplete_response")
        u=raw.get("usage",{})
        return "".join(p["text"] for p in raw["content"] if p["type"]=="text"),{"input_tokens":u.get("input_tokens"),"output_tokens":u.get("output_tokens"),"model_version":raw.get("model",c.model)}
