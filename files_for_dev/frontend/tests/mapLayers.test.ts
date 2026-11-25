import { afterEach,beforeEach,describe,expect,it,vi } from 'vitest'
import { effectScope,nextTick,type EffectScope } from 'vue'
import { api } from '../../../frontend/src/api/client'
import { useWorkbench } from '../../../frontend/src/composables/useWorkbench'
import { useMapLayers } from '../../../frontend/src/composables/useMapLayers'
import { bboxText } from '../../../frontend/src/viewport'
import type { POI,Result } from '../../../frontend/src/types/spatial'
const view={bounds:[114.2,30.5,114.4,30.7] as [number,number,number,number],zoom:12}
vi.mock('../../../frontend/src/api/client',()=>({api:{query:vi.fn(),workspaceLayers:vi.fn(),workspaceFeatures:vi.fn(),saveRange:vi.fn(),administrativeFeatures:vi.fn(),layerBounds:vi.fn()},errorMessage:(e:unknown)=>e instanceof Error?e.message:'error'}))
const feature=(id:number,longitude=114.3):POI=>({type:'Feature',id,geometry:{type:'Point',coordinates:[longitude,30.6]},properties:{name:`POI ${id}`,category:'医院',dataset_id:1}})
const response=(features:POI[],total=features.length):Result=>({type:'FeatureCollection',features,total,limit:500,offset:0,truncated:total>features.length})
const scopes:EffectScope[]=[]
function workspace(ready=true){
  const scope=effectScope();scopes.push(scope)
  return scope.run(()=>{const {state}=useWorkbench();state.layers=[{id:1,name:'POI',group:'default',source:'synthetic',srid:4326,feature_count:2,imported_at:''}];const layers=useMapLayers(state);if(ready)layers.setViewport(view);return {state,layers}})!
}
beforeEach(()=>{vi.useFakeTimers();vi.resetAllMocks();vi.mocked(api.query).mockResolvedValue(response([feature(1),feature(2)]));vi.mocked(api.workspaceLayers).mockResolvedValue([])})
afterEach(()=>{scopes.splice(0).forEach(s=>s.stop());vi.useRealTimers();vi.unstubAllGlobals()})
describe('viewport-only map layers',()=>{
  it('keeps agent drawings in memory, independent of existing layer styles and persistent storage',async()=>{
    const storage={getItem:()=>null,setItem:vi.fn()};vi.stubGlobal('localStorage',storage)
    const {layers}=workspace();const original=JSON.stringify(layers.layers.value.find(l=>l.id===1)?.style)
    const id=layers.addTemporary('point',{type:'FeatureCollection',features:[feature(8)]},'临时救援点',{icon:'rescue'} as any)
    layers.rename(id,'临时新名称');await layers.load(id);await nextTick();await vi.runAllTimersAsync()
    expect(layers.vectorLayers.value.find(l=>l.id===id)?.collection.features).toHaveLength(1)
    expect(api.workspaceFeatures).not.toHaveBeenCalled()
    expect(JSON.stringify(layers.layers.value.find(l=>l.id===1)?.style)).toBe(original)
    expect(storage.setItem.mock.calls.every(([,raw])=>!String(raw).includes(String(id)))).toBe(true)
    const reopened=workspace();expect(reopened.layers.layers.value.some(l=>l.temporary)).toBe(false)
    layers.clearTemporary();expect(layers.layers.value.some(l=>l.temporary)).toBe(false)
  })
  it('moves layer rows in stacking order without fetching geometry again',async()=>{
    const {layers}=workspace();await vi.runAllTimersAsync();vi.mocked(api.query).mockClear()
    layers.reorder(-2,1);await nextTick();expect(layers.layers.value.findIndex(l=>l.id===-2)).toBeLessThan(layers.layers.value.findIndex(l=>l.id===1))
    layers.reorder(1,-2);await nextTick();expect(layers.layers.value.findIndex(l=>l.id===1)).toBeLessThan(layers.layers.value.findIndex(l=>l.id===-2))
    expect(api.query).not.toHaveBeenCalled()
  })

  it('does not request geometry before a viewport exists, and never preloads the administrative layer',async()=>{
    const {layers}=workspace(false);await layers.reload();await layers.load(1);await vi.runAllTimersAsync()
    expect(api.query).not.toHaveBeenCalled();expect(api.administrativeFeatures).not.toHaveBeenCalled()
    layers.setViewport(view);await vi.runAllTimersAsync()
    expect(api.query).toHaveBeenCalledTimes(1);expect(api.administrativeFeatures).not.toHaveBeenCalled()
  })
  it('requests a bounded visible page without crawling the complete dataset',async()=>{
    vi.mocked(api.query).mockResolvedValue(response([feature(1)],1000000))
    const {state,layers}=workspace();state.filters={name:'未提交的内容'};await layers.load(1)
    expect(api.query).toHaveBeenCalledTimes(1)
    expect(api.query).toHaveBeenCalledWith({dataset_id:1,bbox:bboxText(view.bounds),limit:500,offset:0},undefined,expect.any(AbortSignal))
    expect(layers.features.value.map(f=>f.id)).toEqual([1]);expect(layers.limited.value[1]).toBe(true)
  })
  it('cancels old viewport requests and ignores late responses',async()=>{
    let finish!:(value:Result)=>void
    vi.mocked(api.query).mockReturnValueOnce(new Promise(resolve=>{finish=resolve})).mockResolvedValueOnce(response([feature(2,120.5)]))
    const {layers}=workspace();const old=layers.load(1),signal=vi.mocked(api.query).mock.calls[0]![2]!
    layers.setViewport({bounds:[120,30,121,31],zoom:13});expect(signal.aborted).toBe(true)
    await layers.load(1);finish(response([feature(1)]));await old
    expect(layers.features.value.map(f=>f.id)).toEqual([2]);expect(layers.data.value[1]?.map(f=>f.id)).toEqual([2])
  })
  it('clears old geometry while the map moves, hides layers without extra requests and retries failures',async()=>{
    const {layers}=workspace();await layers.load(1);expect(layers.features.value).toHaveLength(2)
    layers.setVisible(1,false);await vi.runAllTimersAsync();expect(layers.features.value).toEqual([])
    layers.setVisible(1,true);vi.mocked(api.query).mockRejectedValueOnce(new Error('网络故障'));await layers.load(1)
    expect(layers.errors.value[1]).toBe('网络故障')
    await layers.load(1,true);expect(layers.errors.value[1]).toBeUndefined()
    layers.setViewport(null);expect(layers.features.value).toEqual([])
  })
  it('resets administrative visibility on startup and loads only the requested view after an explicit enable',async()=>{
    vi.stubGlobal('localStorage',{getItem:()=>JSON.stringify({'-4':{visible:true}}),setItem:vi.fn()})
    const {layers}=workspace();expect(layers.layers.value.find(l=>l.id===-4)?.visible).toBe(false)
    vi.mocked(api.administrativeFeatures).mockResolvedValue({type:'FeatureCollection',features:[]})
    layers.setVisible(-4,true);await layers.load(-4)
    expect(api.administrativeFeatures).toHaveBeenCalledWith({bbox:bboxText(view.bounds),zoom:12,limit:500},expect.any(AbortSignal))
  })
  it('keeps sorting and names in storage without refetching geometry',async()=>{
    const saved=new Map<string,string>();vi.stubGlobal('localStorage',{getItem:(k:string)=>saved.get(k)??null,setItem:(k:string,v:string)=>saved.set(k,v)})
    const {layers}=workspace();await layers.load(1);await vi.runAllTimersAsync();const calls=vi.mocked(api.query).mock.calls.length
    layers.rename(1,'医疗设施');layers.reorder(-2,1);await nextTick();await vi.runAllTimersAsync()
    expect(layers.layers.value[0]?.id).toBe(-2);expect(api.query).toHaveBeenCalledTimes(calls)
    const restored=workspace().layers;expect(restored.layers.value[0]?.id).toBe(-2);expect(restored.layers.value.find(l=>l.id===1)?.name).toBe('医疗设施')
  })
  it('uses extent metadata for zoom-to-layer and registers drawn range metadata without downloading full vectors',async()=>{
    vi.mocked(api.saveRange).mockResolvedValue({id:9,name:'范围1',source:'地图绘制范围',feature_count:1,imported_at:'',format:'GeoJSON',has_geometry:true,range:true,bounds:[114.25,30.55,114.35,30.65]})
    const {layers}=workspace();const id=await layers.saveRange({type:'Polygon',coordinates:[[[114.25,30.55],[114.35,30.55],[114.35,30.65],[114.25,30.55]]]})
    expect(id).toBe(-10009);expect(layers.activeGroup.value).toBe('user');expect(layers.rangeLayers.value.some(l=>l.id===id)).toBe(true)
    expect(await layers.bounds(id)).toEqual([114.25,30.55,114.35,30.65]);expect(api.workspaceFeatures).not.toHaveBeenCalled()
  })
  it('keeps feature identifiers stable between viewports and avoids raster previews outside the visible extent',async()=>{
    vi.mocked(api.workspaceLayers).mockResolvedValue([{id:8,name:'面',source:'上传',feature_count:3,imported_at:'',format:'GeoJSON',has_geometry:true,range:true},{id:9,name:'栅格',source:'获取',feature_count:0,imported_at:'',format:'TIF',has_geometry:false,range:false,bounds:[114.1,30.4,114.3,30.6]}])
    const f={type:'Feature' as const,id:2,properties:{name:'同一要素'},geometry:{type:'Polygon' as const,coordinates:[[[114.2,30.5],[114.3,30.5],[114.3,30.6],[114.2,30.5]]]}}
    vi.mocked(api.workspaceFeatures).mockResolvedValue({type:'FeatureCollection',features:[f]})
    const {layers}=workspace();await layers.reload();await layers.load(-10008)
    expect(layers.attributes(-10008)[0]?.id).toBe(-1000800002)
    expect(layers.rasterLayers.value[0]?.bounds).toEqual([114.2,30.5,114.3,30.6])
    expect(layers.rasterLayers.value[0]?.url).toContain('bbox=114.2000000,30.5000000,114.3000000,30.6000000')
    layers.setViewport({bounds:[120,30,121,31],zoom:12});expect(layers.rasterLayers.value).toEqual([])
    await layers.load(-10008);expect(layers.attributes(-10008)[0]?.id).toBe(-1000800002)
  })
})

it('does not load vector geometry when its extent is outside the viewport',async()=>{
  vi.mocked(api.workspaceLayers).mockResolvedValue([{id:12,name:'远处面',source:'上传',feature_count:100000,imported_at:'',format:'GeoJSON',has_geometry:true,range:true,bounds:[120,40,121,41]}])
  const {layers}=workspace();await layers.reload();await layers.load(-10012);await vi.runAllTimersAsync()
  expect(api.workspaceFeatures).not.toHaveBeenCalled()
})

it('starts population disabled despite old preferences, then preserves an explicit enable during reload',async()=>{
 vi.stubGlobal('localStorage',{getItem:()=>JSON.stringify({'-10018':{visible:true}}),setItem:vi.fn()})
 vi.mocked(api.workspaceLayers).mockResolvedValue([{id:18,name:'人口栅格',source:'LandScan',feature_count:0,imported_at:'',format:'TIF',group:'default',raster_role:'population',default_visible:true,has_geometry:false,range:false,bounds:[114.1,30.4,114.4,30.7]}])
 const {layers}=workspace();await layers.reload();expect(layers.layers.value.find(l=>l.id===-10018)?.visible).toBe(false);expect(layers.rasterLayers.value).toEqual([])
 layers.setVisible(-10018,true);await layers.reload();expect(layers.rasterLayers.value).toHaveLength(1)
})
it('removes saved rectangular geometry immediately even while a viewport request is in flight',async()=>{
 vi.mocked(api.workspaceLayers).mockResolvedValue([{id:21,name:'范围1',source:'绘制',feature_count:1,imported_at:'',format:'GeoJSON',has_geometry:true,range:true,bounds:view.bounds}])
 vi.mocked(api.workspaceFeatures).mockResolvedValue({type:'FeatureCollection',features:[{type:'Feature',id:1,geometry:{type:'Polygon',coordinates:[[[114.2,30.5],[114.4,30.5],[114.4,30.7],[114.2,30.7],[114.2,30.5]]]},properties:{}}]})
 const {layers}=workspace();await layers.reload();await layers.load(-10021);expect(layers.vectorLayers.value).toHaveLength(1);layers.remove(-10021);expect(layers.vectorLayers.value).toEqual([]);expect(layers.rangeLayers.value.some(l=>l.id===-10021)).toBe(false)
})

it('starts terrain disabled even if a previous browser visit enabled it',()=>{
 vi.stubGlobal('localStorage',{getItem:()=>JSON.stringify({'-1':{visible:true}}),setItem:vi.fn()})
 const {layers}=workspace();expect(layers.layers.value.find(l=>l.id===-1)?.visible).toBe(false)
 layers.setVisible(-1,true);expect(layers.layers.value.find(l=>l.id===-1)?.visible).toBe(true)
})
