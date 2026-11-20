import {interactionAnchor} from './interactionGis'
import type {Feature,FeatureCollection,Geometry} from 'geojson'
import {styledGeometry,type LayerStyle} from './layerStyle'
import type {Coordinate} from './mapInteractions'

export type PaintFeature=Feature<Geometry,Record<string,unknown>>
export const collection=(features:PaintFeature[]=[]):FeatureCollection<Geometry>=>({type:'FeatureCollection',features})
export function darkenColor(value:string){
 const hex=value.replace('#',''),full=hex.length===3?hex.split('').map(c=>c+c).join(''):hex
 if(value.startsWith('#')&&/^[a-f\d]{6}$/i.test(full))return '#'+[0,2,4].map(i=>Math.round(parseInt(full.slice(i,i+2),16)*.8).toString(16).padStart(2,'0')).join('')
 const rgba=value.match(/^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+))?\s*\)$/)
 return rgba?`rgba(${[1,2,3].map(i=>Math.round(Number(rgba[i])*.8)).join(',')},${rgba[4]??1})`:value
}
export function paintFeature(feature:Feature,key:string,style:LayerStyle,selected=false):PaintFeature{
 const stroke=selected?'#b88800':style.stroke,fill=selected?'#ffd43b':style.fill
 return {...feature,geometry:styledGeometry(feature.geometry,style),properties:{...feature.properties,__key:key,__name:String(feature.properties?.name??''),__stroke:stroke,__fill:fill,__strokeOpacity:style.strokeOpacity,__fillOpacity:selected ? .65 : style.fillOpacity,__width:style.strokeWidth,__dash:style.dash,__opacity:style.iconOpacity,__offset:[0,0],__rotate:0,__scale:1}}
}
export function rasterCorners(bounds:[number,number,number,number]):[Coordinate,Coordinate,Coordinate,Coordinate]{const [w,s,e,n]=bounds;return [[w,n],[e,n],[e,s],[w,s]]}
export const geometryAnchor=interactionAnchor
// The platform stores the 256px XYZ zoom used by Cesium; MapLibre's world uses 512px.
export const toLibreZoom=(zoom:number)=>Math.max(-1,Math.min(18,zoom-1))
export const fromLibreZoom=(zoom:number)=>Math.max(0,Math.min(19,zoom+1))
