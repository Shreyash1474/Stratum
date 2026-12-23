"""Grounded generation, with safe default and explicit external processing gates."""
import json,time
from pydantic import ValidationError
from app.context import build_context,FILTERS
from app.grounding import SYSTEM,SCHEMA,PROMPT_VERSION,validate_output,abstain,GroundingError
from app.llm import Config,Gateway,ProviderError,check_cancel
from app import excerpt_grounding
from app.chat_store import create,history,save,external_allowed,revalidate,reserve,ScopeChanged
from app.query_service import analyze,history_guard
from app.query_intelligence import Strategy,Tool,Intent
from app.advanced_retrieval import advanced_context,chat_trace

def prompt_for(question,evidence):
    return json.dumps({"question":question,"authorized_evidence":[
        {"evidence_id":e["evidence_id"],"content":e["content"],"title":e["title"],"version":e["version"],
         "source_locators":[s["locator"] for s in e["provenance"]["sources"]]} for e in evidence]},ensure_ascii=False)

def run_chat(user,question,conversation_id=None,allow_external=False,use_history=False,advanced_query=False,cancel=None,emit=lambda *a:None,**options):
    start=time.perf_counter();check_cancel(cancel)
    cfg=Config()
    plan=None;refs=[];block_reason=None;query=question;workflow=None;advanced_summary=None
    if advanced_query:
        emit("query_analysis_started",{})
        plan,refs=analyze(user,question,conversation_id,use_history,allow_external,cancel=cancel)
        query=plan.standalone_query
        emit("query_analysis_completed",{"intent":plan.intent.value,"strategy":plan.strategy.value,
                                         "clarification_required":plan.clarification_required})
        if plan.clarification_required:block_reason=plan.clarification
        elif plan.resolved_intent==Intent.unsupported:block_reason="This request is outside supported read-only document intelligence."
        elif plan.tool!=Tool.none or plan.strategy==Strategy.none:
            block_reason="This question requires a structured business operation. Use the financial or contract workspace with explicit source selection; no calculation or comparison was executed here."
        elif plan.strategy in {Strategy.multi_query,Strategy.decomposition,Strategy.multi_hop}:
            workflow=plan.strategy.value
        else:
            workflow="adaptive";options["mode"]=plan.strategy.value
    else:
        prior=history(user,conversation_id,limit=2) if conversation_id else None
        if use_history and prior and prior["turns"] and not prior["turns"][-1].get("redacted"):
            query=(prior["turns"][-1]["question"][:400]+" "+question)[:1000]
    history_guard(user,conversation_id,refs,cfg.external)
    if block_reason:context={"evidence":[],"timings_ms":{}}
    else:
        emit("retrieval_started",{});check_cancel(cancel)
        if workflow:
            context=advanced_context(user,query,workflow=workflow,subquestions=[s.model_dump() for s in plan.subquestions],
                allow_external=allow_external,cancel=cancel,on_stage=emit,**options)
        else:context=build_context(user,query,on_stage=emit,**options)
    emit("context_completed",{"timings_ms":context["timings_ms"],"evidence_count":len(context["evidence"])})
    evidence=context["evidence"];sent=[]
    filters={k:options[k] for k in FILTERS if k in options}
    usage={};model_meta=cfg.status();generation_ms=0.;generation_attempts=0;validation_errors=[];prompt_version=PROMPT_VERSION
    result=None
    if block_reason:result=abstain(reason=block_reason)
    elif not evidence:result=abstain()
    elif cfg.external and (not allow_external or not external_allowed(user)):
        result=abstain("provider_unavailable","External generation requires organization policy and explicit request consent.")
    elif not cfg.status()["configured"]:result=abstain("provider_unavailable","No generation provider configured.")
    else:
        # Organization visibility does not guarantee non-confidentiality. Explicit
        # organizational permission and request consent are required even for shared docs.
        sent=[e for e in evidence if not cfg.external or e["visibility"]=="organization"]
        if workflow:
            advanced_summary=chat_trace(context["advanced_trace"],sent)
        if not sent:result=abstain()
        elif advanced_summary and advanced_summary["coverage_status"] in {"missing","irrelevant"}:
            sent=[];result=abstain(reason="No supplied evidence meets the conservative query coverage check.")
        else:
            provider=Gateway(cfg)
            # Groq uses server-owned source IDs rather than model-transcribed quotations.
            # The legacy provider path remains available and unchanged.
            indexed=cfg.provider=="groq"
            mapping=excerpt_grounding.excerpts(sent) if indexed else None
            if indexed:prompt_version=excerpt_grounding.PROMPT_VERSION
            relationship_guard=" A policy is not automatically applicable to a contract. Never infer applicability from co-retrieval; require an explicit reference from the particular contract to the policy." if workflow=="multi_hop" else ""
            relationship_note=" No explicit relationship between the contract and policy was verified. State their requirements separately, do not assert applicability, and disclose the missing link." if advanced_summary and advanced_summary.get("relationship_incomplete") else ""
            emit("generation_started",{"provider":cfg.provider,"model":cfg.model})
            t=time.perf_counter()
            def before(active):
                check_cancel(cancel)
                history_guard(user,conversation_id,refs,cfg.external)
                revalidate(user,sent,cfg.external,filters)
                reserve(active)
            # One bounded validation recovery; explicit hosted fallback is recorded.
            for attempt in range(2):
                check_cancel(cancel)
                generation_attempts+=1
                try:
                    if indexed:
                        system=excerpt_grounding.SYSTEM+relationship_guard+relationship_note
                        if attempt:system+="\nPrevious response rejected: "+validation_errors[-1]+". Select only the supplied source IDs. Omit unsupported claims, not citations."
                        raw,usage=provider.generate(system,excerpt_grounding.prompt_for(query if advanced_query else question,mapping),
                            excerpt_grounding.schema_for(mapping),cancel,before,server_excerpt_ids=True)
                        model_meta=provider.current.status()
                        result=excerpt_grounding.validate_source_output(raw,sent,mapping)
                    else:
                        system=SYSTEM+relationship_guard+relationship_note+("\nYour previous response failed validation. Every number and digit-containing identifier must appear in that claim's exact supporting quotations. Include the relevant identifier label or use separate verbatim references. Do not invent or modify quotations. Follow the required schema." if attempt else "")
                        raw,usage=provider.generate(system,prompt_for(query if advanced_query else question,sent),SCHEMA,cancel,before)
                        model_meta=provider.current.status()
                        result=validate_output(raw,sent)
                    if advanced_summary and advanced_summary["coverage_status"] in {"partial","contradictory"}:
                        if result["status"]=="answered":result["status"]="partially_answered"
                        result["limitations"].append("The retrieval coverage heuristic flagged unresolved evidence or a potential disagreement.")
                    if relationship_note:
                        result["limitations"].append("No explicit contract-to-policy relationship was verified in the supplied excerpts.")
                    break
                except (ValidationError,GroundingError) as exc:
                    category=str(exc) if isinstance(exc,GroundingError) else "schema_validation"
                    validation_errors.append(category)
                    if attempt==1:result=abstain("provider_unavailable","Model output failed citation or schema validation: "+category)
                except ProviderError as e:
                    model_meta=provider.current.status();usage={"provider_attempts":list(provider.attempts)}
                    result=abstain("provider_unavailable","Generation failed: "+str(e))
                    if str(e)=="privacy_sensitive_data_detected":
                        result["limitations"].append("Hosted inference blocked by local sensitive-data detection. Use authorized original inspection or a reviewed masked copy; no external request was sent for the blocked payload.")
                    break
                except ScopeChanged:raise
                except (KeyError,IndexError,TypeError,ValueError):
                    result=abstain("provider_unavailable","Invalid provider response.");break
            generation_ms=(time.perf_counter()-t)*1000
    check_cancel(cancel)
    # Scope changes during provider request invalidate the result, not just its citations.
    history_guard(user,conversation_id,refs,cfg.external)
    revalidate(user,sent,cfg.external and bool(sent),filters)
    result.update({"prompt_version":prompt_version,"provider":model_meta["provider"],"model":model_meta["model"],
                   "usage":usage,"generation_attempts":generation_attempts,"generation_validation_errors":validation_errors,"timings_ms":{**context["timings_ms"],
                   "generation":generation_ms,"total":(time.perf_counter()-start)*1000},
                   "evidence_supplied":[{"evidence_id":e["evidence_id"],"document_id":str(e["document_id"]),
                                        "title":e["title"],"version":e["version"],"provenance":e["provenance"],
                                        "content":e["content"],"retrieval_rank":e["retrieval_rank"],
                                        "rrf_score":e["rrf_score"],"reranking_score":e["reranking_score"]} for e in sent]})
    if workflow:
        result["advanced_retrieval"]=chat_trace(context["advanced_trace"],sent) if "advanced_trace" in context else None
    if plan:
        result["query_analysis"]=plan.model_dump(mode="json")
        result["timings_ms"]["query_analysis"]=plan.elapsed_ms
    if not conversation_id:conversation_id=create(user,"New conversation")["id"]
    return save(user,conversation_id,question,result,sent,cancel,extra_source_ids=refs)
