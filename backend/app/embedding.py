"""Provider-independent client for the private shared model runtime."""
import hashlib,json,math,os,time
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError

class ModelInputError(ValueError):pass
class ServiceUnavailable(RuntimeError):pass

def json_request(base,path,method="GET",body=None,timeout=30,retries=2):
    for attempt in range(retries+1):
        try:
            payload=None if body is None else json.dumps(body,allow_nan=False).encode()
            req=Request(base+path,data=payload,method=method,headers={"Content-Type":"application/json"})
            with urlopen(req,timeout=timeout) as response:return json.loads(response.read())
        except HTTPError as exc:
            if exc.code==404:raise
            if exc.code==422:raise ModelInputError("Model or vector input rejected") from None
            if exc.code<500 or attempt==retries:raise ServiceUnavailable(f"Service HTTP {exc.code}") from None
        except (URLError,TimeoutError,OSError) as exc:
            if attempt==retries:raise ServiceUnavailable(type(exc).__name__) from None
        time.sleep(0.4*(attempt+1))

class EmbeddingProvider:
    def __init__(self):self.base=os.getenv("INFERENCE_URL","http://inference:8080")
    def info(self):return json_request(self.base,"/model",timeout=900,retries=0)
    def encode(self,texts,query=False):
        result=json_request(self.base,"/embed","POST",{"texts":texts,"query":query},timeout=180,retries=1)
        for vector in result["vectors"]:
            if len(vector)!=result["dimension"] or not all(math.isfinite(v) for v in vector) or abs(math.sqrt(sum(v*v for v in vector))-1)>0.01:
                raise ValueError("Invalid embedding vector")
        if len(result["vectors"])!=len(texts) or len(result["token_counts"])!=len(texts):raise ValueError("Embedding cardinality mismatch")
        return result
    def counts(self,texts,query=False):return json_request(self.base,"/tokens","POST",{"texts":texts,"query":query},timeout=180,retries=1)

def model_key(meta):
    identity={k:meta[k] for k in ("model","artifact_repo","artifact_file","revision","dimension","pooling","preprocessing","normalized")}
    return hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def collection_name(meta):return "stratum_"+model_key(meta)[:32]
def batch_size():return max(1,min(8,int(os.getenv("EMBEDDING_BATCH_SIZE","4"))))
def semantic_encoder(texts):
    provider=EmbeddingProvider();out=[];size=batch_size()
    for i in range(0,len(texts),size):
        out.extend(provider.encode(texts[i:i+size])["vectors"])
    return out
