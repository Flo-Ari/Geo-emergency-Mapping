import { describe, expect, it } from 'vitest'
import { heightToZoom, zoomToHeight } from '../../../frontend/src/mapSources'
describe('2D and 3D view scale', () => {
  it('round-trips supported desktop scales across latitudes and viewport sizes', () => {
    for (const span of [1280, 1440, 1920]) for (const lat of [0, 30.58, 60]) for (const zoom of [2, 8, 12, 15, 18]) expect(heightToZoom(zoomToHeight(zoom, lat, span), lat, span)).toBe(zoom)
  })
  it('scales height with viewport and clamps invalid camera extremes', () => {
    expect(zoomToHeight(12, 30.58, 1920) / zoomToHeight(12, 30.58, 1280)).toBeCloseTo(1.5)
    expect(heightToZoom(0)).toBe(19); expect(heightToZoom(1e12)).toBe(0)
  })
})
