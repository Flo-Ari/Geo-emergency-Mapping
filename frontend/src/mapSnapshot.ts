import {constrainBox} from './thematicLayout'
import {drawThematicDecorations,type ThematicOptions} from './thematic'
export interface MapSnapshot {canvas:HTMLCanvasElement;metersPerPixel:number;mode:'2d'|'3d';capturedAt:string}
/** The map is an immutable pixel snapshot: never project its features again. */
export function renderSnapshotThematic(canvas:HTMLCanvasElement,snapshot:MapSnapshot,options:ThematicOptions,categories:string[]){
 const w=options.layout==='landscape'?1800:1280,h=options.layout==='landscape'?1200:1800;canvas.width=w;canvas.height=h;const ctx=canvas.getContext('2d')!
 const repaint=(updated:ThematicOptions)=>{const box=constrainBox(updated.widgets.map),tw=box.width*w,th=box.height*h,scale=Math.min(tw/snapshot.canvas.width,th/snapshot.canvas.height),dw=snapshot.canvas.width*scale,dh=snapshot.canvas.height*scale,x=box.x*w+(tw-dw)/2,y=box.y*h+(th-dh)/2;ctx.clearRect(0,0,w,h);ctx.fillStyle='white';ctx.fillRect(0,0,w,h);if(updated.visible.map)ctx.drawImage(snapshot.canvas,x,y,dw,dh);drawThematicDecorations(ctx,updated,w,h,categories,0,snapshot.metersPerPixel/scale)}
 repaint(options);return {repaint,width:w,height:h}
}
