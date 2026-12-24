// View only the recorded claim/citation mappings. Never infer claim support.
export type Source={locator:string};
export type Provenance={sources:Source[]};
export type Citation={citation_id:string;document_id:string;number:number;document_title:string;version:number;provenance:Provenance;source_excerpt:string;content?:string;evidence_id?:string;server_added_identifier_quote?:boolean};
export type Evidence={evidence_id?:string;document_id:string;title:string;version:number;provenance:Provenance;content:string;retrieval_rank?:number;rrf_score?:number;reranking_score?:number};
export type Claim={text:string;citation_numbers:number[]};
export type ClaimEntry={text:string;citations:Citation[];unresolved:number[]};
export function claimsFor(value:unknown,citations:Citation[]):ClaimEntry[]|null{
 if(!Array.isArray(value)||!value.every(c=>c&&typeof c.text==="string"&&Array.isArray(c.citation_numbers)&&c.citation_numbers.every((n:unknown)=>typeof n==="number"&&Number.isInteger(n)&&n>0)))return null;
 return value.map(c=>{
  const numbers=Array.from(new Set<number>(c.citation_numbers));
  const matches=numbers.map(n=>citations.filter(x=>x.number===n));
  return {text:c.text,citations:matches.filter(c=>c.length===1).map(c=>c[0]),unresolved:numbers.filter((_,i)=>matches[i].length!==1)};
 });
}
export function evidenceFor(c:Citation,evidence:Evidence[]):Evidence|null{
 if(!c.evidence_id)return null;
 const matches=evidence.filter(e=>e.evidence_id===c.evidence_id&&e.document_id===c.document_id&&e.version===c.version);
 return matches.length===1?matches[0]:null;
}
export function literalQuote(content:string,quote:string):{before:string;match:string;after:string}|null{
 if(!quote)return null;
 const i=content.indexOf(quote);return i<0?null:{before:content.slice(0,i),match:quote,after:content.slice(i+quote.length)};
}
export function sameCitation(a:Citation,b:Citation):boolean{
 return a.citation_id===b.citation_id&&a.document_id===b.document_id&&a.version===b.version&&a.number===b.number&&a.evidence_id===b.evidence_id&&a.source_excerpt===b.source_excerpt;
}
