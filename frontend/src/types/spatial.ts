import type { Feature, Point, Polygon, Geometry, FeatureCollection } from 'geojson'
export type POI = Feature<Point, { name: string; category: string; dataset_id: number; [key: string]: unknown }> & { id: number }
export interface Result { type: 'FeatureCollection'; features: POI[]; total: number; limit: number; offset: number; truncated: boolean }
export type MapFeature = Feature<Geometry, Record<string, unknown>> & { id: number }
export type ViewportCollection = FeatureCollection & { total?:number; truncated?:boolean }
export interface VectorLayer { id:number; collection:FeatureCollection<Geometry>; }
export interface RasterLayer {id:number;bounds:[number,number,number,number];url:string}
export interface StoredLayer { id:number; name:string; source:string; imported_at:string; format:string; feature_count:number; bounds?:[number,number,number,number]; has_geometry:boolean; range:boolean }
export interface Layer { group?: 'default'|'user'; id: number; name: string; source: string; srid: number; feature_count: number; imported_at: string }
export interface Filters { bbox?:string; name?: string; category?: string; dataset_id?: number; limit: number; offset: number }
export type Region = Polygon
