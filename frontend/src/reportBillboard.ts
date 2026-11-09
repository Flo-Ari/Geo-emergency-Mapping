import {symbolColors,type SymbolKind} from './mapInteractions'
import type {ExternalResource} from './types/external'
/** Canvas becomes a Cesium billboard texture, anchored to the geographic position. */
export function reportBillboard(items:ExternalResource[],offset=0){
 const canvas=document.createElement('canvas');canvas.width=620;canvas.height=500
 const ctx=canvas.getContext('2d')!;ctx.scale(2,2);const w=310,h=canvas.height/2
 ctx.fillStyle='#fffffff2';ctx.beginPath();ctx.roundRect(0,0,w,h,10);ctx.fill();ctx.strokeStyle='#739ab7';ctx.lineWidth=1;ctx.stroke()
 ctx.fillStyle='#152f43';ctx.font='bold 13px sans-serif';ctx.fillText(items.length>1?`${items.length} 条实况 / 新闻`:items[0]?.origin==='news'?'地理新闻':'实况',12,24);ctx.font='20px sans-serif';ctx.fillText('×',285,24)
 function wrap(text:string,x:number,y:number,max:number,font:string){ctx.font=font;let line='',row=0;for(const char of text){if(ctx.measureText(line+char).width>264){ctx.fillText(line,x,y+row*18);line='';if(++row>=max)return}line+=char}if(line)ctx.fillText(line,x,y+row*18)}
 const visible=items.slice(offset,offset+2)
 visible.forEach((item,index)=>{const y=48+index*100;ctx.strokeStyle='#c8d7e0';ctx.beginPath();ctx.moveTo(12,y-13);ctx.lineTo(284,y-13);ctx.stroke();ctx.fillStyle='#183c52';wrap(item.name,12,y,2,'bold 12px sans-serif');ctx.fillStyle='#375467';wrap(item.content===item.name?`${item.importer} · ${item.location.name}`:item.content.slice(0,90),12,y+38,2,'11px sans-serif');if(item.meta.url){ctx.fillStyle='#0879a5';ctx.font='11px sans-serif';ctx.fillText('了解详情 ↗',12,y+80)}})
 ctx.fillStyle='#e2ebf0';ctx.fillRect(294,38,5,198);const total=items.length,thumb=total>2?Math.max(20,198*2/total):198,top=38+(198-thumb)*(offset/Math.max(1,total-2));ctx.fillStyle=total>2?'#10288C':'#c3d2df';ctx.fillRect(294,top,5,thumb)
 return canvas
}

export function reportMarker(count:number,color:string){
 const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64
 const ctx=canvas.getContext('2d')!;ctx.beginPath();ctx.arc(32,32,28,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=4;ctx.stroke()
 ctx.fillStyle='white';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 28px sans-serif';ctx.fillText(count>1?String(count):'●',32,33,48)
 return canvas
}

export function symbolMarker(kind:SymbolKind){
 const canvas=document.createElement('canvas');canvas.width=80;canvas.height=80;const ctx=canvas.getContext('2d')!;ctx.fillStyle=symbolColors[kind];ctx.beginPath();ctx.roundRect(3,3,74,74,16);ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='white';ctx.font='bold 52px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(({rescue:'✚',command:'⚑',danger:'!',blockade:'⊘',arrow:'➤',evacuation:'➤'})[kind],40,43);return canvas
}
