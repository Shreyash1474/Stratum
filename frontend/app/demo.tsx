"use client";
import {demoSteps,architectureLayers} from "./ui/demo-data";
import {Icon} from "./ui/icons";
import type {View} from "./ui/shell";

export function DemoGuide({navigate,investigate}:{navigate:(v:View)=>void;investigate:(q:string)=>void}){
 return <section className="demo-guide">
  <header className="intro"><div><h1>Demo guide</h1><p className="muted">A nine-minute walkthrough of the real Stratum workspace.</p></div></header>
  <section className="panel demo-prerequisites"><h2>Before presenting</h2><p>Use an authenticated demo organization with ready fictional documents. Do not upload confidential material. The guide does not seed files, run searches, approve tools or initiate hosted inference.</p><div className="actions"><button className="secondary" onClick={()=>navigate("documents")}>Check demo documents</button><button className="secondary" onClick={()=>navigate("privacy")}>Review privacy controls</button></div></section>
  <div className="demo-layout">
   <section aria-labelledby="demo-walkthrough"><h2 id="demo-walkthrough">Walkthrough</h2><ol className="demo-steps">{demoSteps.map((step,i)=><li key={step.id} className="panel demo-step"><div className="demo-step-head"><span className="demo-index" aria-hidden="true">{String(i+1).padStart(2,"0")}</span><div><h3>{step.title}</h3><small>{step.minutes} min</small></div></div><p>{step.instructions}</p>{step.query&&<blockquote className="demo-question">{step.query}</blockquote>}<p className="demo-explain"><strong>Explain:</strong> {step.explain}</p><button type="button" onClick={()=>step.query?investigate(step.query):navigate(step.destination)}>{step.action}<Icon name="arrow" size={16}/></button></li>)}</ol></section>
   <aside className="panel demo-architecture" aria-labelledby="demo-code"><h2 id="demo-code">Architecture &amp; code map</h2><p className="muted">Follow the request through the repository during a technical walkthrough.</p><ol>{architectureLayers.map(layer=><li key={layer.title}><h3>{layer.title}</h3><p>{layer.detail}</p><ul>{layer.files.map(file=><li key={file}><code>{file}</code></li>)}</ul></li>)}</ol><p className="muted">This is a local prototype. Show real results, explain trade-offs, and distinguish verified functionality from unfinished checks.</p></aside>
  </div>
  <section className="panel"><h2>Optional grounded answer</h2><p>Open the assistant only if you explicitly want to generate an answer. Use fictional evidence, check the provider and privacy policy, and review citations. Hosted generation requires consent where applicable; provider capacity may be unavailable.</p><button className="secondary" onClick={()=>navigate("assistant")}>Open knowledge assistant</button></section>
 </section>;
}
