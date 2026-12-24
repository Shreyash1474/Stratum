"use client";
import {useEffect,useState} from "react";
export type Theme="light"|"dark"|"system";
export const THEME_KEY="stratum-theme";
const THEME_EVENT="stratum:theme";
export function chooseTheme(t:Theme){
 try{localStorage.setItem(THEME_KEY,t)}catch{}
 document.documentElement.dataset.theme=t==="system"?(window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"):t;
 window.dispatchEvent(new CustomEvent<Theme>(THEME_EVENT,{detail:t}));
}
export function ThemeSelect(){
  const [choice,setChoice]=useState<Theme|null>(null);
  useEffect(()=>{
  try{const t=localStorage.getItem(THEME_KEY);setChoice(t==="dark"||t==="light"?t:"system")}catch{setChoice("system")}
  const receive=(e:Event)=>setChoice((e as CustomEvent<Theme>).detail);
  window.addEventListener(THEME_EVENT,receive);return()=>window.removeEventListener(THEME_EVENT,receive)
 },[]);
  useEffect(()=>{
    if(choice===null)return;
    const media=window.matchMedia("(prefers-color-scheme: light)");
    const apply=()=>{document.documentElement.dataset.theme=choice==="system"?(media.matches?"light":"dark"):choice};
    apply();media.addEventListener("change",apply);
    return()=>media.removeEventListener("change",apply);
  },[choice]);
  function update(t:Theme){setChoice(t);chooseTheme(t)}
  return <label className="theme-control"><span>Theme</span><select aria-label="Color theme" value={choice??"system"} onChange={e=>update(e.target.value as Theme)}><option value="system">System</option><option value="dark">Dark</option><option value="light">Light</option></select></label>;
}
