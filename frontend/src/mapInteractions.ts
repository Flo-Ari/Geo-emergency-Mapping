import {circleCoordinates} from './interactionGis'
import {resourcePoint,resourceHeading} from './resourceFeed'
import type {ExternalResource} from './types/external'
export type Coordinate=[number,number]
export type DrawingShape='polygon'|'rectangle'|'circle'
export type SymbolKind='arrow'|'evacuation'
export interface MapSymbol {id:number;kind:SymbolKind;coordinates:Coordinate[];scale?:number;rotation?:number}
export interface Interaction {mode:'distance'|'area'|'ruler'|'symbol'|null;unit:string;rulerStep:number;symbol:SymbolKind}
export interface Measurement {kind:'distance'|'area';coordinates:Coordinate[];value:number;method:string}
export const lengthUnits={m:{label:'米',factor:1},km:{label:'千米',factor:1000},cm:{label:'厘米',factor:.01},ft:{label:'英尺',factor:.3048},mi:{label:'英里',factor:1609.344},nm:{label:'海里',factor:1852}}
export const areaUnits={m2:{label:'平方米',factor:1},km2:{label:'平方千米',factor:1000000},ha:{label:'公顷',factor:10000},acre:{label:'英亩',factor:4046.8564224}}
export const symbolLabels:Record<SymbolKind,string>={arrow:'行动箭头',evacuation:'疏散方向'}
export const symbolColors:Record<SymbolKind,string>={arrow:'#486943',evacuation:'#dd8425'}
export function formatMeasure(value:number,unit:string,area=false){const units=area?areaUnits:lengthUnits;const entry=units[unit as keyof typeof units] as {label:string;factor:number}|undefined;return `${(value/(entry?.factor??1)).toLocaleString('zh-CN',{maximumFractionDigits:3})} ${entry?.label??unit}`}
export function rangeCoordinates(points:Coordinate[],shape:DrawingShape,segments=96):Coordinate[]{
 if(shape==='polygon')return [...points,points[0]!]
 const a=points[0]!,b=points[1]!
 if(shape==='rectangle')return [a,[b[0],a[1]],b,[a[0],b[1]],a]
 return circleCoordinates(a,b,segments)
}
export function reportGroups(reports:ExternalResource[],project:(p:Coordinate)=>{x:number;y:number}|undefined){
 const groups:{point:Coordinate;screen:{x:number;y:number};items:ExternalResource[]}[]=[]
 for(const item of reports){const p=resourcePoint(item);if(!p)continue;const screen=project(p);if(!screen)continue;const existing=groups.find(group=>Math.hypot(group.screen.x-screen.x,group.screen.y-screen.y)<24);if(existing)existing.items.push(item);else groups.push({point:p,screen,items:[item]})}
 for(const group of groups)group.items.sort((a,b)=>(Date.parse(b.discovered_at)||0)-(Date.parse(a.discovered_at)||0))
 return groups
}
export function reportPopup(items:ExternalResource[]){
 const root=document.createElement('div');root.className='report-popup'
 const heading=document.createElement('strong');heading.textContent=resourceHeading(items);root.append(heading)
 for(const item of items){const card=document.createElement('article'),name=document.createElement('strong'),text=document.createElement('p'),info=document.createElement('small');name.textContent=item.name;text.textContent=item.content.slice(0,180);info.textContent=`${item.importer} · ${item.location.name} · ${item.location.precision}`;card.append(name);if(item.content!==item.name)card.append(text);card.append(info);if(item.meta.url){try{const url=new URL(item.meta.url);if(['https:','http:'].includes(url.protocol)){const link=document.createElement('a');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='了解详情 ↗';card.append(link)}}catch{/* Ignore malformed source URLs. */}}root.append(card)}
 return root
}

/** Project the pointer motion onto one ruler axis; perpendicular motion has no effect. */
export function axisDragDistance(dx:number,dy:number,axisX:number,axisY:number,length:number){
 const squared=axisX*axisX+axisY*axisY
 return squared<16?0:(dx*axisX+dy*axisY)/squared*length
}
/** Start with legible ticks at the current view scale, then let the user adjust them. */
export function rulerStepForScale(denominator:number){
 const target=Math.max(.01,denominator*.0254/96*16),power=10**Math.floor(Math.log10(target))
 return Math.min(1e6,Math.max(.01,([1,2,5,10].find(n=>n*power>=target)??10)*power))
}
