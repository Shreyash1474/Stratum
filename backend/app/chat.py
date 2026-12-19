"""Grounded generation, with safe default and explicit external processing gates."""
import json,time
from pydantic import ValidationError
from app.context import build_context,FILTERS
from app.grounding import SYSTEM,SCHEMA,PROMPT_VERSION,validate_output,abstain,GroundingError
from app.llm import Config,Provider,ProviderError,check_cancel
from app.chat_store import create,history,save,external_allowed,revalidate,reserve,ScopeChanged

def prompt_for(question,evidence):
    return json.dumps({"question":question,"authorized_evidence":[
        {"evidence_id":e["evidence_id"],"content":e["content"],"title":e["title"],"version":e["version"],
         "source_locators":[s["locator"] for s in e["provenance"]["sources"]]} for e in evidence]},ensure_ascii=False)

def run_chat(user,question,conversation_id=None,allow_external=False,use_history=False,cancel=None,emit=lambda *a:None,**options):
    start=time.perf_counter();check_cancel(cancel)
    cfg=Config()
    if conversation_id:
        prior=history(user,conversation_id,limit=2)
    else:prior=None
    # Follow-up uses one previous user question only for local retrieval. Never forward
    # previous answers or passages to the provider. History is redacted by current ACL.
    query=question
    if use_history and prior and prior["turns"] and not prior["turns"][-1].get("redacted"):
        query=(prior["turns"][-1]["question"][:400]+" "+question)[:1000]
    emit("retrieval_started",{});check_cancel(cancel)
    context=build_context(user,query,on_stage=emit,**options)
    emit("context_completed",{"timings_ms":context["timings_ms"],"evidence_count":len(context["evidence"])})
    evidence=context["evidence"];sent=[]
    filters={k:options[k] for k in FILTERS if k in options}
    usage={};model_meta=cfg.status();generation_ms=0.;generation_attempts=0
    result=None
    if not evidence:result=abstain()
    elif cfg.external and (not allow_external or not external_allowed(user)):
        result=abstain("provider_unavailable","External generation requires organization policy and explicit request consent.")
    elif not cfg.status()["configured"]:result=abstain("provider_unavailable","No generation provider configured.")
    else:
        # Organization visibility does not guarantee non-confidentiality. Explicit
        # organizational permission and request consent are required even for shared docs.
        sent=[e for e in evidence if not cfg.external or e["visibility"]=="organization"]
        if not sent:result=abstain()
        else:
            provider=Provider(cfg)
            emit("generation_started",{"provider":cfg.provider,"model":cfg.model})
            t=time.perf_counter()
            def before():
                check_cancel(cancel)
                revalidate(user,sent,cfg.external,filters)
                reserve(cfg)
            # One bounded validation recovery, never silently change providers.
            for attempt in range(2):
                check_cancel(cancel)
                generation_attempts+=1
                try:
                    system=SYSTEM+("\nYour previous response failed validation. Use exact quotes and the schema." if attempt else "")
                    raw,usage=provider.generate(system,prompt_for(question,sent),SCHEMA,cancel,before)
                    result=validate_output(raw,sent)
                    break
                except (ValidationError,GroundingError):
                    if attempt==1:result=abstain("provider_unavailable","Model output failed citation or schema validation.")
                except ProviderError as e:
                    result=abstain("provider_unavailable","Generation failed: "+str(e));break
                except ScopeChanged:raise
                except (KeyError,IndexError,TypeError,ValueError):
                    result=abstain("provider_unavailable","Invalid provider response.");break
            generation_ms=(time.perf_counter()-t)*1000
    check_cancel(cancel)
    # Scope changes during provider request invalidate the result, not just its citations.
    revalidate(user,sent,cfg.external and bool(sent),filters)
    result.update({"prompt_version":PROMPT_VERSION,"provider":model_meta["provider"],"model":model_meta["model"],
                   "usage":usage,"generation_attempts":generation_attempts,"timings_ms":{**context["timings_ms"],
                   "generation":generation_ms,"total":(time.perf_counter()-start)*1000},
                   "evidence_supplied":[{"evidence_id":e["evidence_id"],"document_id":str(e["document_id"]),
                                        "title":e["title"],"version":e["version"],"provenance":e["provenance"],
                                        "content":e["content"],"retrieval_rank":e["retrieval_rank"],
                                        "rrf_score":e["rrf_score"],"reranking_score":e["reranking_score"]} for e in sent]})
    if not conversation_id:conversation_id=create(user,"New conversation")["id"]
    return save(user,conversation_id,question,result,sent,cancel)
