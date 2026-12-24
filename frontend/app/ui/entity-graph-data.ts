import type {Doc} from "./types";

export const graphTypes=["organization","contract_id","supplier_id","policy_id","invoice_id","purchase_order_id","location"] as const;
export const GRAPH_MAX_DOCS=6;
export const GRAPH_PAGE_LIMIT=100;
export const GRAPH_MAX_LABELS=24;
export type Occurrence={id:string;document_id?:string;document_version:number;entity_type:string;original_text:string;normalized_value:string;locator:string;section_position:number;start_offset:number;end_offset:number;model_identifier:string;extraction_method:string;review_status:string};
export type EntityResponse={status:string;total:number;items:Occurrence[];truncated?:boolean;generation?:number};
export type LoadedDoc={doc:Doc;status:string;total:number;truncated:boolean;items:Occurrence[];mismatch:number};
export type Mention={doc:Doc;occurrence:Occurrence};
export type LabelNode={key:string;type:string;value:string;mentions:Mention[];documentCount:number};
export const docKey=(d:Doc)=>JSON.stringify([d.id,d.version]);
export const typeLabel=(type:string)=>type.replaceAll("_"," ");
export function summarize(doc:Doc,response:EntityResponse):LoadedDoc{
 const items=Array.isArray(response.items)&&response.status==="ready"?response.items.slice(0,GRAPH_PAGE_LIMIT):[];
 const matching=items.filter(e=>e.document_version===doc.version&&(!e.document_id||e.document_id===doc.id));
 return {doc,status:response.status,total:response.total,truncated:!!response.truncated,items:matching,mismatch:items.length-matching.length};
}
export function deriveLabels(loaded:LoadedDoc[],filter:{query:string;type:string;confirmed:boolean;shared:boolean}):LabelNode[]{
 const groups=new Map<string,LabelNode>();
 const seen=new Set<string>();
 const needle=filter.query.trim().toLowerCase();
 for(const record of loaded){
  if(record.status!=="ready")continue;
  for(const occurrence of record.items){
   if(!graphTypes.some(t=>t===occurrence.entity_type)||!occurrence.normalized_value.trim()||!["confirmed","unreviewed"].includes(occurrence.review_status))continue;
   if(filter.confirmed&&occurrence.review_status!=="confirmed")continue;
   if(filter.type&&occurrence.entity_type!==filter.type)continue;
   if(needle&&!occurrence.normalized_value.toLowerCase().includes(needle)&&!occurrence.original_text.toLowerCase().includes(needle))continue;
   const occurrenceKey=JSON.stringify([docKey(record.doc),occurrence.id]);
   if(seen.has(occurrenceKey))continue;
   seen.add(occurrenceKey);
   const key=JSON.stringify([occurrence.entity_type,occurrence.normalized_value]);
   let group=groups.get(key);
   if(!group){group={key,type:occurrence.entity_type,value:occurrence.normalized_value,mentions:[],documentCount:0};groups.set(key,group)}
   group.mentions.push({doc:record.doc,occurrence});
  }
 }
 return [...groups.values()].map(g=>({...g,documentCount:new Set(g.mentions.map(m=>docKey(m.doc))).size}))
  .filter(g=>!filter.shared||g.documentCount>1)
  .sort((a,b)=>b.documentCount-a.documentCount||b.mentions.length-a.mentions.length||a.type.localeCompare(b.type)||a.value.localeCompare(b.value));
}
