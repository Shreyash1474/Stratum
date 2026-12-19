"""Lazy CPU pair classifier. Called under the shared inference lock."""
import json,os,re
from pathlib import Path
from hashlib import sha256
import numpy as np
import onnxruntime as ort
from huggingface_hub import HfApi,snapshot_download
from tokenizers import Tokenizer

DEFAULT="cross-encoder/ms-marco-MiniLM-L6-v2"
SPECS={
    DEFAULT:("onnx/model_quint8_avx2.onnx","Apache-2.0"),
    "BAAI/bge-reranker-base":("onnx/model.onnx","MIT")
}
class PairInputError(ValueError):pass

class Reranker:
    def __init__(self):
        model=os.getenv("RERANKER_MODEL",DEFAULT)
        if model not in SPECS:raise ValueError("Unsupported reranker")
        if model!=DEFAULT and os.getenv("ALLOW_LARGE_RERANKER","false")!="true":
            raise ValueError("Large reranker requires explicit opt-in")
        artifact,license_name=SPECS[model]
        requested=os.getenv("RERANKER_REVISION","").strip()
        cache=Path("/models")
        marker=cache/("reranker-"+sha256((model+"|"+requested).encode()).hexdigest()[:20]+".json")
        revision=json.loads(marker.read_text())["revision"] if marker.exists() else HfApi().model_info(model,revision=requested or "main",token=False).sha
        if not re.fullmatch(r"[0-9a-f]{40}",revision):raise ValueError("Invalid reranker revision")
        paths=[artifact,"tokenizer.json"]
        args=dict(repo_id=model,revision=revision,allow_patterns=paths,cache_dir=str(cache/"hub"),token=False,max_workers=1)
        try:
            directory=Path(snapshot_download(**args,local_files_only=True))
            if not all((directory/p).is_file() for p in paths):raise FileNotFoundError("Incomplete cache")
        except (OSError,ValueError):
            directory=Path(snapshot_download(**args,local_files_only=False))
        self.tok=Tokenizer.from_file(str(directory/"tokenizer.json"))
        self.tok.no_padding();self.tok.no_truncation()
        options=ort.SessionOptions()
        options.intra_op_num_threads=int(os.getenv("EMBEDDING_THREADS","2"))
        options.inter_op_num_threads=1
        options.enable_cpu_mem_arena=False
        self.session=ort.InferenceSession(str(directory/artifact),sess_options=options,providers=["CPUExecutionProvider"])
        self.inputs={i.name for i in self.session.get_inputs()}
        self.metadata={"model":model,"revision":revision,"artifact_file":artifact,"license":license_name,
                       "max_tokens":512,"device":"cpu","score_type":"raw_logit"}
        marker.write_text(json.dumps({"revision":revision}))

    def score(self,query,passages):
        self.tok.no_truncation()
        if len(self.tok.encode(query).ids)>508:raise PairInputError("Query leaves insufficient pair token budget")
        pairs=[(query,p) for p in passages]
        original=[len(e.ids) for e in self.tok.encode_batch(pairs)]
        self.tok.enable_truncation(max_length=512,strategy="only_second")
        try:encoded=self.tok.encode_batch(pairs)
        finally:self.tok.no_truncation()
        lengths=[len(e.ids) for e in encoded]
        if max(lengths)>512:raise ValueError("Pair token limit violated")
        width=max(lengths)
        pad=self.tok.token_to_id("[PAD]")
        if pad is None:pad=self.tok.token_to_id("<pad>")
        if pad is None:raise ValueError("Missing pad token")
        ids=np.array([e.ids+[pad]*(width-len(e.ids)) for e in encoded],dtype=np.int64)
        mask=np.array([[1]*n+[0]*(width-n) for n in lengths],dtype=np.int64)
        types=np.array([e.type_ids+[0]*(width-len(e.ids)) for e in encoded],dtype=np.int64)
        feeds={"input_ids":ids,"attention_mask":mask,"token_type_ids":types,
               "position_ids":np.tile(np.arange(width,dtype=np.int64),(len(encoded),1))}
        if not self.inputs<=feeds.keys():raise ValueError("Unrecognized pair model inputs")
        raw=self.session.run(None,{k:feeds[k] for k in self.inputs})[0]
        if raw.shape not in ((len(encoded),1),(len(encoded),)) or not np.isfinite(raw).all():
            raise ValueError("Invalid classifier output")
        return {**self.metadata,"scores":raw.reshape(-1).tolist(),"pairs":[
            {"original_tokens":o,"scored_tokens":n,"truncated":o>n} for o,n in zip(original,lengths)]}
