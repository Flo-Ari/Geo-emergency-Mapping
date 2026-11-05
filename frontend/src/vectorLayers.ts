import type { FeatureCollection, Geometry } from 'geojson'
import type { Bounds } from './thematic'
export function geometryBounds(collection:FeatureCollection):Bounds|undefined {
  let west=Infinity,south=Infinity,east=-Infinity,north=-Infinity
  function coordinates(value:unknown){if(!Array.isArray(value))return;if(typeof value[0]==='number'&&typeof value[1]==='number'){west=Math.min(west,value[0]);south=Math.min(south,value[1]);east=Math.max(east,value[0]);north=Math.max(north,value[1])}else value.forEach(coordinates)}
  function geometry(g:Geometry){if(g.type==='GeometryCollection')g.geometries.forEach(geometry);else coordinates(g.coordinates)}
  collection.features.forEach(f=>{if(f.geometry)geometry(f.geometry)})
  return Number.isFinite(west)?[west,south,east,north]:undefined
}
