import type {MapSymbol,Coordinate} from './mapInteractions'
export function symbolCenter(symbol:MapSymbol):Coordinate{
 const coords=symbol.coordinates,points=coords.length>1&&coords[0]![0]===coords.at(-1)![0]&&coords[0]![1]===coords.at(-1)![1]?coords.slice(0,-1):coords
 return [points.reduce((n,p)=>n+p[0],0)/points.length,points.reduce((n,p)=>n+p[1],0)/points.length]
}
export function symbolCoordinates(symbol:MapSymbol,target?:Coordinate):Coordinate[]{
 const center=symbolCenter(symbol),anchor=target??center,cos=Math.max(.01,Math.cos(center[1]*Math.PI/180)),angle=(symbol.rotation??0)*Math.PI/180,scale=symbol.scale??1
 return symbol.coordinates.map(p=>{const x=(p[0]-center[0])*cos*scale,y=(p[1]-center[1])*scale;return [anchor[0]+(x*Math.cos(angle)-y*Math.sin(angle))/cos,anchor[1]+x*Math.sin(angle)+y*Math.cos(angle)]})
}
export function moveMapSymbol(symbol:MapSymbol,target:Coordinate):MapSymbol{const from=symbolCenter(symbol);return {...symbol,coordinates:symbol.coordinates.map(p=>[p[0]+target[0]-from[0],p[1]+target[1]-from[1]])}}
