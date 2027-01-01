"use client";
import {useEffect,useState,useRef,useCallback,type FormEvent} from "react";
import dynamic from "next/dynamic";
import {api,ApiError,resetApiSession,SESSION_EXPIRED,SESSION_CHANGE_KEY,announceSessionChange} from "./ui/api";
import {AuthView} from "./ui/auth";
import {Shell,isView,type View} from "./ui/shell";
import {Overview} from "./ui/overview";
import {type DocumentStage} from "./ui/document-state";
import {retainEqualSnapshot,observeVisibleRefresh} from "./ui/refresh-data";
import {WorkspaceBoundary} from "./ui/workspace-boundary";
import type {Doc,User,LibrarySummary} from "./ui/types";
const LibraryList=dynamic(()=>import("./ui/library-list").then(m=>m.LibraryList),{loading:()=> <p role="status" className="panel muted">Loading document library…</p>});
const UploadZone=dynamic(()=>import("./ui/upload-zone").then(m=>m.UploadZone),{loading:()=> <p role="status" className="panel muted">Loading upload controls…</p>});
const DocumentInspector=dynamic(()=>import("./ui/document-inspector").then(m=>m.DocumentInspector),{loading:()=> <p role="status" className="panel muted">Loading source inspection…</p>});
const DemoGuide=dynamic(()=>import("./demo").then(m=>m.DemoGuide),{loading:()=> <p role="status" className="panel muted">Loading demo guide…</p>});
const EvaluationStudio=dynamic(()=>import("./assurance").then(m=>m.EvaluationStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const OperationsStudio=dynamic(()=>import("./assurance").then(m=>m.OperationsStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const AuditStudio=dynamic(()=>import("./assurance").then(m=>m.AuditStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const WorkflowStudio=dynamic(()=>import("./workflows").then(m=>m.WorkflowStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const ModelRegistry=dynamic(()=>import("./model-registry").then(m=>m.ModelRegistry),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const BusinessStudio=dynamic(()=>import("./business").then(m=>m.BusinessStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const ContractStudio=dynamic(()=>import("./contracts").then(m=>m.ContractStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const AnomalyStudio=dynamic(()=>import("./anomalies").then(m=>m.AnomalyStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const PrivacyStudio=dynamic(()=>import("./privacy").then(m=>m.PrivacyStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const KnowledgeGraph=dynamic(()=>import("./ui/knowledge-graph").then(m=>m.KnowledgeGraph),{loading:()=> <p role="status" className="panel muted">Loading knowledge graph…</p>});
const EntityStudio=dynamic(()=>import("./entities").then(m=>m.EntityStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const ClassificationStudio=dynamic(()=>import("./classification").then(m=>m.ClassificationStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const ReportsStudio=dynamic(()=>import("./reports").then(m=>m.ReportsStudio),{loading:()=> <p role="status" className="panel muted">Loading workspace…</p>});
const {Assistant,SearchStudio}= {Assistant:dynamic(()=>import("./knowledge").then(m=>m.Assistant),{loading:()=> <p role="status" className="panel muted">Loading assistant…</p>}),SearchStudio:dynamic(()=>import("./knowledge").then(m=>m.SearchStudio),{loading:()=> <p role="status" className="panel muted">Loading retrieval studio…</p>})};
const departments=["General","Finance","HR","Legal","Procurement","Operations","Cybersecurity","Executive"];
export default function Home(){
 const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true),[message,setMessage]=useState("");
 useEffect(()=>{
  const ctrl=new AbortController();
  api<User>("/auth/me",{signal:ctrl.signal}).then(u=>{if(!ctrl.signal.aborted){resetApiSession(true);setUser(u)}}).catch(e=>{if(!ctrl.signal.aborted&&!(e instanceof ApiError&&e.status===401))setMessage("Could not reach the workspace. Try signing in again.")}).finally(()=>{if(!ctrl.signal.aborted)setLoading(false)});
  return()=>ctrl.abort();
 },[]);
 useEffect(()=>{
  const expired=()=>{resetApiSession(false);setUser(null);setMessage("Your session expired. Sign in again.")};
  const changed=(e:StorageEvent)=>{if(e.key===SESSION_CHANGE_KEY){resetApiSession(false);setUser(null);setLoading(false);setMessage("Account session changed in another tab. Sign in again.")}};
  window.addEventListener(SESSION_EXPIRED,expired);window.addEventListener("storage",changed);return()=>{window.removeEventListener(SESSION_EXPIRED,expired);window.removeEventListener("storage",changed)}
 },[]);
 useEffect(()=>{
  if(!user)return;let active=true;
  async function check(){try{const latest=await api<User>("/auth/me");if(active&&(latest.user_id!==user!.user_id||latest.organization_id!==user!.organization_id||latest.role!==user!.role)){resetApiSession(false);setUser(null);setMessage("Your account context changed. Sign in again.")}}catch(e){if(active&&e instanceof ApiError&&e.status===401){resetApiSession(false);setUser(null);setMessage("Your session expired. Sign in again.")}}}
  window.addEventListener("focus",check);return()=>{active=false;window.removeEventListener("focus",check)}
 },[user]);
 async function logout(){await api("/auth/logout",{method:"POST"});resetApiSession(false);announceSessionChange();setUser(null);setMessage("Signed out.")}
 if(loading)return <main className="center" role="status">Loading stratum…</main>;
 return user?<Workspace key={user.user_id+":"+user.organization_id} user={user} logout={logout}/>:<AuthView message={message} onLogin={u=>{setMessage("");setUser(u)}}/>;
}
function Workspace({user,logout}:{user:User;logout:()=>Promise<void>}){
  const [docs,setDocs]=useState<Doc[]>([]),[selectedId,setSelectedId]=useState<string|null>(null);
  const [files,setFiles]=useState<File[]>([]),[visibility,setVisibility]=useState("organization"),[inviteEmail,setInviteEmail]=useState(""),[issuedToken,setIssuedToken]=useState(""),[department,setDepartment]=useState("General"),[error,setError]=useState(""),[info,setInfo]=useState(""),[busy,setBusy]=useState(false);
  const [view,setView]=useState<View>("overview");
  const [investigation,setInvestigation]=useState("");
  const [execution,setExecution]=useState("");
  const [conversation,setConversation]=useState<string|null>(null),[conversationKey,setConversationKey]=useState(0);
  const [connection,setConnection]=useState<"loading"|"connected"|"unavailable">("loading");
  const refreshRequest=useRef<AbortController|null>(null);
  const [libraryStage,setLibraryStage]=useState<DocumentStage>("all"),[librarySummary,setLibrarySummary]=useState<LibrarySummary|null>(null),[libraryRevision,setLibraryRevision]=useState(0),[uploadProgress,setUploadProgress]=useState("");
  const updateLibrarySummary=useCallback((next:LibrarySummary|null)=>setLibrarySummary(previous=>retainEqualSnapshot(previous,next)),[]);
  function navigate(next:View){if(next==="documents"&&view!=="documents")setLibrarySummary(null);setInvestigation("");setExecution("");setError("");setInfo("");setView(next);window.location.hash=next;window.scrollTo(0,0)}
  useEffect(()=>{const sync=()=>{const route=window.location.hash.slice(1);if(isView(route)){if(route!=="search")setInvestigation("");if(route!=="workflows")setExecution("");setView(route)}};sync();window.addEventListener("hashchange",sync);return()=>window.removeEventListener("hashchange",sync)},[]);
  function openSourceVersion(id:string){setLibraryStage("all");setSelectedId(id);navigate("documents")}
  function openDocument(doc:Doc){openSourceVersion(doc.id)}
  function investigate(q:string){navigate("search");setInvestigation(q.slice(0,1000))}
  function openConversation(id:string|null){setConversation(id);setConversationKey(k=>k+1);navigate("assistant")}
  async function refresh(force=true):Promise<Doc[]>{
    if(!force&&refreshRequest.current)return [];
    refreshRequest.current?.abort();const ctrl=new AbortController();refreshRequest.current=ctrl;
    try{
      const result=await api<Doc[]>("/documents?limit=100&offset=0",{signal:ctrl.signal});
      if(!Array.isArray(result))throw new Error("Invalid document list");
      if(ctrl.signal.aborted)return [];
      setDocs(previous=>retainEqualSnapshot(previous,result));setConnection("connected");return result;
    }catch(e){
      if(!ctrl.signal.aborted){setDocs(previous=>previous.length?[]:previous);setSelectedId(null);setConnection("unavailable");throw e}
      return [];
    }finally{if(refreshRequest.current===ctrl)refreshRequest.current=null}
  }
  useEffect(()=>{const tick=()=>void refresh(false).catch(()=>{});if(document.visibilityState==="visible")tick();const stop=observeVisibleRefresh(tick);return()=>{stop();refreshRequest.current?.abort();refreshRequest.current=null}},[]);
  async function act(fn:()=>Promise<void>){setError("");setInfo("");setBusy(true);try{await fn();}catch(e){setError(e instanceof Error?e.message:"Request failed");}finally{setBusy(false);}}
  async function upload(e:FormEvent){e.preventDefault();if(!files.length)return;await act(async()=>{let accepted=0;const failures:string[]=[];const retry:File[]=[];for(const [i,file] of files.entries()){setUploadProgress("Submitting "+(i+1)+" of "+files.length+": "+file.name);try{const form=new FormData();form.append("file",file);form.append("department",department);form.append("visibility",visibility);await api("/documents",{method:"POST",body:form});accepted++;}catch(e){failures.push(file.name+": "+(e instanceof Error?e.message:"Failed"));retry.push(file);}}setUploadProgress("");setFiles(retry);if(accepted)setLibraryRevision(v=>v+1);if(accepted)setInfo(accepted+" upload(s) accepted.");if(failures.length)setError(failures.join("; "));await refresh();});}
  return <Shell user={user} view={view} navigate={navigate} busy={busy} status={connection} onLogout={()=>void act(logout)} onDocument={doc=>void openDocument(doc)} onConversation={openConversation}>
    {error&&<p role="alert" className="error">{error}</p>}{info&&<p role="status" className="info">{info}</p>}
    <WorkspaceBoundary key={view}>{    view==="overview"?<Overview user={user} docs={docs} loaded={connection==="connected"} navigate={navigate} onDocument={doc=>void openDocument(doc)} onConversation={openConversation} onStage={stage=>{setLibraryStage(stage);navigate("documents")}}/>:view==="demo"?<DemoGuide navigate={navigate} investigate={investigate}/>:view==="assistant"?<Assistant key={conversationKey} role={user.role} initialConversation={conversation} onInvestigate={investigate} onOpenSource={(citation,conversationId)=>{setConversation(conversationId);setLibraryStage("all");setSelectedId(citation.document_id);navigate("documents")}}/>:view==="search"?<SearchStudio initialQuery={investigation} onOpenSource={p=>{setLibraryStage("all");setSelectedId(p.document_id);navigate("documents")}}/>:view==="graph"?<KnowledgeGraph docs={docs} onDocument={doc=>void openDocument(doc)}/>:view==="business"?<BusinessStudio onOpenSource={openSourceVersion} docs={docs} onInspectExecution={id=>{navigate("workflows");setExecution(id)}}/>:view==="contracts"?<ContractStudio onOpenSource={openSourceVersion} docs={docs}/>:view==="reports"?<ReportsStudio onOpenSource={openSourceVersion}/>:view==="classification"?<ClassificationStudio onOpenSource={openSourceVersion} docs={docs}/>:view==="entities"?<EntityStudio onOpenSource={openSourceVersion} docs={docs}/>:view==="privacy"?<PrivacyStudio docs={docs}/>:view==="anomalies"?<AnomalyStudio onOpenSource={openSourceVersion} docs={docs}/>:view==="workflows"?<WorkflowStudio initialExecution={execution}/>:view==="models"?<ModelRegistry/>:view==="evaluation"?<EvaluationStudio/>:view==="operations"?<OperationsStudio onNavigate={navigate}/>:view==="audit"?<AuditStudio user={user}/>:view==="settings"?<><section className="intro"><div><h1>Organization settings</h1><p className="muted">Your current authenticated workspace.</p></div></section><section className="panel"><h2>Account and organization</h2><dl className="settings-list"><dt>Organization</dt><dd>{user.organization}</dd><dt>Email</dt><dd>{user.email}</dd><dt>Role</dt><dd>{user.role}</dd></dl><p className="muted">Organization switching is not supported by the current session API.</p></section>    {user.role==="owner"&&<section className="panel"><h2>Invite a member</h2><form className="actions" onSubmit={e=>{e.preventDefault();act(async()=>{const r=await api<{token:string}>("/organizations/invitations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:inviteEmail})});setIssuedToken(r.token);});}}><input type="email" required placeholder="Member email" value={inviteEmail} onChange={e=>setInviteEmail(e.target.value)}/><button disabled={busy}>Create invitation</button></form>{issuedToken&&<p className="muted">Share privately (expires in 24 h): <code style={{overflowWrap:"anywhere"}}>{issuedToken}</code></p>}</section>}
 </>:<><section className="intro"><div><h1>Document library</h1><p className="muted">Upload business documents and inspect source-aware extracted content.</p></div></section>
    <div className="stats">{["Accessible documents","Index ready","In progress","Needs attention"].map((label,i)=><div className="panel" key={label}><small>{label}</small><strong>{librarySummary?[librarySummary.total,librarySummary.ready,librarySummary.ingestion+librarySummary.chunking+librarySummary.indexing,librarySummary.failed][i]:"—"}</strong></div>)}</div>
    <UploadZone files={files} setFiles={setFiles} department={department} setDepartment={setDepartment} visibility={visibility} setVisibility={setVisibility} departments={departments} busy={busy} progress={uploadProgress} onUpload={upload}/>
    <section className="workspace library-workspace"><LibraryList selectedId={selectedId} stage={libraryStage} setStage={setLibraryStage} busy={busy} revision={libraryRevision} onSummary={updateLibrarySummary} onSelect={d=>{setError("");setSelectedId(d.id)}}/>
    {selectedId?<DocumentInspector key={selectedId} id={selectedId} busy={busy} onSelect={setSelectedId} onClose={()=>setSelectedId(null)} onChanged={async()=>{setLibraryRevision(v=>v+1);await refresh()}}/>:<div className="panel"><h2>Source inspection</h2><p className="muted">Select a document to inspect extracted sections.</p></div>}</section>
    </>}</WorkspaceBoundary>
  </Shell>;
}
