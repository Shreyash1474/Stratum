import type {Doc} from "./types";
export type DocumentStage="all"|"in_progress"|"ingestion"|"chunking"|"indexing"|"ready"|"failed";
export const stages=[
 {id:"ingestion",label:"Ingestion",description:"Queued or parsing",icon:"documents"},
 {id:"chunking",label:"Chunking",description:"Preparing retrieval passages",icon:"classification"},
 {id:"indexing",label:"Vector indexing",description:"Embedding and indexing",icon:"models"},
 {id:"ready",label:"Index ready",description:"Index status ready",icon:"search"},
 {id:"failed",label:"Needs attention",description:"Failed processing stage",icon:"anomalies"},
] as const;
export function stageOf(d:Doc):Exclude<DocumentStage,"all"|"in_progress">{
 if([d.status,d.chunk_status,d.index_status].includes("failed"))return "failed";
 if(d.status!=="ready")return "ingestion";
 if(d.chunk_status!=="ready")return "chunking";
 if(d.index_status!=="ready")return "indexing";
 return "ready";
}
export function formatSize(bytes?:number){if(typeof bytes!=="number"||bytes<0)return "—";if(bytes<1024)return bytes+" B";return bytes<1048576?(bytes/1024).toFixed(1)+" KiB":(bytes/1048576).toFixed(1)+" MiB";}
export function formatDate(date?:string){if(!date)return "—";const d=new Date(date);return Number.isNaN(d.valueOf())?"—":d.toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"});}
export const fileExtensions=["pdf","docx","xlsx","csv","txt","md","html"];
export const fileAccept=fileExtensions.map(x=>"."+x).join(",");
export function fileIssue(file:File){const ext=file.name.split(".").pop()?.toLowerCase()??"";if(!fileExtensions.includes(ext))return "Unsupported file type";if(!file.size)return "Empty file";if(file.size>10*1024*1024)return "Exceeds 10 MiB";return "";}
