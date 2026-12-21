"""Opt-in comparison on the shared PER/ORG/LOC ontology; never imported by runtime."""
import argparse
import json
from time import perf_counter
from app.entity_eval import FIXTURES
from app.entities import pipeline,extract

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--model-dir",required=True,help="Local reviewed dslim/bert-base-NER snapshot")
    args=parser.parse_args()
    from transformers import AutoTokenizer,AutoModelForTokenClassification,pipeline as hf_pipeline
    tokenizer=AutoTokenizer.from_pretrained(args.model_dir,local_files_only=True,trust_remote_code=False)
    model=AutoModelForTokenClassification.from_pretrained(args.model_dir,local_files_only=True,trust_remote_code=False,use_safetensors=True)
    infer=hf_pipeline("token-classification",model=model,tokenizer=tokenizer,aggregation_strategy="simple",device=-1)
    labels={"PER":"person","ORG":"organization","LOC":"location"}
    nlp=pipeline()
    totals={}
    for name in ("spacy","transformer"):
        tp=fp=fn=0;start=perf_counter()
        for source,expected in FIXTURES:
            gold={(k,source.index(v),source.index(v)+len(v)) for k,v in expected if k in labels.values()}
            if name=="spacy":
                pred={(e["entity_type"],e["start_offset"],e["end_offset"]) for e in extract(source,nlp(source)) if e["entity_type"] in labels.values()}
            else:
                pred={(labels[e["entity_group"]],int(e["start"]),int(e["end"])) for e in infer(source) if e["entity_group"] in labels}
            tp+=len(gold&pred);fp+=len(pred-gold);fn+=len(gold-pred)
        totals[name]={"tp":tp,"fp":fp,"fn":fn,"precision":tp/(tp+fp) if tp+fp else None,"recall":tp/(tp+fn) if tp+fn else None,
                      "f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,"elapsed_ms":(perf_counter()-start)*1000}
    print(json.dumps({"synthetic":True,"ontology":"person/organization/location","local_snapshot":args.model_dir,"results":totals},indent=2))
if __name__=="__main__":main()
