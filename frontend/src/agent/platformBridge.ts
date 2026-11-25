import {api} from '../api/client'
export interface BrowserCommand {id:number;action:string;arguments:Record<string,any>}
export function startPlatformBridge(execute:(action:string,args:Record<string,any>)=>Promise<Record<string,any>>){
 let stopped=false,busy=false
 async function tick(){if(stopped||busy)return;busy=true;try{const queue=await api.platformPending();for(const item of queue){if(stopped)break;try{await api.platformClaim(item.id)}catch{continue}try{const result=await execute(item.action,item.arguments);await api.platformComplete(item.id,{status:'completed',result})}catch(e){await api.platformComplete(item.id,{status:'failed',result:{error:(e as Error).message}}).catch(()=>{})}}}catch{/* No account yet or temporary network failure; preserve queued tasks. */}finally{busy=false}}
 const timer=setInterval(()=>void tick(),1200);void tick();return()=>{stopped=true;clearInterval(timer)}
}
export async function requestBrowserCommand(action:string,arguments_:Record<string,any>){const result=await api.platformRun(action,arguments_);if(result.error)throw new Error(result.error);if(!result.artifact&&result.status&&result.status!=='completed')throw new Error(result.message||'任务尚未完成');return result}
