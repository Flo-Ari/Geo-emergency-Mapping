import {it,expect} from 'vitest'
import {measureInteraction,circleCoordinates,interactionAnchor,interactionBounds,INTERACTION_VERTEX_LIMIT} from '../../../frontend/src/interactionGis'
import type {Coordinate} from '../../../frontend/src/mapInteractions'
it('computes immediate measurements locally in metres and identifies their spherical approximation',()=>{
 const distance=measureInteraction('distance',[[0,0],[1,0]])
 expect(distance.meters).toBeCloseTo(111195.0802,3);expect(distance.engine).toBe('turf');expect(distance.approximate).toBe(true)
 expect(measureInteraction('distance',[[0,0],[1,0],[2,0]]).meters).toBeCloseTo(2*distance.meters!,5)
 const square:Coordinate[]=[[0,0],[1,0],[1,1],[0,1]],result=measureInteraction('area',square)
 expect(result.square_meters).toBeGreaterThan(1.2e10);expect(result.square_meters).toBeLessThan(1.3e10);expect(square).toHaveLength(4)
 const reverse=measureInteraction('area',[...square].reverse());expect(reverse.square_meters).toBeCloseTo(result.square_meters!,3)
})
it('rejects invalid, self-crossing, zero-area and oversized interaction geometry instead of freezing the browser',()=>{
 for(const points of [[[0,0],[1,1],[0,1],[1,0]],[[0,0],[1,0],[2,0]]] as Coordinate[][])expect(()=>measureInteraction('area',points)).toThrow('不能自交或为空')
 expect(()=>measureInteraction('distance',[[181,0],[0,0]])).toThrow('WGS84')
 expect(()=>measureInteraction('distance',[[NaN,0],[0,0]])).toThrow('WGS84')
 expect(()=>measureInteraction('distance',Array.from({length:INTERACTION_VERTEX_LIMIT+1},()=>[0,0] as Coordinate))).toThrow('服务端范围统计')
})
it('keeps circle previews geodesic at high latitudes and normalizes dateline longitude',()=>{
 const center:Coordinate=[179.99,70],edge:Coordinate=[-179.99,70],circle=circleCoordinates(center,edge,48),radius=measureInteraction('distance',[center,edge]).meters!
 expect(circle).toHaveLength(49);expect(circle[0]).toEqual(circle.at(-1));expect(circle.every(p=>p[0]>=-180&&p[0]<=180)).toBe(true)
 for(const vertex of circle)expect(measureInteraction('distance',[center,vertex]).meters).toBeCloseTo(radius,5)
})
it('returns a point on a concave feature and ignores stale cached bbox metadata',()=>{
 const concave={type:'Polygon' as const,coordinates:[[[0,0],[4,0],[4,1],[1,1],[1,4],[0,4],[0,0]]]}
 const anchor=interactionAnchor(concave)!;expect(anchor[0]<=1||anchor[1]<=1).toBe(true)
 expect(interactionBounds({type:'FeatureCollection',bbox:[90,90,91,91],features:[{type:'Feature',properties:{},geometry:concave}]})).toEqual([0,0,4,4])
 expect(interactionBounds({type:'FeatureCollection',features:[]})).toBeUndefined()
})
