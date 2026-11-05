import type { Bounds } from './thematic'
export interface MapViewport { bounds:Bounds; zoom:number }
export function bboxText(bounds:Bounds){return bounds.map(n=>n.toFixed(7)).join(',')}
export function inViewport(coordinates:number[],bounds:Bounds){const [lng,lat]=coordinates;return lng!==undefined&&lat!==undefined&&lat>=bounds[1]&&lat<=bounds[3]&&(bounds[0]<bounds[2]?lng>=bounds[0]&&lng<=bounds[2]:lng>=bounds[0]||lng<=bounds[2])}
export function splitBounds(b:Bounds):Bounds[]{return b[0]<=b[2]?[b]:[[b[0],b[1],180,b[3]],[-180,b[1],b[2],b[3]]]}
export function intersectBounds(layer:Bounds,view:Bounds):Bounds[]{
  return splitBounds(layer).flatMap(a=>splitBounds(view).flatMap(b=>{const result:Bounds=[Math.max(a[0],b[0]),Math.max(a[1],b[1]),Math.min(a[2],b[2]),Math.min(a[3],b[3])];return result[0]<result[2]&&result[1]<result[3]?[result]:[]}))
}
export function normalizeBounds(b:Bounds):Bounds|null{
  const south=Math.max(-90,b[1]),north=Math.min(90,b[3]);if(!b.every(Number.isFinite)||south>=north)return null
  if(b[2]-b[0]>=360)return [-180,south,180,north]
  const longitude=(n:number)=>((n+180)%360+360)%360-180
  return [longitude(b[0]),south,b[2]===180?180:longitude(b[2]),north]
}

export function boundsOverlap(a:Bounds,b:Bounds){return splitBounds(a).some(x=>splitBounds(b).some(y=>x[0]<=y[2]&&x[2]>=y[0]&&x[1]<=y[3]&&x[3]>=y[1]))}
