import type {RetrievalRun} from "./retrieval-compare";

export type RetrievalState =
 | {phase:"idle";id:0}
 | {phase:"pending";id:number;query:string}
 | {phase:"completed";id:number;run:RetrievalRun}
 | {phase:"failed";id:number;error:string};
export type RetrievalEvent =
 | {type:"start";id:number;query:string}
 | {type:"success";id:number;run:RetrievalRun}
 | {type:"failure";id:number;error:string}
 | {type:"cancel";id:number};
export const initialRetrievalState:RetrievalState={phase:"idle",id:0};

// A result belongs to exactly one request. An older completion, cancelled
// request, or second terminal event must never restore a previous graph.
export function retrievalLifecycle(state:RetrievalState,event:RetrievalEvent):RetrievalState{
 if(event.type==="start"){
  return event.id>state.id?{phase:"pending",id:event.id,query:event.query}:state;
 }
 if(state.phase!=="pending"||event.id!==state.id)return state;
 if(event.type==="success"){
  if(event.run.id!==event.id||event.run.config.query!==state.query)return {phase:"failed",id:state.id,error:"Retrieval result identity mismatch."};
  return {phase:"completed",id:event.id,run:event.run};
 }
 return {phase:"failed",id:event.id,error:event.type==="cancel"?"Stopped waiting for retrieval. The server may still finish the request.":event.error};
}
