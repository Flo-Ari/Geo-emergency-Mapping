/** Linear, delta-proportional wheel motion. Native thumb dragging and keyboard scrolling stay native. */
export class WheelMotion {
  position:number
  target:number
  private speed=0
  constructor(position:number){this.position=this.target=position}
  push(delta:number,max:number){
    if(Math.sign(delta)!==Math.sign(this.target-this.position))this.target=this.position
    this.target=Math.max(0,Math.min(max,this.target+delta))
    this.speed=Math.max(.05,Math.abs(this.target-this.position)/120)
  }
  advance(milliseconds:number,max:number){
    this.target=Math.max(0,Math.min(max,this.target))
    const remaining=this.target-this.position,amount=Math.min(Math.abs(remaining),this.speed*Math.min(40,Math.max(0,milliseconds)))
    this.position=Math.max(0,Math.min(max,this.position+Math.sign(remaining)*amount))
    return this.position
  }
  get done(){return Math.abs(this.target-this.position)<.01}
}
export function wheelPixels(delta:number,mode:number,lineHeight:number,pageHeight:number){return delta*(mode===1?lineHeight:mode===2?pageHeight:1)}
export function installSmoothScrolling(doc:Document){
  const win=doc.defaultView!
  type State={motion:WheelMotion;frame:number;last:number;expected:number}
  const active=new Map<HTMLElement,State>()
  function stop(element:HTMLElement){const state=active.get(element);if(state){win.cancelAnimationFrame(state.frame);active.delete(element)}}
  function stopAll(){for(const el of active.keys())stop(el)}
  function step(element:HTMLElement,state:State,time:number){
    if(!element.isConnected||Math.abs(element.scrollTop-state.expected)>1){stop(element);return}
    element.scrollTop=state.motion.advance(time-state.last,element.scrollHeight-element.clientHeight)
    state.expected=element.scrollTop;state.last=time
    if(state.motion.done)active.delete(element);else state.frame=win.requestAnimationFrame(t=>step(element,state,t))
  }
  function wheel(event:WheelEvent){
    if(event.defaultPrevented||event.ctrlKey||event.metaKey||event.shiftKey||Math.abs(event.deltaX)>Math.abs(event.deltaY)||!event.deltaY)return
    const target=event.target instanceof Element?event.target:null
    if(!target||target.closest('.map-canvas,select,input[type=number],input[type=range]'))return
    let element:HTMLElement|null=target instanceof HTMLElement?target:target.parentElement
    while(element&&element!==doc.documentElement){
      const style=win.getComputedStyle(element),max=element.scrollHeight-element.clientHeight
      if(max>1&&/^(auto|scroll)$/.test(style.overflowY)){
        const old=active.get(element),position=old?.motion.target??element.scrollTop
        if(event.deltaY<0&&position>0||event.deltaY>0&&position<max){
          const lineHeight=parseFloat(style.lineHeight)||16,delta=wheelPixels(event.deltaY,event.deltaMode,lineHeight,element.clientHeight)
          event.preventDefault()
          if(win.matchMedia('(prefers-reduced-motion: reduce)').matches){stop(element);element.scrollTop=Math.max(0,Math.min(max,element.scrollTop+delta));return}
          const state=old??{motion:new WheelMotion(element.scrollTop),frame:0,last:win.performance.now(),expected:element.scrollTop}
          state.motion.push(delta,max)
          if(!old){active.set(element,state);state.frame=win.requestAnimationFrame(t=>step(element!,state,t))}
          return
        }
      }
      element=element.parentElement
    }
  }
  doc.addEventListener('wheel',wheel,{passive:false})
  doc.addEventListener('pointerdown',stopAll,true);doc.addEventListener('keydown',stopAll,true)
  return ()=>{stopAll();doc.removeEventListener('wheel',wheel);doc.removeEventListener('pointerdown',stopAll,true);doc.removeEventListener('keydown',stopAll,true)}
}
