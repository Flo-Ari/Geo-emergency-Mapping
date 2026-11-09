/** Keep only the latest pointer sample and perform at most one update per display frame. */
export function frameQueue<T>(paint:(sample:T)=>void,request=(callback:FrameRequestCallback)=>requestAnimationFrame(callback),cancel=(id:number)=>cancelAnimationFrame(id)){
 let id:number|undefined,latest:T
 return {push(sample:T){latest=sample;if(id===undefined)id=request(()=>{id=undefined;paint(latest)})},cancel(){if(id!==undefined)cancel(id);id=undefined}}
}
