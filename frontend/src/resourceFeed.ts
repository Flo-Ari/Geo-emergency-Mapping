import type {ExternalResource} from './types/external'
/** Stable time ordering with an ID tie-breaker, independent of arrival order. */
export function mergeResources(existing:ExternalResource[],incoming:ExternalResource[],time:'discovered_at'|'imported_at'='discovered_at'){
 const byId=new Map(existing.map(item=>[item.id,item]));for(const item of incoming)byId.set(item.id,item)
 return [...byId.values()].sort((a,b)=>Date.parse(b[time])-Date.parse(a[time])||b.id-a.id)
}
/** Closing a popup persists across viewport and layer repaints; an explicit click opens it again. */
export function reportSelection(){
 let last:object|undefined,open:number|undefined
 return {sync(items:{id:number}[]){const newest=items.at(-1);if(newest&&newest!==last){last=newest;open=newest.id}return open},close(){open=undefined},toggle(ids:number[]){open=open!==undefined&&ids.includes(open)?undefined:ids[0];return open},get current(){return open}}
}

export type ReportState=ReturnType<typeof reportSelection>
