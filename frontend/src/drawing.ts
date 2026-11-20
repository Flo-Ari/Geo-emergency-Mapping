import type {FeatureCollection} from 'geojson'
import type {Coordinate} from './mapInteractions'
import type {PointIcon} from './layerStyle'
export interface SketchConfig {kind:'point'|'line'|'bezier'|'freehand'|'text';icon:PointIcon;text:string}
export function drawingCollection(config:SketchConfig,points:Coordinate[]):FeatureCollection|undefined {
 const point=config.kind==='point'||config.kind==='text';if(points.length<(point?1:config.kind==='bezier'?3:2))return
 return {type:'FeatureCollection',features:[{type:'Feature',properties:{...(config.kind==='text'?{name:config.text||'文字',__text:true}:{}),icon:config.icon},geometry:point?{type:'Point',coordinates:points[0]!}:{type:'LineString',coordinates:points}}]}
}

// Screen-space sampling bounds work at every zoom level and caps stored geometry size.
export function shouldSampleFreehand(previous:[number,number]|undefined,next:[number,number],count:number){
 return count<8000&&(!previous||Math.hypot(next[0]-previous[0],next[1]-previous[1])>=3)
}
