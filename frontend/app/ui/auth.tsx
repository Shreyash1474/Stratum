"use client";
import {useState,type FormEvent} from "react";
import {api,resetApiSession,announceSessionChange} from "./api";
import {Brand,Icon} from "./icons";
import {ThemeSelect} from "./theme";
import type {User} from "./types";
export function AuthView({onLogin,message}:{onLogin:(u:User)=>void;message:string}){
 const [mode,setMode]=useState<"login"|"register"|"invite">("login");
 const [email,setEmail]=useState(""),[password,setPassword]=useState(""),[organization,setOrganization]=useState(""),[token,setToken]=useState(""),[visible,setVisible]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function submit(e:FormEvent){
  e.preventDefault();if(busy)return;setBusy(true);setError("");
  try{
   await api("/auth/"+(mode==="invite"?"accept-invite":mode),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password,...(mode==="register"?{organization}:mode==="invite"?{token}:{})})});
   const user=await api<User>("/auth/me");resetApiSession(true);announceSessionChange();setPassword("");setToken("");onLogin(user);
  }catch(e){setError(e instanceof Error?e.message:"Authentication failed")}finally{setBusy(false)}
 }
 return <main className="auth-layout"><section className="auth-brand-side"><Brand/><div className="auth-positioning"><div className="layer-illustration" aria-hidden="true"><div/><div/><div/></div><h1>Enterprise knowledge,<br/>grounded in evidence.</h1><p>Document intelligence, retrieval, and business analytics in one workspace.</p><ul><li><Icon name="documents"/>Source-linked document intelligence</li><li><Icon name="search"/>Hybrid search and grounded answers</li><li><Icon name="privacy"/>Organization-scoped access</li></ul></div><footer className="auth-credit"><small>stratum · Enterprise knowledge intelligence</small><small className="developer-credit">Developed by <strong>Shreyash Dubey</strong></small></footer></section>
 <section className="auth-right"><div className="auth-theme"><ThemeSelect/></div><div className="auth"><div className="auth-mobile-brand"><Brand/></div><h1>{mode==="login"?"Sign in to stratum":mode==="register"?"Create your workspace":"Accept an invitation"}</h1><p className="muted">{mode==="login"?"Use your workspace credentials.":mode==="register"?"Create an organization and owner account.":"Join the organization that invited you."}</p>
 {message&&!error&&<p role="status" className="info">{message}</p>}{error&&<p role="alert" className="error">{error}</p>}
 <form onSubmit={submit}>
 {mode==="register"&&<label>Organization<input required minLength={2} maxLength={120} autoComplete="organization" value={organization} onChange={e=>setOrganization(e.target.value)}/></label>}
 {mode==="invite"&&<label>Invitation token<input required minLength={30} maxLength={100} autoComplete="off" value={token} onChange={e=>setToken(e.target.value)}/></label>}
 <label>Email address<input required type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
 <div className="password-group"><label htmlFor="auth-password">Password</label><span className="password-field"><input id="auth-password" required type={visible?"text":"password"} minLength={mode==="login"?1:12} maxLength={128} autoComplete={mode==="login"?"current-password":"new-password"} value={password} onChange={e=>setPassword(e.target.value)}/><button className="secondary" type="button" aria-pressed={visible} onClick={()=>setVisible(v=>!v)}>{visible?"Hide":"Show"}</button></span></div>
 {mode!=="login"&&<small>Use at least 12 characters.</small>}
 <button disabled={busy}>{busy?"Please wait…":mode==="login"?"Sign in":mode==="register"?"Create workspace":"Join workspace"}</button></form>
 <div className="auth-links">{(["login","register","invite"] as const).filter(m=>m!==mode).map(m=><button disabled={busy} className="secondary" key={m} onClick={()=>{setMode(m);setError("");setPassword("");setToken("");setVisible(false)}}>{m==="login"?"Already registered? Sign in":m==="register"?"Create a workspace":"I have an invitation"}</button>)}</div><small className="developer-credit auth-mobile-credit">Developed by <strong>Shreyash Dubey</strong></small></div></section></main>;
}
