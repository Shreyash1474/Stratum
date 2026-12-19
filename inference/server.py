"""Single shared CPU inference process. Internal-only, no document logging."""
import json
import os
import re
import threading
import time
from hashlib import sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from huggingface_hub import HfApi,snapshot_download
from tokenizers import Tokenizer
import numpy as np
import onnxruntime as ort
from reranker import Reranker,PairInputError

BGE="BAAI/bge-small-en-v1.5"
MODELS={
    BGE:{"repo":"Qdrant/bge-small-en-v1.5-onnx-Q","file":"model_optimized.onnx","tokenizer":"tokenizer.json","dim":384,"limit":512,"pool":"cls","prefix":"Represent this sentence for searching relevant passages: ","license":"MIT (upstream BGE)"},
    "sentence-transformers/all-MiniLM-L6-v2":{"repo":"sentence-transformers/all-MiniLM-L6-v2","file":"onnx/model.onnx","tokenizer":"tokenizer.json","dim":384,"limit":256,"pool":"mean","prefix":"","license":"Apache-2.0"},
    "BAAI/bge-base-en-v1.5":{"repo":"BAAI/bge-base-en-v1.5","file":"onnx/model.onnx","tokenizer":"tokenizer.json","dim":768,"limit":512,"pool":"cls","prefix":"Represent this sentence for searching relevant passages: ","license":"MIT","large":True},
    "BAAI/bge-m3":{"repo":"BAAI/bge-m3","file":"onnx/model.onnx","tokenizer":"onnx/tokenizer.json","extra":["onnx/model.onnx_data","onnx/Constant_7_attr__value"],"dim":1024,"limit":8192,"pool":"cls","prefix":"","license":"MIT","large":True}
}
MODEL=os.getenv("EMBEDDING_MODEL",BGE)
LOCK=threading.Lock()
INSTANCE=None
RERANKER=None
class InputError(ValueError):pass

class Encoder:
    def __init__(self):
        if MODEL not in MODELS:raise ValueError("Unsupported embedding model")
        self.spec=spec=MODELS[MODEL]
        if spec.get("large") and os.getenv("ALLOW_LARGE_EMBEDDING","false")!="true":
            raise ValueError("Large embedding models require explicit approval")
        cache=Path("/models")
        requested=os.getenv("EMBEDDING_REVISION","").strip()
        marker=cache/("revision-"+sha256((MODEL+"|"+requested).encode()).hexdigest()[:20]+".json")
        if marker.exists():
            revision=json.loads(marker.read_text())["revision"]
        else:
            revision=HfApi().model_info(spec["repo"],revision=requested or "main",token=False).sha
        if not re.fullmatch(r"[0-9a-f]{40}",revision):raise ValueError("Invalid model revision")
        paths=[spec["file"],spec["tokenizer"],*spec.get("extra",[])]
        args=dict(repo_id=spec["repo"],revision=revision,allow_patterns=paths,
                  cache_dir=str(cache/"hub"),token=False,max_workers=1)
        try:
            directory=Path(snapshot_download(**args,local_files_only=True))
            if not all((directory/p).is_file() for p in paths):raise FileNotFoundError("Incomplete model cache")
        except (OSError,ValueError):
            directory=Path(snapshot_download(**args,local_files_only=False))
        self.tok=Tokenizer.from_file(str(directory/spec["tokenizer"]))
        self.tok.no_truncation();self.tok.no_padding()
        options=ort.SessionOptions()
        options.intra_op_num_threads=int(os.getenv("EMBEDDING_THREADS","2"))
        options.inter_op_num_threads=1
        options.enable_cpu_mem_arena=False
        self.session=ort.InferenceSession(str(directory/spec["file"]),sess_options=options,providers=["CPUExecutionProvider"])
        self.inputs={i.name for i in self.session.get_inputs()}
        self.revision=revision
        self.metadata={"model":MODEL,"artifact_repo":spec["repo"],"artifact_file":spec["file"],"revision":revision,
                       "dimension":spec["dim"],"max_tokens":spec["limit"],"pooling":spec["pool"],
                       "preprocessing":"v1:"+spec["prefix"],"normalized":True,"device":"cpu","license":spec["license"]}
        marker.write_text(json.dumps({"revision":revision}))
    def embed(self,texts,query=False,counts_only=False):
        spec=self.spec
        source=[(spec["prefix"] if query else "")+t for t in texts]
        enc=self.tok.encode_batch(source,add_special_tokens=True)
        lengths=[len(e.ids) for e in enc]
        if counts_only:return {"token_counts":lengths,**self.metadata}
        if any(n>spec["limit"] for n in lengths):
            raise InputError(f"Input exceeds {spec['limit']} model tokens; re-chunk or shorten input")
        width=max(lengths)
        pad=self.tok.token_to_id("[PAD]")
        if pad is None:pad=self.tok.token_to_id("<pad>")
        pad=0 if pad is None else pad
        ids=np.asarray([e.ids+[pad]*(width-len(e.ids)) for e in enc],dtype=np.int64)
        mask=np.asarray([[1]*n+[0]*(width-n) for n in lengths],dtype=np.int64)
        types=np.zeros_like(ids)
        feeds={"input_ids":ids,"attention_mask":mask,"token_type_ids":types,"position_ids":np.tile(np.arange(width,dtype=np.int64),(len(enc),1))}
        if not self.inputs<=feeds.keys():raise ValueError("Unrecognized ONNX input signature")
        raw=self.session.run(None,{k:feeds[k] for k in self.inputs})[0]
        if raw.ndim==3:
            if spec["pool"]=="mean":raw=(raw*mask[:,:,None]).sum(axis=1)/mask.sum(axis=1,keepdims=True)
            else:raw=raw[:,0,:]
        if raw.shape!=(len(texts),spec["dim"]):raise ValueError("Model shape mismatch")
        norms=np.linalg.norm(raw,axis=1,keepdims=True)
        if not np.isfinite(raw).all() or (norms<=0).any():raise ValueError("Invalid model vector")
        return {"vectors":(raw/norms).astype("float32").tolist(),"token_counts":lengths,**self.metadata}

def encoder():
    global INSTANCE
    if INSTANCE is None:INSTANCE=Encoder()
    return INSTANCE

def reranker():
    global RERANKER
    if RERANKER is None:RERANKER=Reranker()
    return RERANKER

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def output(self,status,body):
        payload=json.dumps(body,allow_nan=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(payload)));self.end_headers()
        try:self.wfile.write(payload)
        except BrokenPipeError:pass
    def do_GET(self):
        if self.path=="/health":return self.output(200,{"status":"running","loaded":INSTANCE is not None})
        if self.path not in {"/model","/reranker/model"}:return self.output(404,{"error":"Not found"})
        try:
            with LOCK:self.output(200,(reranker() if self.path=="/reranker/model" else encoder()).metadata)
        except Exception as e:
            print("Model initialization failed:",type(e).__name__,flush=True)
            self.output(503,{"error":"Model initialization failed","category":type(e).__name__})
    def do_POST(self):
        if self.path not in {"/embed","/tokens","/rerank"}:return self.output(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=250000:raise InputError("Invalid request size")
            data=json.loads(self.rfile.read(size))
            if self.path=="/rerank":
                query=data.get("query");passages=data.get("passages")
                if not isinstance(query,str) or not query.strip() or len(query)>1000 or not isinstance(passages,list) or not 1<=len(passages)<=8 or any(not isinstance(p,str) or not p.strip() or len(p)>25000 for p in passages):
                    raise InputError("Invalid reranking batch")
                start=time.perf_counter()
                with LOCK:result=reranker().score(query,passages)
                result["elapsed_ms"]=(time.perf_counter()-start)*1000
                return self.output(200,result)
            texts=data.get("texts")
            if not isinstance(texts,list) or not 1<=len(texts)<=8 or any(not isinstance(t,str) or not t.strip() or len(t)>25000 for t in texts):
                raise InputError("Invalid batch")
            start=time.perf_counter()
            with LOCK:result=encoder().embed(texts,query=data.get("query") is True,counts_only=self.path=="/tokens")
            result["elapsed_ms"]=(time.perf_counter()-start)*1000
            self.output(200,result)
        except (InputError,PairInputError,ValueError) as e:
            self.output(422,{"error":str(e) if isinstance(e,(InputError,PairInputError)) else "Invalid model input or configuration"})
        except Exception as e:
            print("Inference failed:",type(e).__name__,flush=True);self.output(503,{"error":"Inference failed","category":type(e).__name__})

if __name__=="__main__":ThreadingHTTPServer(("0.0.0.0",8080),Handler).serve_forever()
