// Snapshots are JSON responses. Retain identity only for exactly equal serialized
// data, including permission and version fields. A changed order also updates UI.
export function retainEqualSnapshot<T>(previous:T,next:T):T{
 return previous===next||JSON.stringify(previous)===JSON.stringify(next)?previous:next;
}

// A visible tab refreshes at the existing cadence and immediately on return.
// A hidden tab does not initiate new periodic requests.
export function observeVisibleRefresh(tick:()=>void,intervalMs=5000):()=>void{
 const refresh=()=>{if(document.visibilityState==="visible")tick()};
 const timer=window.setInterval(refresh,intervalMs);
 window.addEventListener("focus",refresh);
 document.addEventListener("visibilitychange",refresh);
 return()=>{window.clearInterval(timer);window.removeEventListener("focus",refresh);document.removeEventListener("visibilitychange",refresh)};
}
