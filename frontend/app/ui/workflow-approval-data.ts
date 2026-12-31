// Validate the recorded checkpoint identity and expected transition before another mutation.
export type Tool={name:string;arguments:Record<string,unknown>};
export type Checkpoint={id:string;tool_name:string;status:string;approval_state:string;expires_at:string;attempts:number};
export const validExecutionId=(value:string)=>/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
export function checkpoint(value:unknown,tool:string,id:string|null,status:string,approval:string):Checkpoint{
 if(!value||typeof value!=="object")throw new Error("Missing execution checkpoint");
 const c=value as Checkpoint;
 if(typeof c.id!=="string"||!validExecutionId(c.id)||(id!==null&&id!==c.id)||c.tool_name!==tool)throw new Error("Execution identity mismatch");
 if(c.status!==status||c.approval_state!==approval)throw new Error("Unexpected checkpoint state; inspect the execution before continuing.");
 if(typeof c.expires_at!=="string"||!Number.isFinite(Date.parse(c.expires_at))||!Number.isInteger(c.attempts)||c.attempts<0)throw new Error("Invalid checkpoint metadata");
 return c;
}
export const actionSnapshot=(tool:Tool):Tool=>JSON.parse(JSON.stringify(tool));
