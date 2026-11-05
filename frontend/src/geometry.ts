import type { Region, POI } from './types/spatial'
export function closePolygon(points: [number, number][]): Region {
  if (points.length < 3) throw new Error('至少选择三个不同顶点')
  return { type: 'Polygon', coordinates: [[...points, points[0]!]] }
}
export function categoryCounts(features: POI[]) {
  const counts = new Map<string, number>()
  features.forEach(f => counts.set(f.properties.category, (counts.get(f.properties.category) ?? 0) + 1))
  return [...counts].map(([name, value]) => ({ name, value }))
}
