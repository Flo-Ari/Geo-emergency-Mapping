/** Shared, lightweight texture origin. No tile reads, image encoding or extra WebGL viewer. */
let x=0, y=0, frame=0
export function moveGlass(dx:number,dy:number) {
  x=(x+dx)%480; y=(y+dy)%360
  if(frame)return
  frame=requestAnimationFrame(()=>{frame=0;const style=document.documentElement.style;style.setProperty('--flow-field-x',`${x}px`);style.setProperty('--flow-field-y',`${y}px`)})
}
export function bindGlassDrag(element:HTMLElement) {
  let pointer:number|undefined, lastX=0,lastY=0
  const down=(e:PointerEvent)=>{if(e.button!==0)return;pointer=e.pointerId;lastX=e.clientX;lastY=e.clientY}
  const move=(e:PointerEvent)=>{if(e.pointerId!==pointer||!(e.buttons&1))return;moveGlass(e.clientX-lastX,e.clientY-lastY);lastX=e.clientX;lastY=e.clientY}
  const up=()=>{pointer=undefined}
  element.addEventListener('pointerdown',down);window.addEventListener('pointermove',move);window.addEventListener('pointerup',up);window.addEventListener('pointercancel',up)
  return ()=>{element.removeEventListener('pointerdown',down);window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',up);window.removeEventListener('pointercancel',up)}
}
