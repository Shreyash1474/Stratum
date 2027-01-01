import type {ReactNode} from "react";
const paths:Record<string,ReactNode>={
 demo:<><rect x="3" y="4" width="18" height="14" rx="2"/><path d="m10 8 6 3-6 3zM8 21h8"/></>,
 overview:<><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
 assistant:<path d="M20 11a8 8 0 0 1-8 8H5l1.5-4A8 8 0 1 1 20 11Z"/>,
 documents:<><path d="M5 3h9l5 5v13H5zM14 3v5h5M8 13h8M8 17h6"/></>,
 search:<><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></>,
 business:<><path d="M4 4v16h16M8 15l4-5 4 2 4-7"/></>,
 contracts:<><path d="M4 3h12l3 3v12H4zM8 7h7M8 11h5M8 15h3M14 20l2 2 5-5"/></>,
 reports:<><path d="M4 3h16v18H4zM8 16v-4m4 4V8m4 8v-6"/></>,
 classification:<><rect x="3" y="4" width="7" height="6" rx="1"/><rect x="14" y="4" width="7" height="6" rx="1"/><rect x="8" y="15" width="8" height="6" rx="1"/><path d="M7 10v3l5 2 5-2v-3"/></>,
 graph:<><circle cx="12" cy="12" r="3"/><circle cx="4" cy="5" r="2"/><circle cx="20" cy="4" r="2"/><circle cx="5" cy="20" r="2"/><circle cx="20" cy="19" r="2"/><path d="m6 7 4 3m8-4-4 4m-8 8 4-4m8 4-4-4"/></>,
 entities:<><circle cx="12" cy="5" r="2"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="m11 7-5 9m7-9 5 9M7 18h10"/></>,
 privacy:<><path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z"/><path d="m9 12 2 2 4-5"/></>,
 anomalies:<><path d="M3 19h18M3 13h4l3-8 4 12 3-7h4"/></>,
 workflows:<><rect x="3" y="3" width="6" height="6" rx="1"/><rect x="15" y="15" width="6" height="6" rx="1"/><path d="M6 9v9h9m0-12h6v6"/></>,
 models:<><path d="m12 3 9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/></>,
 evaluation:<><path d="M4 4v16h16M8 15v-4m5 4V7m5 8V9"/></>,
 operations:<path d="M3 12h4l3-7 4 14 3-7h4"/>,
 audit:<><path d="M5 3h14v18H5zM8 7h8M8 11h8M8 15h5"/></>,
 settings:<><circle cx="12" cy="12" r="3"/><path d="m9 3-1 3-3 1-2 4 2 2v4l4 3 3-2 3 2 4-3v-4l2-2-2-4-3-1-1-3z"/></>,
 menu:<path d="M4 6h16M4 12h16M4 18h16"/>,
 close:<path d="m6 6 12 12M18 6 6 18"/>,
 collapse:<><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16m7-11-3 3 3 3"/></>,
 arrow:<path d="m9 6 6 6-6 6"/>,
 logout:<><path d="M11 4H4v16h7M10 12h11m-4-4 4 4-4 4"/></>,
 plus:<path d="M12 5v14M5 12h14"/>,
};
export function Icon({name,size=18}:{name:string;size?:number}){
 return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{paths[name]??paths.documents}</svg>;
}
export function Brand({compact=false}:{compact?:boolean}){
 return <div className="brand"><svg aria-hidden="true" width="29" height="29" viewBox="0 0 32 32" fill="none"><path d="M16 3 29 10 16 17 3 10 16 3Z" fill="currentColor"/><path d="m3 16 13 7 13-7M3 22l13 7 13-7" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round"/></svg>{!compact&&<span>stratum</span>}</div>;
}
