import { computed, getCurrentScope, onScopeDispose, ref, watch } from 'vue'
import type { FeatureCollection } from 'geojson'
import { api, errorMessage } from '../api/client'
import type { WorkbenchState } from './useWorkbench'
import { demoLayers, demoAttributes, type WorkspaceLayer } from '../demoLayers'
import type { MapFeature, POI, StoredLayer, VectorLayer, RasterLayer, Region } from '../types/spatial'
import { bboxText, intersectBounds, inViewport, boundsOverlap, type MapViewport } from '../viewport'
import { geometryBounds } from '../vectorLayers'
import { useTaskMessages } from './useTaskMessages'
interface LayerPreferences { name?: string; visible?: boolean; removed?: boolean; order?:number }
const KEY='geoinfoagent.map-layers.v1', MAX_FEATURES=2000
export const workspaceId=(id:number)=>-10000-id
export function useMapLayers(state:WorkbenchState){
  let saved:Record<string,LayerPreferences>={}
  try{const value=JSON.parse(localStorage.getItem(KEY)??'{}');if(value&&typeof value==='object'&&!Array.isArray(value))saved=value}catch{/* Storage is optional. */}
  // The administrative layer always starts unloaded, even after an earlier manual enable.
  saved[-4]={...saved[-4],visible:false}
  saved[-1]={...saved[-1],visible:false}
  const preferences=ref(saved),stored=ref<StoredLayer[]>([]),vectors=ref<Record<number,FeatureCollection>>({}),viewport=ref<MapViewport>()
  const activeGroup=ref<'default'|'user'|'third_party'>('default'),data=ref<Record<number,POI[]>>({})
  const errors=ref<Record<number,string>>({}),loading=ref<Record<number,boolean>>({}),limited=ref<Record<number,boolean>>({})
  const selected=ref<number[]>([]),layerMode=ref(true),tasks=useTaskMessages()
  let generation=0,timer:ReturnType<typeof setTimeout>|undefined,disposed=false
  const populationInitialized=new Set<number>()
  const requests=new Map<number,{generation:number;controller:AbortController;promise:Promise<void>}>(),loaded=new Map<number,number>()
  const sourceLayers=computed<WorkspaceLayer[]>(()=>[...state.layers.map(l=>({...l,group:l.group??'user',kind:'poi' as const,format:'GeoJSON'})),...demoLayers.map(l=>({...l,group:'default' as const})),...stored.value.map(l=>({...l,id:workspaceId(l.id),srid:4326,group:l.group??'user' as const,kind:l.kind??(l.has_geometry?'vector' as const:l.bounds?'raster' as const:'file' as const)}))])
  const layers=computed(()=>sourceLayers.value.filter(l=>!preferences.value[l.id]?.removed).map((l,index)=>({...l,name:preferences.value[l.id]?.name??l.name,visible:preferences.value[l.id]?.visible??('default_visible' in l?l.default_visible??true:l.id!==-4),order:preferences.value[l.id]?.order??index})).sort((a,b)=>a.order-b.order))
  const removed=computed(()=>sourceLayers.value.filter(l=>preferences.value[l.id]?.removed))
  const activeSpatial=computed(()=>layers.value.filter(l=>l.visible&&(l.kind==='poi'||l.kind==='vector')).filter(l=>layerMode.value||l.kind!=='poi'||!state.applied?.filters.dataset_id||l.id===state.applied.filters.dataset_id).filter(l=>!l.bounds||!viewport.value||boundsOverlap(l.bounds,viewport.value.bounds)).slice(0,MAX_FEATURES))
  const features=computed(()=>!viewport.value?[]:layers.value.filter(l=>l.visible&&l.kind==='poi').flatMap(l=>data.value[l.id]??[]).filter(f=>inViewport(f.geometry.coordinates,viewport.value!.bounds)))
  const vectorLayers=computed<VectorLayer[]>(()=>layers.value.filter(l=>l.visible&&vectors.value[l.id]).map(l=>({id:l.id,name:l.name,collection:vectors.value[l.id]!})))
  const rasterLayers=computed<RasterLayer[]>(()=>!viewport.value?[]:layers.value.filter(l=>l.visible&&l.kind==='raster'&&l.bounds).flatMap(l=>intersectBounds(l.bounds!,viewport.value!.bounds).map(bounds=>({id:l.id,bounds,url:`/api/workspace/layers/${-l.id-10000}/preview?bbox=${bboxText(bounds)}&render=2`}))))
  const modelLayers=computed(()=>layers.value.filter(l=>l.visible&&l.kind==='asset-model'&&viewport.value&&l.bounds&&boundsOverlap(l.bounds,viewport.value.bounds)).slice(0,30).map(l=>({...stored.value.find(s=>workspaceId(s.id)===l.id)!,id:l.id})))
  const rangeLayers=computed(()=>layers.value.filter(l=>l.range))
  watch(preferences,value=>{try{localStorage.setItem(KEY,JSON.stringify(value))}catch{/* Non-persistent mode. */}},{deep:true})
  function attributes(id:number):MapFeature[]{
    if(id===-2||id===-3)return viewport.value?demoAttributes(id).filter(f=>inViewport(f.geometry.coordinates,viewport.value!.bounds)):[]
    return id<0?vectors.value[id]?.features as MapFeature[]??[]:data.value[id]??[]
  }
  function refreshWindow(delay=180){
    generation++;clearTimeout(timer)
    for(const request of requests.values())request.controller.abort()
    requests.clear();loaded.clear();loading.value={};data.value={};vectors.value={};limited.value={}
    if(!viewport.value||disposed)return
    timer=setTimeout(()=>{void runWindow(generation)},delay)
  }
  async function runWindow(version:number){
    const queue=activeSpatial.value.map(l=>l.id)
    // Bound network concurrency as well as the combined feature count.
    await Promise.all(Array.from({length:Math.min(3,queue.length)},async()=>{while(queue.length&&version===generation&&!disposed){const id=queue.shift()!;await load(id)}}))
    if(version===generation&&Object.values(limited.value).some(Boolean))tasks.publish('当前视图要素较多，已显示概览；请放大地图查看完整细节','map-density')
  }
  function load(id:number,force=false):Promise<void>{
    if(!viewport.value||disposed||!activeSpatial.value.some(l=>l.id===id))return Promise.resolve()
    const existing=requests.get(id)
    if(existing?.generation===generation)return existing.promise
    if(loaded.get(id)===generation&&!force)return Promise.resolve()
    existing?.controller.abort()
    const version=generation,view=viewport.value,controller=new AbortController()
    const limit=Math.max(1,Math.min(500,Math.floor(MAX_FEATURES/Math.max(1,activeSpatial.value.length))))
    const params={bbox:bboxText(view.bounds),zoom:view.zoom,limit}
    loading.value[id]=true;delete errors.value[id]
    const promise=(async()=>{
      try{
        if(id<0){
          const result=id===-4?await api.administrativeFeatures(params,controller.signal):await api.workspaceFeatures(-id-10000,params,controller.signal)
          if(version!==generation||controller.signal.aborted||disposed)return
          vectors.value[id]={type:'FeatureCollection',features:result.features.map(f=>({...f,id:id*100000-Number(f.id),properties:{...f.properties,dataset_id:id}}))}
          limited.value[id]=!!result.truncated
        }else{
          const context=layerMode.value?undefined:state.applied
          const result=await api.query({...context?.filters,dataset_id:id,bbox:params.bbox,limit,offset:0},context?.region,controller.signal)
          if(version!==generation||controller.signal.aborted||disposed)return
          data.value[id]=result.features;limited.value[id]=result.truncated
        }
        loaded.set(id,version)
      }catch(e){if(version===generation&&!controller.signal.aborted&&!disposed)errors.value[id]=errorMessage(e)}
      finally{if(version===generation){loading.value[id]=false;requests.delete(id)}}
    })()
    requests.set(id,{generation:version,controller,promise});return promise
  }
  function setViewport(view:MapViewport|null){
    if(!view){state.viewport=undefined;viewport.value=undefined;refreshWindow();return}
    if(viewport.value&&bboxText(viewport.value.bounds)===bboxText(view.bounds)&&Math.abs(viewport.value.zoom-view.zoom)<.1)return
    state.viewport=view.bounds;viewport.value=view;refreshWindow()
  }
  // Names, order, task messages and pointer coordinates do not invalidate spatial queries.
  watch(()=>JSON.stringify([layers.value.filter(l=>l.visible).map(l=>[l.id,l.kind]).sort((a,b)=>Number(a[0])-Number(b[0])),layerMode.value,layerMode.value?null:state.applied]),()=>refreshWindow(),{flush:'sync'})
  async function reload(){try{stored.value=await api.workspaceLayers();for(const l of stored.value)if(l.group==='default'&&l.raster_role==='population'&&!populationInitialized.has(l.id)){preferences.value[workspaceId(l.id)]={...preferences.value[workspaceId(l.id)],visible:false};populationInitialized.add(l.id)};refreshWindow(0)}catch(e){errors.value[0]=errorMessage(e)}}
  function update(id:number,patch:LayerPreferences){preferences.value[id]={...preferences.value[id],...patch}}
  function rename(id:number,name:string){if(name.trim())update(id,{name:name.trim().slice(0,120)})}
  function setVisible(id:number,visible:boolean){update(id,{visible})}
  function remove(id:number){update(id,{removed:true});if(state.filters.dataset_id===id)state.filters.dataset_id=undefined}
  function selectForLayer(id:number,ids:number[]){const current=new Set(attributes(id).map(f=>f.id));selected.value=[...new Set([...selected.value.filter(value=>!current.has(value)),...ids.filter(value=>current.has(value))])]}
  function reorder(from:number,to:number){const ids=layers.value.map(l=>l.id),a=ids.indexOf(from),b=ids.indexOf(to);if(a<0||b<0||a===b)return;ids.splice(a,1);ids.splice(b,0,from);ids.forEach((id,index)=>update(id,{order:index}))}
  async function saveRange(geometry:Region,shapeType:import('../mapInteractions').DrawingShape='polygon'){const row=await api.saveRange(geometry,layers.value.map(l=>l.name),shapeType);stored.value.push(row);activeGroup.value='user';return workspaceId(row.id)}
  async function bounds(id:number){if(id===-2||id===-3)return geometryBounds({type:'FeatureCollection',features:demoAttributes(id)})??null;return layers.value.find(l=>l.id===id)?.bounds??await api.layerBounds(id)}
  if(getCurrentScope())onScopeDispose(()=>{disposed=true;generation++;clearTimeout(timer);for(const request of requests.values())request.controller.abort()})
  return {layers,removed,data,errors,loading,limited,features,selected,layerMode,load,rename,remove,selectForLayer,setVisible,reload,saveRange,attributes,reorder,activeGroup,vectorLayers,rasterLayers,rangeLayers,modelLayers,setViewport,viewport,bounds,restore:(id:number)=>update(id,{removed:false})}
}
export type MapLayers=ReturnType<typeof useMapLayers>
