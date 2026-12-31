// Parse the actual server-sent event framing, including split CRLF and UTF-8.
export type ChatEvent={event:string;data:unknown};
const MAX_FRAME=2*1024*1024;
export class ChatStreamDecoder{
 private buffer="";
 private decoder=new TextDecoder("utf-8",{fatal:true});
 push(bytes:Uint8Array):ChatEvent[]{return this.consume(this.decoder.decode(bytes,{stream:true}))}
 finish():ChatEvent[]{
  const events=this.consume(this.decoder.decode());
  if(this.buffer.trim())throw new Error("Incomplete chat event. Reopen conversation history before retrying.");
  return events;
 }
 private consume(text:string):ChatEvent[]{
  this.buffer+=text;
  const events:ChatEvent[]=[];
  let match:RegExpExecArray|null;
  while((match=/\r?\n\r?\n/.exec(this.buffer))){
   if(match.index>MAX_FRAME)throw new Error("Chat event exceeds size limit");
   const block=this.buffer.slice(0,match.index);
   this.buffer=this.buffer.slice(match.index+match[0].length);
   let event="";const lines:string[]=[];
   for(const line of block.split(/\r?\n/)){
    if(line.startsWith("event:"))event=line.slice(6).replace(/^ /,"");
    else if(line.startsWith("data:"))lines.push(line.slice(5).replace(/^ /,""));
   }
   if(event&&lines.length)events.push({event,data:JSON.parse(lines.join("\n"))});
  }
  if(this.buffer.length>MAX_FRAME)throw new Error("Chat event exceeds size limit");
  return events;
 }
}
export function answerStatus(response:{status:string;limitations:string[]}):string{
 if(response.status==="provider_unavailable"&&response.limitations.some(x=>x==="Generation failed: privacy_sensitive_data_detected"))return "Hosted generation blocked by privacy protection";
 const labels:Record<string,string>={answered:"Answered",partially_answered:"Partially answered",insufficient_evidence:"Insufficient evidence",conflicting_evidence:"Conflicting evidence",provider_unavailable:"Generation unavailable"};
 return labels[response.status]||response.status.replaceAll("_"," ");
}
export function chatRequest(question:string,conversationId:string|null,consent:boolean,advanced:boolean,useHistory:boolean,department:string,format:string,topK:number){
 return {query:question,conversation_id:conversationId,allow_external:consent,use_history:!!conversationId&&useHistory,advanced_query:advanced,top_k:topK,...(department?{department}:{}),...(format?{document_type:format}:{})};
}
