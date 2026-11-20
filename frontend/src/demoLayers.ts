import type { POI, Layer } from './types/spatial'
export type LayerKind = 'poi' | 'terrain' | 'buildings' | 'model' | 'vector' | 'raster' | 'asset-model' | 'file'
export interface WorkspaceLayer extends Layer { temporary?:boolean; style?:import('./layerStyle').LayerStyle; geometry_type?:string; bezier?:boolean; annotation_source?:number; kind: LayerKind; format: string; group?:'default'|'user'|'third_party'; default_visible?:boolean; raster_role?:string; bands?:number; synthetic?:boolean; range?:boolean; bounds?:[number,number,number,number] }
export const TERRAIN_ID = -1, BUILDINGS_ID = -2, MODEL_ID = -3
export const demoLayers: WorkspaceLayer[] = [
  { id:-4, name:'2026中国行政区划', kind:'vector', range:true, format:'GeoJSON', group:'default', source:'项目 data/中国行政区划_区县 · CGCS2000 转 WGS84', srid:4326, feature_count:2891, imported_at:'' },
  { id:TERRAIN_ID, default_visible:false, name:'地形', kind:'terrain', format:'Terrain', source:'Esri World Elevation · 全球地形', srid:4326, feature_count:0, imported_at:'' },
  { id:BUILDINGS_ID, name:'武汉市模拟建筑模型', kind:'buildings', format:'GeoJSON', source:'项目自建模拟建筑 · 非真实建筑数据', srid:4326, feature_count:6, imported_at:'' },
  { id:MODEL_ID, name:'武汉市模拟三维模型', kind:'model', format:'glTF', source:'项目自建简化地标模型 · 非真实地标', srid:4326, feature_count:1, imported_at:'' },
]
export const buildings = [
  [114.282,30.583,75], [114.284,30.583,110], [114.286,30.583,58],
  [114.282,30.585,96], [114.284,30.585,130], [114.286,30.585,65],
].map(([lng,lat,height],i)=>({ id:-100-i, lng:lng!, lat:lat!, height:height!, ring:[[lng!-.0005,lat!-.0004],[lng!+.0005,lat!-.0004],[lng!+.0005,lat!+.0004],[lng!-.0005,lat!+.0004],[lng!-.0005,lat!-.0004]] }))
export const landmark = { id:-200, lng:114.290, lat:30.584, height:160 }
export function demoAttributes(id:number): POI[] {
  const values=id===BUILDINGS_ID?buildings:id===MODEL_ID?[landmark]:[]
  return values.map((f,i)=>({type:'Feature',id:f.id,geometry:{type:'Point',coordinates:[f.lng,f.lat]},properties:{name:id===BUILDINGS_ID?`模拟建筑 ${i+1}`:'模拟地标',category:id===BUILDINGS_ID?'模拟建筑':'模拟模型',dataset_id:id,height_m:f.height,simulation:true}}))
}
