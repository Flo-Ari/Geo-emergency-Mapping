import {symbolColors,type SymbolKind} from './mapInteractions'
import type {ExternalResource} from './types/external'
import {resourceHeading} from './resourceFeed'
export const REPORT_WIDTH=460,REPORT_HEADER=52,REPORT_ROW=190,REPORT_GUTTER=22
export function reportCardLayout(count:number){return {width:REPORT_WIDTH,height:REPORT_HEADER+Math.min(2,Math.max(1,count))*REPORT_ROW+16,scroll:count>2}}
/** High-DPI texture; empty scrollbar space is reserved without drawing a track until needed. */
export function reportBillboard(items:ExternalResource[],offset=0){
 const {width:w,height:h,scroll}=reportCardLayout(items.length),canvas=document.createElement('canvas');canvas.width=w*2;canvas.height=h*2
 const ctx=canvas.getContext('2d')!;ctx.scale(2,2)
 ctx.fillStyle='#fffffff2';ctx.beginPath();ctx.roundRect(0,0,w,h,10);ctx.fill();ctx.strokeStyle='#739ab7';ctx.lineWidth=1;ctx.stroke()
 ctx.fillStyle='#152f43';ctx.font='bold 26px sans-serif';ctx.fillText(resourceHeading(items),16,34);ctx.font='30px sans-serif';ctx.fillText('×',w-35,34)
 function wrap(text:string,x:number,y:number,max:number,font:string,lineHeight=28){ctx.font=font;let line='',row=0;for(const char of text){if(ctx.measureText(line+char).width>w-54){ctx.fillText(row===max-1?line.slice(0,-1)+'…':line,x,y+row*lineHeight);line='';if(++row>=max)return}line+=char}if(line)ctx.fillText(line,x,y+row*lineHeight)}
 items.slice(offset,offset+2).forEach((item,index)=>{const y=REPORT_HEADER+index*REPORT_ROW;ctx.strokeStyle='#c8d7e0';ctx.beginPath();ctx.moveTo(16,y);ctx.lineTo(w-REPORT_GUTTER-8,y);ctx.stroke();ctx.fillStyle='#183c52';wrap(item.name,16,y+26,2,'bold 24px sans-serif');ctx.fillStyle='#375467';wrap(item.content===item.name?item.importer:item.content.slice(0,180),16,y+86,2,'22px sans-serif',26);wrap(item.location.name+' · '+item.location.precision,16,y+140,1,'20px sans-serif');if(item.meta.url){ctx.fillStyle='#0879a5';ctx.font='22px sans-serif';ctx.fillText('了解详情 ↗',16,y+174)}})
 if(scroll){const top=REPORT_HEADER+6,height=h-top-16,thumb=Math.max(24,height*2/items.length),y=top+(height-thumb)*offset/Math.max(1,items.length-2);ctx.fillStyle='#e2ebf0';ctx.fillRect(w-16,top,5,height);ctx.fillStyle='#10288C';ctx.fillRect(w-16,y,5,thumb)}
 return canvas
}

export function reportMarker(count:number,color:string){
 const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64
 const ctx=canvas.getContext('2d')!;ctx.beginPath();ctx.arc(32,32,28,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=4;ctx.stroke()
 ctx.fillStyle='white';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 28px sans-serif';ctx.fillText(count>1?String(count):'●',32,33,48)
 return canvas
}

export function symbolMarker(kind:SymbolKind){
 const canvas=document.createElement('canvas');canvas.width=80;canvas.height=80;const ctx=canvas.getContext('2d')!;ctx.fillStyle=symbolColors[kind];ctx.beginPath();ctx.roundRect(3,3,74,74,16);ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='white';ctx.font='bold 52px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(({arrow:'➤',evacuation:'➤'})[kind],40,43);return canvas
}
