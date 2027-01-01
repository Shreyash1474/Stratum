export type AuditEvent={id:number;actor_id:string|null;action:string;document_id:string|null;created_at:string};
const record=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==="object"&&!Array.isArray(v);
const string=(v:unknown):v is string=>typeof v==="string"&&v.length>0;
const count=(v:unknown):v is number=>typeof v==="number"&&Number.isSafeInteger(v)&&v>=0;
const uuid=(v:unknown):v is string=>typeof v==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
export function auditPage(value:unknown,limit:number):AuditEvent[]|null{
 if(!Array.isArray(value)||value.length>limit)return null;
 const rows:AuditEvent[]=[];const ids=new Set<number>();
 for(const v of value){
  if(!record(v)||!count(v.id)||ids.has(v.id)||!string(v.action)||v.action.length>120||
    !(v.actor_id===null||uuid(v.actor_id))||!(v.document_id===null||uuid(v.document_id))||
    !string(v.created_at)||!Number.isFinite(Date.parse(v.created_at)))return null;
  ids.add(v.id);rows.push({id:v.id,actor_id:v.actor_id,action:v.action,document_id:v.document_id,created_at:v.created_at});
 }
 return rows;
}
export function generationStatus(v:unknown){
 if(!record(v)||!string(v.provider)||!string(v.model)||typeof v.configured!=="boolean"||
 typeof v.external!=="boolean"||typeof v.external_policy!=="boolean"||!count(v.daily_requests_used)||!count(v.daily_request_limit))return null;
 return {provider:v.provider,model:v.model,configured:v.configured,external:v.external,external_policy:v.external_policy,
 daily_requests_used:v.daily_requests_used,daily_request_limit:v.daily_request_limit};
}
export function privacyStatus(v:unknown){
 if(!record(v)||!string(v.rules)||!string(v.model)||!string(v.external_policy)||!count(v.maximum_characters)||
 !Array.isArray(v.types)||!v.types.every(string))return null;
 return {rules:v.rules,model:v.model,external_policy:v.external_policy,maximum_characters:v.maximum_characters,types:v.types as string[]};
}
export function libraryStatus(v:unknown){
 if(!record(v)||!record(v.summary))return null;
 const s=v.summary;
 if(!count(s.total)||!count(s.ready)||!count(s.failed)||!count(s.ingestion)||!count(s.chunking)||!count(s.indexing)||s.ready+s.failed+s.ingestion+s.chunking+s.indexing!==s.total)return null;
 return {total:s.total,ready:s.ready,failed:s.failed,ingestion:s.ingestion,chunking:s.chunking,indexing:s.indexing};
}
export function metricText(value:unknown){return typeof value==="number"&&Number.isFinite(value)?value.toFixed(4):"Not published"}
