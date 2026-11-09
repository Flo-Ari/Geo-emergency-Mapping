import type {ExternalResource} from './types/external'
export type Coordinate=[number,number]
export type DrawingShape='polygon'|'rectangle'|'circle'
export type SymbolKind='arrow'|'evacuation'|'rescue'|'command'|'danger'|'blockade'
export interface MapSymbol {id:number;kind:SymbolKind;coordinates:Coordinate[];scale?:number;rotation?:number}
export interface Interaction {mode:'distance'|'area'|'ruler'|'symbol'|null;unit:string;rulerStep:number;symbol:SymbolKind}
export interface Measurement {kind:'distance'|'area';coordinates:Coordinate[];value:number;method:string}
export const lengthUnits={m:{label:'米',factor:1},km:{label:'千米',factor:1000},cm:{label:'厘米',factor:.01},ft:{label:'英尺',factor:.3048},mi:{label:'英里',factor:1609.344},nm:{label:'海里',factor:1852}}
export const areaUnits={m2:{label:'平方米',factor:1},km2:{label:'平方千米',factor:1000000},ha:{label:'公顷',factor:10000},acre:{label:'英亩',factor:4046.8564224}}
export const symbolLabels:Record<SymbolKind,string>={arrow:'行动箭头',evacuation:'疏散方向',rescue:'救援点',command:'指挥点',danger:'危险区域',blockade:'封锁点'}
export const symbolColors:Record<SymbolKind,string>={arrow:'#486943',evacuation:'#dd8425',rescue:'#cf2939',command:'#4b6535',danger:'#ba7730',blockade:'#474b54'}
export function formatMeasure(value:number,unit:string,area=false){const units=area?areaUnits:lengthUnits;const entry=units[unit as keyof typeof units] as {label:string;factor:number}|undefined;return `${(value/(entry?.factor??1)).toLocaleString('zh-CN',{maximumFractionDigits:3})} ${entry?.label??unit}`}
export function rangeCoordinates(points:Coordinate[],shape:DrawingShape,segments=96):Coordinate[]{
 if(shape==='polygon')return [...points,points[0]!]
 const a=points[0]!,b=points[1]!
 if(shape==='rectangle')return [a,[b[0],a[1]],b,[a[0],b[1]],a]
 // Spherical destinations preserve the radius around a geographic centre at all latitudes.
 const rad=Math.PI/180,lat=a[1]*rad,lng=a[0]*rad,dlat=(b[1]-a[1])*rad,dlng=(b[0]-a[0])*rad
 const angle=2*Math.atan2(Math.sqrt(Math.sin(dlat/2)**2+Math.cos(lat)*Math.cos(b[1]*rad)*Math.sin(dlng/2)**2),Math.sqrt(Math.max(0,1-(Math.sin(dlat/2)**2+Math.cos(lat)*Math.cos(b[1]*rad)*Math.sin(dlng/2)**2))))
 const result:Coordinate[]=[]
 for(let i=0;i<segments;i++){const bearing=i/segments*2*Math.PI,phi=Math.asin(Math.sin(lat)*Math.cos(angle)+Math.cos(lat)*Math.sin(angle)*Math.cos(bearing)),lambda=lng+Math.atan2(Math.sin(bearing)*Math.sin(angle)*Math.cos(lat),Math.cos(angle)-Math.sin(lat)*Math.sin(phi));result.push([((lambda/rad+540)%360)-180,phi/rad])}
 return [...result,result[0]!]
}
export function reportGroups(reports:ExternalResource[],project:(p:Coordinate)=>{x:number;y:number}|undefined){
 const groups:{point:Coordinate;screen:{x:number;y:number};items:ExternalResource[]}[]=[]
 for(const item of reports){const p:Coordinate=[item.location.longitude,item.location.latitude],screen=project(p);if(!screen)continue;const existing=groups.find(group=>Math.hypot(group.screen.x-screen.x,group.screen.y-screen.y)<24);if(existing)existing.items.push(item);else groups.push({point:p,screen,items:[item]})}
 return groups
}
export function reportPopup(items:ExternalResource[]){
 const root=document.createElement('div');root.className='report-popup'
 const heading=document.createElement('strong');heading.textContent=items.length>1?`${items.length} 条实况 / 新闻`:items[0]?.origin==='news'?'地理新闻':'实况';root.append(heading)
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
