import type {Geometry,Feature} from 'geojson'
export const pointIcons={vehicle:'车辆',person:'人员',poi:'POI点位',circle:'原点',square:'方点',excavator:'挖掘机',medical:'医疗点',supplies:'物资点',command:'指挥点',rescue:'救援点',shelter:'避难点',helmet:'头盔',tripod:'三脚架',camera:'相机',blockade:'封锁点'}
export type PointIcon=keyof typeof pointIcons
export interface LayerStyle {
 rotation:number;arrow?:'arrow'|'evacuation';stroke:string;strokeWidth:number;strokeOpacity:number;dash:'solid'|'dashed'|'dotted';bezier:boolean;tension:number;
 fill:string;fillOpacity:number;icon:PointIcon;iconUrl:string;iconColor:string;iconSize:number;iconOpacity:number;
 label:{frame:'none'|'rectangle'|'rounded'|'bubble';width:number;height:number;background:string;opacity:number;shadow:boolean;arrow:'line'|'connector'|'triangle';arrowVisible:boolean;direction:number;offsetX:number;offsetY:number;font:string;fontSize:number;color:string;bold:boolean;italic:boolean;underline:boolean}
}
export const defaultLayerStyle:LayerStyle={rotation:0,stroke:'#159ed0',strokeWidth:2,strokeOpacity:1,dash:'solid',bezier:false,tension:.5,fill:'#48befe',fillOpacity:.12,icon:'poi',iconUrl:'',iconColor:'#159ed0',iconSize:28,iconOpacity:1,label:{frame:'rounded',width:170,height:64,background:'#ffffff',opacity:.9,shadow:true,arrow:'connector',arrowVisible:true,direction:0,offsetX:55,offsetY:-60,font:'SimHei,"Noto Sans CJK SC",sans-serif',fontSize:16,color:'#000000',bold:false,italic:false,underline:false}}
export function layerStyle(style?:Partial<LayerStyle>):LayerStyle{
 const result={...defaultLayerStyle,...style,label:{...defaultLayerStyle.label,...style?.label}}
 if(typeof result.iconUrl!=='string')result.iconUrl=''
 if(!(result.icon in pointIcons))result.icon='poi'
 const clamp=(value:number,min:number,max:number,fallback:number)=>Number.isFinite(Number(value))?Math.max(min,Math.min(max,Number(value))):fallback
 for(const key of ['strokeOpacity','fillOpacity','iconOpacity','tension'] as const)result[key]=clamp(result[key],0,1,defaultLayerStyle[key])
 result.rotation=clamp(result.rotation,-360,360,0);result.strokeWidth=clamp(result.strokeWidth,0,30,2);result.iconSize=clamp(result.iconSize,8,160,28)
 const label=result.label;label.width=clamp(label.width,50,800,170);label.height=clamp(label.height,28,600,64);label.fontSize=clamp(label.fontSize,8,80,16);label.opacity=clamp(label.opacity,0,1,.9);label.offsetX=clamp(label.offsetX,-600,600,55);label.offsetY=clamp(label.offsetY,-600,600,-60);label.direction=clamp(label.direction,-360,360,0)
 return result
}
export function featureStyle(feature:Feature,style?:Partial<LayerStyle>){return layerStyle((feature.properties?.__style as Partial<LayerStyle>|undefined)??style)}
export const dashPattern=(style:LayerStyle)=>style.dash==='dashed'?[10,6]:style.dash==='dotted'?[2,5]:[]
const paths:Record<PointIcon,string>={blockade:'M4 4h16v16H4z M5 5l14 14 M19 5 5 19',vehicle:'M3 7h14v10H3z M17 11h4v6h-4 M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4 M18 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4',person:'M15 5a3 3 0 1 0-6 0 3 3 0 0 0 6 0 M8 11h8l2 7h-4v4h-4v-4H6z',poi:'M12 22S3 13 3 9a9 9 0 0 1 18 0c0 4-9 13-9 13 M15 9a3 3 0 1 0-6 0 3 3 0 0 0 6 0',circle:'M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0',square:'M4 4h16v16H4z',excavator:'M3 17h12v4H3z M5 17V9h6l3 8 M11 9l5-7 3 1 2 10-4 2-2-3 M7 9v6h5',medical:'M9 3h6v6h6v6h-6v6H9v-6H3V9h6z',supplies:'M3 7l9-4 9 4v13H3z M3 7l9 5 9-5 M12 12v8',command:'M5 22V2 M5 3h15l-4 6 4 5H5',rescue:'M3 12h18 M12 3v18 M5 5l14 14 M5 19 19 5',shelter:'M2 12 12 3l10 9 M5 10v12h14V10 M9 22v-8h6v8',helmet:'M3 16h18 M5 16v-5a7 7 0 0 1 14 0v5 M10 4v8 M14 4v8 M3 16v3h18v-3',tripod:'M12 9v13 M12 9 3 22 M12 9l9 13 M8 3h8v6H8z',camera:'M3 7h5l2-3h4l2 3h5v14H3z M16 14a4 4 0 1 0-8 0 4 4 0 0 0 8 0'}
const escape=(value:string)=>value.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]!))
export function pointIconUrl(style:LayerStyle){if(style.iconUrl.startsWith('data:image/'))return 'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"><defs><filter id="tint"><feFlood flood-color="${escape(style.iconColor)}" result="ink"/><feComposite in="ink" in2="SourceGraphic" operator="in"/></filter></defs><image href="${escape(style.iconUrl)}" width="128" height="128" filter="url(#tint)"/></svg>`);return 'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 28 28"><g transform="translate(2 2) rotate(${style.rotation} 12 12)" stroke="${escape(style.iconColor)}" stroke-width="1.8" fill="${style.icon==='circle'||style.icon==='square'?escape(style.iconColor):'white'}" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[style.icon]??paths.poi}"/></g></svg>`)}
/** Catmull–Rom tangents converted into cubic Bézier control points, bounded sampling. */
export function bezierCoordinates(points:number[][],tension=.5){
 if(points.length<3)return points
 const result:number[][]=[],steps=Math.max(2,Math.min(12,Math.floor(8000/points.length)))
 for(let i=0;i<points.length-1;i++){const a=points[Math.max(0,i-1)]!,b=points[i]!,c=points[i+1]!,d=points[Math.min(points.length-1,i+2)]!;for(let j=0;j<steps;j++){const t=j/steps,u=1-t;result.push([0,1].map(k=>u**3*b[k]!+3*u*u*t*(b[k]!+(c[k]!-a[k]!)*tension/3)+3*u*t*t*(c[k]!-(d[k]!-b[k]!)*tension/3)+t**3*c[k]!))}}
 return [...result,points.at(-1)!]
}
export function styledGeometry(geometry:Geometry,style:LayerStyle):Geometry {
 if(style.rotation&&geometry.type==='LineString'){const points=geometry.coordinates,cx=points.reduce((a,p)=>a+p[0]!,0)/points.length,cy=points.reduce((a,p)=>a+p[1]!,0)/points.length,rad=style.rotation*Math.PI/180;geometry={...geometry,coordinates:points.map(p=>[cx+(p[0]!-cx)*Math.cos(rad)-(p[1]!-cy)*Math.sin(rad),cy+(p[0]!-cx)*Math.sin(rad)+(p[1]!-cy)*Math.cos(rad)])}}
 if(!style.bezier)return geometry
 if(geometry.type==='LineString')return {...geometry,coordinates:bezierCoordinates(geometry.coordinates,style.tension)}
 if(geometry.type==='MultiLineString')return {...geometry,coordinates:geometry.coordinates.map(p=>bezierCoordinates(p,style.tension))}
 if(geometry.type==='GeometryCollection')return {...geometry,geometries:geometry.geometries.map(g=>styledGeometry(g,style))}
 return geometry
}
/** Text is painted into a billboard rather than a screen overlay, shared by both map engines. */
const labelCache=new Map<string,string>()
export function labelBillboard(text:string,style:LayerStyle){
 const key=JSON.stringify([text,style.label,style.stroke,style.strokeWidth,style.strokeOpacity,style.dash]),cached=labelCache.get(key);if(cached)return cached
 const l=style.label,w=Math.max(50,l.width),h=Math.max(28,l.height),pad=12,tip=20;
 const canvas=document.createElement('canvas');canvas.width=w+tip*2;canvas.height=h+tip*2;const ctx=canvas.getContext('2d')!;
 if(l.shadow){ctx.shadowColor='#20344555';ctx.shadowBlur=7;ctx.shadowOffsetY=3}
 ctx.fillStyle=l.background;ctx.globalAlpha=l.opacity;ctx.strokeStyle=style.stroke;ctx.lineWidth=style.strokeWidth;ctx.setLineDash(dashPattern(style));
 if(l.frame!=='none'){ctx.beginPath();ctx.roundRect(tip,tip,w,h,l.frame==='rectangle'?0:l.frame==='bubble'?18:8);ctx.fill();ctx.globalAlpha=style.strokeOpacity;if(style.strokeWidth>0)ctx.stroke()}
 ctx.shadowColor='transparent';ctx.globalAlpha=1;ctx.fillStyle=l.color;ctx.font=`${l.italic?'italic ':''}${l.bold?'bold ':''}${l.fontSize}px ${l.font}`;ctx.textBaseline='top';
 let line='',y=tip+pad;for(const ch of text){if(ch==='\n'||ctx.measureText(line+ch).width>w-pad*2){ctx.fillText(line,tip+pad,y);if(l.underline)ctx.fillRect(tip+pad,y+l.fontSize+1,ctx.measureText(line).width,1);line='';y+=l.fontSize*1.3;if(y>tip+h-l.fontSize)break;if(ch==='\n')continue}line+=ch}if(line&&y<=tip+h-l.fontSize){ctx.fillText(line,tip+pad,y);if(l.underline)ctx.fillRect(tip+pad,y+l.fontSize+1,ctx.measureText(line).width,1)}
 const image=canvas.toDataURL('image/png');labelCache.set(key,image);if(labelCache.size>256)labelCache.delete(labelCache.keys().next().value!);return image
}
