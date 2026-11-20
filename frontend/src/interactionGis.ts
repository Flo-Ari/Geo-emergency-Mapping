import turfArea from '@turf/area'
import turfLength from '@turf/length'
import turfDistance from '@turf/distance'
import turfCircle from '@turf/circle'
import booleanValid from '@turf/boolean-valid'
import kinks from '@turf/kinks'
import bbox from '@turf/bbox'
import pointOnFeature from '@turf/point-on-feature'
import {lineString,polygon,feature} from '@turf/helpers'
import type {FeatureCollection,Geometry} from 'geojson'
import type {Coordinate} from './mapInteractions'

export const INTERACTION_VERTEX_LIMIT=1000
function coordinates(points:Coordinate[],minimum:number){
 if(!Array.isArray(points))throw new Error('坐标须为有效 WGS84 经度、纬度数组')
 if(points.length<minimum||points.length>INTERACTION_VERTEX_LIMIT)throw new Error(`交互计算需要 ${minimum}–${INTERACTION_VERTEX_LIMIT} 个顶点；整层分析请使用服务端范围统计`)
 if(points.some(p=>!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||Math.abs(p[0])>180||Math.abs(p[1])>90))throw new Error('坐标须为有效 WGS84 经度、纬度')
}
/** Small, immediate browser measurements. Never treat loaded viewport data as a complete dataset. */
export function measureInteraction(kind:'distance'|'area',points:Coordinate[]){
 if(kind!=='distance'&&kind!=='area')throw new Error('测量类型应为 distance 或 area')
 coordinates(points,kind==='distance'?2:3)
 if(kind==='distance')return {meters:turfLength(lineString(points),{units:'meters'}),method:'Turf.js 球面距离估算',engine:'turf' as const,approximate:true}
 const ring=points.map(p=>[...p]);if(ring[0]![0]!==ring.at(-1)![0]||ring[0]![1]!==ring.at(-1)![1])ring.push([...ring[0]!])
 const region=polygon([ring]);if(!booleanValid(region)||kinks(region).features.length)throw new Error('测量范围不能自交或为空')
 const square_meters=turfArea(region);if(!(square_meters>0))throw new Error('测量范围不能自交或为空')
 return {square_meters,method:'Turf.js 球面面积估算',engine:'turf' as const,approximate:true}
}
export function circleCoordinates(center:Coordinate,edge:Coordinate,steps=96):Coordinate[]{
 coordinates([center,edge],2)
 const radius=turfDistance(center,edge,{units:'meters'})
 const ring=turfCircle(center,radius,{steps:Math.max(8,Math.min(256,Math.round(steps))),units:'meters'}).geometry.coordinates[0]!
 // Keep a continuous longitude interval before normalizing back to the platform convention.
 return ring.map(p=>[(((p[0]!+180)%360)+360)%360-180,p[1]!] as Coordinate)
}
export function interactionBounds(data:FeatureCollection):[number,number,number,number]|undefined{
 if(!data.features.some(f=>f.geometry))return
 const value=bbox(data,{recompute:true});return value.every(Number.isFinite)?value.slice(0,4) as [number,number,number,number]:undefined
}
/** A point on the geometry, rather than a bbox center that can fall outside a concave polygon. */
export function interactionAnchor(geometry:Geometry):Coordinate|undefined{
 try{const value=pointOnFeature(feature(geometry)).geometry.coordinates;return value.every(Number.isFinite)?value.slice(0,2) as Coordinate:undefined}catch{return}
}
