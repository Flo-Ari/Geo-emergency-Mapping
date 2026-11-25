import {describe,expect,it} from 'vitest'
import {inViewport,intersectBounds,normalizeBounds,boundsOverlap} from '../../../frontend/src/viewport'
describe('viewport geometry',()=>{
  it('normalizes wrapped Leaflet worlds and includes boundary points',()=>{
    expect(normalizeBounds([-400,-90,500,90])).toEqual([-180,-90,180,90])
    expect(normalizeBounds([170,10,190,20])).toEqual([170,10,-170,20])
    expect(inViewport([179,15],[170,10,-170,20])).toBe(true)
    expect(inViewport([-179,15],[170,10,-170,20])).toBe(true)
    expect(inViewport([0,15],[170,10,-170,20])).toBe(false)
    expect(inViewport([170,10],[170,10,-170,20])).toBe(true)
  })
  it('only returns intersecting raster windows, splitting the dateline',()=>{
    expect(boundsOverlap([114.3,30.6,114.3,30.6],[114.2,30.5,114.4,30.7])).toBe(true)
    expect(boundsOverlap([120,40,121,41],[114.2,30.5,114.4,30.7])).toBe(false)
    expect(intersectBounds([100,20,110,30],[120,30,121,31])).toEqual([])
    expect(intersectBounds([-180,-10,180,10],[170,-5,-170,5])).toEqual([[170,-5,180,5],[-180,-5,-170,5]])
  })
})
