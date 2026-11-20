import type { Feature, Point, Polygon, Geometry, FeatureCollection } from 'geojson'
export type POI = Feature<Point, { name: string; category: string; dataset_id: number; [key: string]: unknown }> & { id: number }
export interface Result { type: 'FeatureCollection'; features: POI[]; total: number; limit: number; offset: number; truncated: boolean }
export type MapFeature = Feature<Geometry, Record<string, unknown>> & { id: number }
export type ViewportCollection = FeatureCollection & { total?:number; truncated?:boolean }
export interface VectorLayer { geometry_type?:string; style?:import('../layerStyle').LayerStyle; name?:string; id:number; collection:FeatureCollection<Geometry>; }
export interface RasterLayer {id:number;bounds:[number,number,number,number];url:string}
export interface StoredLayer { geometry_type?:string; bezier?:boolean; annotation_source?:number; group?:'default'|'user'|'third_party'; kind?:'asset-model'; model_url?:string; longitude?:number; latitude?:number; height?:number; default_visible?:boolean; raster_role?:string; bands?:number; band_names?:string[]; synthetic?:boolean; id:number; name:string; source:string; imported_at:string; format:string; feature_count:number; bounds?:[number,number,number,number]; has_geometry:boolean; range:boolean }
export interface Layer { group?: 'default'|'user'|'third_party'; id: number; name: string; source: string; srid: number; feature_count: number; imported_at: string }
export interface Filters { bbox?:string; name?: string; category?: string; dataset_id?: number; limit: number; offset: number }
export type Region = Polygon

export interface RangeAnalysisResult {range_layer_id:number;range_name:string;area_m2:number;population:number|null;population_coverage:number|null;population_method:string;warning:string;count_method:string;layers:{layer_id:number;name:string;feature_count:number;fully_within:number;area_m2:number}[]}
