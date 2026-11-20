import {drawThematicDecorations,type ThematicOptions,type LegendEntry} from './thematic'
export interface MapSnapshot {canvas:HTMLCanvasElement;metersPerPixel:number;mode:'2d'|'3d';capturedAt:string}
export function thematicMapFrame(options:ThematicOptions,w:number,h:number){
 const titles=options.elements.filter(e=>e.visible&&e.kind==='title'&&e.box.y<.15),top=titles.length?Math.max(...titles.map(e=>e.box.y+Math.min(e.box.height,(16+e.fontSize*(1+(e.text.split('\n').length-1)*1.25))/h)))+.02:.02;
 return options.mapBox??{x:.02,y:top,width:.96,height:Math.max(.1,.98-top-.065)}
}
/** Preserve the captured camera. The page and independent elements remain editable. */
export function renderSnapshotThematic(canvas:HTMLCanvasElement,snapshot:MapSnapshot,options:ThematicOptions,entries:LegendEntry[]){
 const w=options.layout==='landscape'?1800:1280,h=options.layout==='landscape'?1200:1800;canvas.width=w;canvas.height=h;const ctx=canvas.getContext('2d')!;
 const repaint=(updated:ThematicOptions)=>{
  const frame=thematicMapFrame(updated,w,h),width=w*frame.width,height=h*frame.height,scale=Math.max(width/snapshot.canvas.width,height/snapshot.canvas.height),sw=width/scale,sh=height/scale;
  ctx.clearRect(0,0,w,h);ctx.fillStyle='#fff';ctx.fillRect(0,0,w,h);ctx.drawImage(snapshot.canvas,(snapshot.canvas.width-sw)/2,(snapshot.canvas.height-sh)/2,sw,sh,w*frame.x,h*frame.y,width,height);drawThematicDecorations(ctx,updated,w,h,entries,snapshot.metersPerPixel/scale)
 };
 repaint(options);return {repaint,width:w,height:h}
}
