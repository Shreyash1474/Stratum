"use client";
import {useEffect,useState,type FormEvent} from "react";
type Doc={id:string;filename:string;department:string;format:string;status:string;error?:string};
type Section={position:number;locator:string;content:string};
type User={email:string;organization:string;role:string};
const departments=["General","Finance","HR","Legal","Procurement","Operations","Cybersecurity","Executive"];
async function api(path:string,init:RequestInit={}){
  const response=await fetch("/api/v1"+path,{...init,cache:"no-store"});
  const result=await response.json();
  if(!response.ok) throw new Error(typeof result.detail==="string"?result.detail:"Request failed");
  return result;
}
export default function Home(){
  const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true),[signup,setSignup]=useState(true);
  const [email,setEmail]=useState(""),[password,setPassword]=useState(""),[org,setOrg]=useState("");
  const [docs,setDocs]=useState<Doc[]>([]),[selected,setSelected]=useState<Doc|null>(null),[sections,setSections]=useState<Section[]>([]);
  const [file,setFile]=useState<File|null>(null),[department,setDepartment]=useState("General"),[error,setError]=useState(""),[info,setInfo]=useState(""),[busy,setBusy]=useState(false),[page,setPage]=useState(0);
  async function refresh(){setDocs(await api("/documents?limit=100"));}
  useEffect(()=>{api("/auth/me").then(setUser).catch(()=>{}).finally(()=>setLoading(false));},[]);
  useEffect(()=>{if(!user)return; refresh().catch(e=>setError(e.message));const timer=setInterval(()=>refresh().catch(()=>{}),3000);return()=>clearInterval(timer);},[user]);
  useEffect(()=>{if(!selected)return;setSections([]);api("/documents/"+selected.id+"/sections?offset="+page*50).then(setSections).catch(e=>setError(e.message));},[selected?.id,selected?.status,page]);
  useEffect(()=>{if(selected){const latest=docs.find(d=>d.id===selected.id);if(latest&&latest.status!==selected.status)setSelected(latest);}},[docs,selected]);
  async function act(fn:()=>Promise<void>){setError("");setInfo("");setBusy(true);try{await fn();}catch(e){setError(e instanceof Error?e.message:"Request failed");}finally{setBusy(false);}}
  async function auth(e:FormEvent){e.preventDefault();await act(async()=>{await api("/auth/"+(signup?"register":"login"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(signup?{email,password,organization:org}:{email,password})});setPassword("");setUser(await api("/auth/me"));});}
  async function upload(e:FormEvent){e.preventDefault();if(!file)return;await act(async()=>{const form=new FormData();form.append("file",file);form.append("department",department);await api("/documents",{method:"POST",body:form});setFile(null);setInfo("Upload received. Processing will start in the background.");await refresh();});}
  if(loading)return <main className="center">Loading Stratum…</main>;
  return <main>
    <header><div className="brand"><span className="mark">S</span><div>Stratum<small>Knowledge intelligence</small></div></div>{user&&<button className="secondary" onClick={()=>act(async()=>{await api("/auth/logout",{method:"POST"});setUser(null);setDocs([]);setSections([]);setSelected(null);})}>Sign out</button>}</header>
    {error&&<p role="alert" className="error">{error}</p>}{info&&<p role="status" className="info">{info}</p>}
    {!user?<section className="auth"><p className="eyebrow">ENTERPRISE WORKSPACE</p><h1>{signup?"Create your workspace":"Welcome back"}</h1><p className="muted">Manage and inspect your organization’s knowledge.</p><form onSubmit={auth}>
    {signup&&<label>Organization<input required minLength={2} value={org} onChange={e=>setOrg(e.target.value)}/></label>}
    <label>Email<input required type="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
    <label>Password<input required type="password" minLength={signup?12:1} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/></label>
    <button disabled={busy}>{signup?"Create workspace":"Sign in"}</button></form><button className="secondary" onClick={()=>setSignup(!signup)}>{signup?"Already registered? Sign in":"Create a workspace"}</button></section>:
    <><section className="intro"><div><p className="eyebrow">{user.organization}</p><h1>Document library</h1><p className="muted">Upload business documents and inspect source-aware extracted content.</p></div><span className="muted">{user.email}</span></section>
    <div className="stats">{["All documents","Ready","Processing","Failed"].map((label,i)=><div className="panel" key={label}><small>{label}</small><strong>{i===0?docs.length:docs.filter(d=>i===1?d.status==="ready":i===2?["queued","processing"].includes(d.status):d.status==="failed").length}</strong></div>)}</div>
    <section className="panel"><h2>Upload document</h2><form className="upload" onSubmit={upload}><label>File (up to 10 MiB)<input type="file" required accept=".pdf,.docx,.xlsx,.csv,.txt,.md,.html" onChange={e=>setFile(e.target.files?.[0]??null)}/></label><label>Department<select value={department} onChange={e=>setDepartment(e.target.value)}>{departments.map(d=><option key={d}>{d}</option>)}</select></label><button disabled={busy||!file}>Upload</button></form></section>
    <section className="workspace"><div className="panel"><h2>Documents</h2>{docs.length===0?<p className="muted">No documents yet. Upload a file to get started.</p>:docs.map(d=><button key={d.id} className={"document "+(selected?.id===d.id?"active":"")} onClick={()=>{setSelected(d);setPage(0);}}><span>{d.filename}<small>{d.department} · {d.format.toUpperCase()}</small></span><span className={"status "+d.status}>{d.status}</span></button>)}</div>
    <div className="panel"><h2>Source inspection</h2>{!selected?<p className="muted">Select a document to inspect extracted sections.</p>:<><h3>{selected.filename}</h3><p className="muted">{selected.status} {selected.error??""}</p><div className="actions">{selected.status==="failed"&&<button onClick={()=>act(async()=>{await api("/documents/"+selected.id+"/retry",{method:"POST"});await refresh();})}>Retry</button>}<button className="secondary" disabled={busy||selected.status==="processing"} onClick={()=>{if(window.confirm("Delete this document?"))act(async()=>{await api("/documents/"+selected.id,{method:"DELETE"});setSelected(null);setSections([]);await refresh();});}}>Delete</button></div>{sections.map(s=><article key={s.position}><small>{s.locator}</small><p>{s.content}</p></article>)}<div className="actions"><button className="secondary" disabled={page===0} onClick={()=>setPage(p=>p-1)}>Previous</button><button className="secondary" disabled={sections.length<50} onClick={()=>setPage(p=>p+1)}>Next</button></div></>}</div></section>
    </>}
  </main>;
}
