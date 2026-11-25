import { describe, expect, it } from 'vitest'
import { closePolygon, categoryCounts } from '../../../frontend/src/geometry'
import type { POI } from '../../../frontend/src/types/spatial'
describe('map query contract', () => {
  it('closes drawn polygons without swapping longitude/latitude', () => {
    const points: [number, number][] = [[114.2,30.5],[114.4,30.5],[114.4,30.7]]
    expect(closePolygon(points).coordinates[0]).toEqual([...points, points[0]])
    expect(points).toHaveLength(3)
  })
  it('rejects fewer than 3 vertices', () => { expect(() => closePolygon([[0,0]])).toThrow() })
  it('counts current-page categories including empty data', () => {
    const features = ['医院','医院','学校'].map(category => ({ properties: {category} })) as POI[]
    expect(categoryCounts(features)).toEqual([{name:'医院',value:2},{name:'学校',value:1}])
    expect(categoryCounts([])).toEqual([])
  })
})
