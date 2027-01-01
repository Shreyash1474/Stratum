// Same-origin, cookie-authenticated requests. Never store tokens or payloads locally.
export class ApiError extends Error {
  constructor(public status:number,message:string){super(message);this.name="ApiError"}
}
let sessionController=new AbortController();
let authenticated=false;
export function resetApiSession(active:boolean){
  sessionController.abort();
  sessionController=new AbortController();
  authenticated=active;
}
export const SESSION_EXPIRED="stratum:session-expired";
export async function apiFetch(path:string,init:RequestInit={}):Promise<Response>{
  if(!path.startsWith("/")||path.startsWith("//"))throw new Error("Invalid API path");
  const scope=sessionController;
  const signals=[scope.signal,...(init.signal?[init.signal]:[])];
  if(path!=="/chat/stream")signals.push(AbortSignal.timeout(120_000));
  const signal=AbortSignal.any(signals);
  const response=await fetch("/api/v1"+path,{...init,credentials:"same-origin",cache:"no-store",signal});
  if(scope.signal.aborted)throw new DOMException("Session changed","AbortError");
  if(response.status===401&&authenticated&&!path.startsWith("/auth/")){
    resetApiSession(false);
    window.dispatchEvent(new Event(SESSION_EXPIRED));
    throw new ApiError(401,"Your session expired. Sign in again.");
  }
  return response;
}
export async function api<T=unknown>(path:string,init:RequestInit={}):Promise<T>{
  // Bound JSON requests; streaming and downloads use apiFetch with caller cancellation.
  const scope=sessionController;
  const timeout=AbortSignal.timeout(120_000);
  const signal=init.signal?AbortSignal.any([init.signal,timeout]):timeout;
  const r=await apiFetch(path,{...init,signal});
  if(!r.ok){
    const data:unknown=await r.json().catch(()=>null);
    if(scope.signal.aborted)throw new DOMException("Session changed","AbortError");
    const detail=data&&typeof data==="object"&&"detail" in data?data.detail:undefined;
    throw new ApiError(r.status,typeof detail==="string"?detail:"Request failed ("+r.status+")");
  }
  const data=await r.json() as T;
  if(scope.signal.aborted)throw new DOMException("Session changed","AbortError");
  return data;
}

export const SESSION_CHANGE_KEY="stratum-session-change";
export function announceSessionChange(){
  try{localStorage.setItem(SESSION_CHANGE_KEY,String(Date.now())+":"+Math.random())}catch{}
}
