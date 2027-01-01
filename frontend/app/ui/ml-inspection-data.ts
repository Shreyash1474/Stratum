// Derived inspection views only: do not change scores, flags or model selection.
export function matrixMetrics(labels:string[],matrix:number[][]){
 if(!labels.length||new Set(labels).size!==labels.length||matrix.length!==labels.length||
    matrix.some(row=>row.length!==labels.length||row.some(n=>!Number.isSafeInteger(n)||n<0)))return null;
 const total=matrix.flat().reduce((a,b)=>a+b,0);
 if(!Number.isSafeInteger(total))return null;
 const ratio=(n:number,d:number)=>d?n/d:null;
 return labels.map((label,i)=>{
  const support=matrix[i].reduce((a,b)=>a+b,0),predicted=matrix.reduce((n,row)=>n+row[i],0),tp=matrix[i][i];
  const precision=ratio(tp,predicted),recall=ratio(tp,support);
  return {label,support,predicted,precision,recall,f1:ratio(2*tp,support+predicted),shares:matrix[i].map(n=>ratio(n,support))};
 });
}
export function scoreHistogram(scores:number[],count=10){
 if(!Number.isInteger(count)||count<1||count>50||!scores.length||scores.some(s=>!Number.isFinite(s)))return [];
 let low=scores[0],high=low;
 for(const score of scores){low=Math.min(low,score);high=Math.max(high,score)}
 if(low===high)return [{start:low,end:high,count:scores.length}];
 const width=(high-low)/count;
 if(!Number.isFinite(width)||width<=0)return [];
 const bins=Array.from({length:count},(_,i)=>({start:low+width*i,end:i===count-1?high:low+width*(i+1),count:0}));
 for(const score of scores)bins[Math.min(count-1,Math.max(0,Math.floor((score-low)/width)))].count++;
 return bins;
}
export function statusCounts(rows:readonly {status:string}[]){
 const counts=new Map<string,number>();
 for(const row of rows)counts.set(row.status,(counts.get(row.status)??0)+1);
 return Array.from(counts,([status,count])=>({status,count})).sort((a,b)=>a.status.localeCompare(b.status));
}
export function reviewCounts(rows:readonly {flagged:boolean;review_status:string}[]){
 return statusCounts(rows.filter(r=>r.flagged).map(r=>({status:r.review_status})));
}
export function defaultValueColumn(columns:readonly {name:string;kinds:Record<string,number>}[]){
 return columns.find(c=>(c.kinds.number??0)>0&&Object.entries(c.kinds).every(([k,v])=>k==="number"||!v))?.name??columns[0]?.name??"";
}
