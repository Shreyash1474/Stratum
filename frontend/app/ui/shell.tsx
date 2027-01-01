"use client";
import {useEffect,useRef,useState,type ReactNode,type KeyboardEvent} from "react";
import {api} from "./api";
import {Brand,Icon} from "./icons";
import {ThemeSelect,chooseTheme} from "./theme";
import type {Doc,User} from "./types";
export const groups=[
 {name:"Workspace",items:[["overview","Overview"],["demo","Demo guide"],["assistant","Knowledge assistant"],["documents","Document library"]]},
 {name:"Intelligence",items:[["search","Intelligence canvas"],["graph","Knowledge graph"],["business","Financial intelligence"],["contracts","Contract & policy"],["workflows","Agent workflows"],["reports","Business reports"]]},
 {name:"Machine learning",items:[["classification","Classification"],["entities","Entity intelligence"],["anomalies","Anomaly detection"],["models","Model registry"]]},
 {name:"Assurance",items:[["evaluation","Evaluation evidence"],["operations","Operational diagnostics"],["audit","Security audit"]]},
 {name:"Administration",items:[["privacy","Privacy & data protection"],["settings","Organization settings"]]},
] as const;
export type View=typeof groups[number]["items"][number][0];
export const pages:ReadonlyArray<readonly [View,string]>=groups.flatMap(g=>g.items as ReadonlyArray<readonly [View,string]>);
export function isView(value:string):value is View{return pages.some(([id])=>id===value)}
type Command={id:string;title:string;detail:string;run:()=>void};
type Conversation={id:string;title:string};
export function Shell({user,view,navigate,onLogout,busy,status,onDocument,onConversation,children}:{user:User;view:View;navigate:(v:View)=>void;onLogout:()=>void;busy:boolean;status:"loading"|"connected"|"unavailable";onDocument:(doc:Doc)=>void;onConversation:(id:string|null)=>void;children:ReactNode}){
 const [collapsed,setCollapsed]=useState(false),[query,setQuery]=useState(""),[selected,setSelected]=useState(0),[docs,setDocs]=useState<Doc[]>([]),[convs,setConvs]=useState<Conversation[]>([]),[paletteBusy,setPaletteBusy]=useState(false),[paletteError,setPaletteError]=useState("");
 const palette=useRef<HTMLDialogElement>(null),drawer=useRef<HTMLDialogElement>(null),search=useRef<HTMLInputElement>(null),request=useRef<AbortController|null>(null),commandButtons=useRef<(HTMLButtonElement|null)[]>([]);
 const main=useRef<HTMLElement>(null),previousView=useRef(view);
 useEffect(()=>{if(previousView.current===view)return;previousView.current=view;main.current?.focus({preventScroll:true})},[view]);
 const title=pages.find(([id])=>id===view)?.[1]??"Workspace";
 const area=groups.find(g=>g.items.some(([id])=>id===view))?.name??"Workspace";
 function go(v:View){drawer.current?.close();palette.current?.close();navigate(v);if(v===view)main.current?.focus({preventScroll:true})}
 function openPalette(){
  if(palette.current?.open)return;
  setQuery("");setSelected(0);setDocs([]);setConvs([]);setPaletteBusy(true);setPaletteError("");
  drawer.current?.close();palette.current?.showModal();search.current?.focus();
  request.current?.abort();const ctrl=new AbortController();request.current=ctrl;
  Promise.allSettled([api<Doc[]>("/documents?limit=100",{signal:ctrl.signal}),api<Conversation[]>("/conversations",{signal:ctrl.signal})]).then(([d,c])=>{
   if(ctrl.signal.aborted)return;
   if(d.status==="fulfilled"&&Array.isArray(d.value))setDocs(d.value);
   if(c.status==="fulfilled"&&Array.isArray(c.value))setConvs(c.value);
   if(d.status==="rejected"||c.status==="rejected")setPaletteError("Some authorized results could not be loaded.");
   setPaletteBusy(false);
  });
 }
 useEffect(()=>{
  const listener=(e:globalThis.KeyboardEvent)=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();openPalette()}};
  window.addEventListener("keydown",listener);return()=>{window.removeEventListener("keydown",listener);request.current?.abort()};
 },[]);
 const commands:Command[]=[
  {id:"new",title:"New conversation",detail:"Action",run:()=>onConversation(null)},
  ...(["light","dark","system"] as const).map(t=>({id:"theme-"+t,title:"Switch to "+t+" theme",detail:"Appearance",run:()=>chooseTheme(t)})),
  ...pages.map(([id,name])=>({id,title:name,detail:"Page",run:()=>navigate(id)})),
  ...docs.map(d=>({id:"doc-"+d.id,title:d.filename,detail:d.department+" · v"+d.version,run:()=>onDocument(d)})),
  ...convs.map(c=>({id:"conversation-"+c.id,title:c.title,detail:"Conversation",run:()=>onConversation(c.id)})),
 ];
 const matches=commands.filter(c=>(c.title+" "+c.detail).toLowerCase().includes(query.trim().toLowerCase())).slice(0,40);
 const current=Math.min(selected,Math.max(0,matches.length-1));
 function execute(c:Command){palette.current?.close();c.run()}
 function keys(e:KeyboardEvent<HTMLInputElement>){
  if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();if(!matches.length)return;const next=Math.max(0,Math.min(matches.length-1,current+(e.key==="ArrowDown"?1:-1)));setSelected(next);commandButtons.current[next]?.scrollIntoView({block:"nearest"})}
  if(e.key==="Enter"&&matches[current]){e.preventDefault();execute(matches[current])}
 }
 function nav(compact:boolean){return <nav className="shell-nav" aria-label="Workspace navigation">{groups.map(g=><div key={g.name} className="nav-group"><p className="nav-label">{g.name}</p>{g.items.map(([id,name])=><button key={id} type="button" title={name} aria-label={name} aria-current={view===id?"page":undefined} className={"nav-item"+(view===id?" active":"")} onClick={()=>go(id)}><Icon name={id}/>{!compact&&<span>{name}</span>}</button>)}</div>)}</nav>}
 return <div className={"app-shell"+(collapsed?" rail-collapsed":"")}>
  <a href="#workspace-main" className="skip-link" onClick={e=>{e.preventDefault();main.current?.focus();main.current?.scrollIntoView({block:"start"})}}>Skip to workspace</a>
  <aside className="shell-rail"><div className="rail-brand"><Brand compact={collapsed}/><button className="icon-button" aria-label={collapsed?"Expand navigation":"Collapse navigation"} onClick={()=>setCollapsed(x=>!x)}><Icon name="collapse"/></button></div><div className="rail-org" title={user.organization}><span className="org-avatar">{user.organization.slice(0,2).toUpperCase()}</span>{!collapsed&&<div><strong>{user.organization}</strong><small>{user.role==="owner"?"Organization owner":"Organization member"}</small></div>}</div>{nav(collapsed)}<div className="rail-footer"><div className="rail-status"><span className={"connection-dot "+status}/>{!collapsed&&<span>{status==="connected"?"Workspace connected":status==="loading"?"Connecting…":"Connection unavailable"}</span>}</div>{!collapsed&&<small className="developer-credit">Developed by <strong>Shreyash Dubey</strong></small>}</div></aside>
  <div className="shell-body"><header className="shell-header"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={()=>drawer.current?.showModal()}><Icon name="menu"/></button><div className="breadcrumbs"><span>{area}</span><Icon name="arrow" size={14}/><strong>{title}</strong></div><div className="header-actions"><button className="secondary command-trigger" onClick={openPalette} aria-label="Search commands"><Icon name="search"/><span>Search</span><kbd>Ctrl K</kbd></button><ThemeSelect/><details className="profile-menu"><summary aria-label="Account menu"><span className="profile-avatar">{user.email.slice(0,1).toUpperCase()}</span></summary><div className="profile-popover"><strong>{user.email}</strong><small>{user.organization} · {user.role}</small><button className="secondary" onClick={()=>go("settings")}>Organization settings</button><button disabled={busy} className="secondary" onClick={onLogout}><Icon name="logout"/> Sign out</button></div></details></div></header><main ref={main} id="workspace-main" aria-label={title} className="shell-content" tabIndex={-1}>{children}</main></div>
  <dialog ref={drawer} className="navigation-drawer" aria-label="Workspace navigation"><div className="drawer-heading"><Brand/><button className="icon-button" aria-label="Close navigation" onClick={()=>drawer.current?.close()}><Icon name="close"/></button></div>{nav(false)}<footer className="drawer-credit"><small className="developer-credit">Developed by <strong>Shreyash Dubey</strong></small></footer></dialog>
  <dialog ref={palette} className="command-palette" aria-label="Command palette" onClose={()=>{request.current?.abort();setDocs([]);setConvs([]);setQuery("")}}><div className="palette-search"><Icon name="search"/><input ref={search} aria-describedby="palette-keyboard-help" aria-controls="palette-results" aria-label="Search authorized documents, conversations and pages" placeholder="Search pages, documents, conversations…" value={query} onKeyDown={keys} onChange={e=>{setQuery(e.target.value);setSelected(0)}}/><button className="icon-button" aria-label="Close command palette" onClick={()=>palette.current?.close()}><Icon name="close"/></button></div><div id="palette-results" className="palette-results"><p className="sr-only" role="status">{matches.length} matching commands{matches[current]?". Selected: "+matches[current].title:""}</p>{paletteBusy&&<p role="status" className="muted">Loading authorized results…</p>}{paletteError&&<p role="alert" className="muted">{paletteError}</p>}{!matches.length&&<p className="muted">No matching commands.</p>}{matches.map((c,i)=><button ref={el=>{commandButtons.current[i]=el}} className={"palette-result"+(i===current?" active":"")} key={c.id} onClick={()=>execute(c)}><span>{c.title}</span><small>{c.detail}</small></button>)}</div><footer><small id="palette-keyboard-help">↑ ↓ Navigate · Enter Open · Esc Close · Searches first 100 accessible documents</small></footer></dialog>
 </div>;
}
