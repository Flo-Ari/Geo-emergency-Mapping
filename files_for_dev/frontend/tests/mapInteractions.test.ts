import {describe,it,expect} from 'vitest'
import {rulerStepForScale,axisDragDistance,rangeCoordinates,reportGroups,formatMeasure,type Coordinate} from '../../../frontend/src/mapInteractions'
import type {ExternalResource} from '../../../frontend/src/types/external'
describe('map interactions',()=>{
 it('builds closed rectangle, polygon and geographic circle geometries',()=>{
  const points:Coordinate[]=[[114.2,30.5],[114.3,30.6]]
  expect(rangeCoordinates(points,'rectangle')).toEqual([[114.2,30.5],[114.3,30.5],[114.3,30.6],[114.2,30.6],[114.2,30.5]])
  const polygon=rangeCoordinates([...points,[114.4,30.5]],'polygon');expect(polygon).toHaveLength(4);expect(polygon[0]).toEqual(polygon.at(-1))
  const circle=rangeCoordinates(points,'circle');expect(circle).toHaveLength(97);expect(circle[0]).toEqual(circle.at(-1));expect(circle.every(c=>c.every(Number.isFinite))).toBe(true)
 })
 it('clusters coincident/nearby reports but omits offscreen points',()=>{
  const report=(id:number,x:number,y:number)=>({id,location:{longitude:x,latitude:y}} as ExternalResource)
  const groups=reportGroups([report(1,10,10),report(2,10,10),report(3,100,50),report(4,179,80)],p=>p[0]>150?undefined:{x:p[0],y:p[1]})
  expect(groups).toHaveLength(2);expect(groups[0]!.items.map(i=>i.id)).toEqual([1,2])
 })
 it('converts length and area units without changing the underlying measurement',()=>{
  expect(formatMeasure(1000,'km')).toBe('1 千米');expect(formatMeasure(1852,'nm')).toBe('1 海里');expect(formatMeasure(10000,'ha',true)).toBe('1 公顷')
 })
})

it('projects ruler drags onto X/Y/Z without treating perpendicular pointer motion as axis motion',()=>{
 expect(axisDragDistance(48,30,120,0,1000)).toBe(400)
 expect(axisDragDistance(0,-40,0,-80,1000)).toBe(500)
 expect(axisDragDistance(40,0,0,-80,1000)).toBe(0)
 expect(axisDragDistance(20,20,0,0,1000)).toBe(0)
})

it('starts the visual ruler with readable ticks at both city and detailed scales',()=>{
 expect(rulerStepForScale(124000)).toBe(1000)
 expect(rulerStepForScale(31000)).toBe(200)
 expect(rulerStepForScale(1000)).toBe(5)
})
