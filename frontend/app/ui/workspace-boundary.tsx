"use client";
import {Component,type ReactNode} from "react";

// Catch render failures within a workspace, not async request failures.
// Never expose exception messages, stack traces or server payloads.
export class WorkspaceBoundary extends Component<{children:ReactNode},{failed:boolean}>{
 state={failed:false};
 static getDerivedStateFromError(){return {failed:true}}
 render(){
  if(!this.state.failed)return this.props.children;
  return <section className="panel" role="alert"><h2>Workspace could not be displayed</h2><p>Return to another workspace or reload this view. A previously submitted action may still have completed; check its status before submitting again.</p><button type="button" className="secondary" onClick={()=>this.setState({failed:false})}>Reload this view</button></section>;
 }
}
