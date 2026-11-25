import {describe,it,expect,vi} from 'vitest'
import type {Map as LibreMap} from 'maplibre-gl'
import {MapLibreScene} from '../../../frontend/src/mapLayerPaint2D'
import {paintFeature,rasterCorners,fromLibreZoom,toLibreZoom,geometryAnchor} from '../../../frontend/src/mapLibreData'
import {layerStyle} from '../../../frontend/src/layerStyle'

describe('MapLibre adapter',()=>{
 it('keeps the existing 256px ground resolution when switching engines',()=>{
  for(const zoom of [0,5,12.5,19]){const native=toLibreZoom(zoom);expect(512*2**native).toBeCloseTo(256*2**zoom);expect(fromLibreZoom(native)).toBe(zoom)}
 })
 it('places image corners north-west clockwise and keeps GeoJSON longitude first',()=>{
  expect(rasterCorners([110,20,120,30])).toEqual([[110,30],[120,30],[120,20],[110,20]])
  expect(geometryAnchor({type:'Point',coordinates:[114.3,30.58]})).toEqual([114.3,30.58])
  expect(geometryAnchor({type:'Polygon',coordinates:[[[1,2],[5,2],[5,8],[1,2]]]})).toEqual([3,5])
 })
 it('updates native sources in place, preserves cross-type order and restores popup tint',()=>{
  const sources=new Map<string,any>(),layers=new Map<string,any>(),order:string[]=[]
  const map={addSource:vi.fn((id,data)=>sources.set(id,{...data,setData:vi.fn(function(this:any,value){this.data=value}),updateImage:vi.fn()})),getSource:(id:string)=>sources.get(id),removeSource:(id:string)=>sources.delete(id),addLayer:(layer:any)=>{layers.set(layer.id,layer);order.push(layer.id)},getLayer:(id:string)=>layers.get(id),removeLayer:(id:string)=>{layers.delete(id);order.splice(order.indexOf(id),1)},moveLayer:(id:string)=>{order.splice(order.indexOf(id),1);order.push(id)}} as unknown as LibreMap
  const scene=new MapLibreScene(map,'workspace'),style=layerStyle({stroke:'#48befe',fill:'#48befe'}),point=paintFeature({type:'Feature',geometry:{type:'Point',coordinates:[114,30]},properties:{}},'point',style,true),polygon=paintFeature({type:'Feature',geometry:{type:'Polygon',coordinates:[[[113,29],[115,29],[115,31],[113,29]]]},properties:{}},'polygon',style)
  point.properties.__image='point-icon'
  const bottom=scene.vector('polygon',[polygon]),top=scene.vector('point',[point]);scene.finish([bottom,top]);expect(order.at(-1)).toBe(top+'-point')
  scene.setOpen('point');const source=sources.get(top);expect(source.data.features[0].properties.__imagePaint).toBe('point-icon-open');expect(source.data.features[0].properties.__fillPaint).not.toBe('#ffd43b')
  scene.vector('point',[point]);expect(map.addSource).toHaveBeenCalledTimes(2);expect(source.data.features[0].properties.__imagePaint).toBe('point-icon-open')
  scene.setOpen();expect(source.data.features[0].properties.__fillPaint).toBe('#ffd43b');expect(point.properties.__fill).toBe('#ffd43b')
  scene.finish([top,bottom]);expect(order.at(-1)).toBe(bottom+'-point')
  scene.finish([top]);expect(sources.has(bottom)).toBe(false);expect(layers.has(bottom+'-fill')).toBe(false)
 })
 it('keeps edited geometry and original input independent',()=>{
  const original={type:'Feature' as const,geometry:{type:'LineString' as const,coordinates:[[114,30],[114.1,30.2],[114.3,30]]},properties:{name:'曲线'}}
  const result=paintFeature(original,'line',layerStyle({bezier:true,strokeWidth:4,dash:'dashed'}))
  expect(result.geometry.type==='LineString'&&result.geometry.coordinates.length).toBeGreaterThan(3);expect(original.geometry.coordinates).toHaveLength(3);expect(result.properties.__dash).toBe('dashed');expect(result.properties.__width).toBe(4)
 })
})
it('releases departed viewport images and ignores late image loads after removal',()=>{
 const loads:any[]=[],images=new Set<string>(),sources=new Map<string,any>(),layers=new Set<string>()
 vi.stubGlobal('Image',class {onload?:()=>void;crossOrigin='';src='';naturalWidth=48;naturalHeight=48;constructor(){loads.push(this)}})
 vi.stubGlobal('document',{createElement:()=>({width:0,height:0,getContext:()=>({drawImage(){},getImageData(){return {width:48,height:48,data:new Uint8ClampedArray(48*48*4)}},fillRect(){}})})})
 const map={addImage:(id:string)=>images.add(id),hasImage:(id:string)=>images.has(id),removeImage:(id:string)=>images.delete(id),addSource:(id:string)=>sources.set(id,{setData(){}}),getSource:(id:string)=>sources.get(id),removeSource:(id:string)=>sources.delete(id),addLayer:(layer:any)=>layers.add(layer.id),getLayer:(id:string)=>layers.has(id),removeLayer:(id:string)=>layers.delete(id),moveLayer(){}} as unknown as LibreMap
 try{
  const scene=new MapLibreScene(map,'viewport'),first=scene.image('first-label'),feature=paintFeature({type:'Feature',geometry:{type:'Point',coordinates:[114,30]},properties:{}},'label',layerStyle());feature.properties.__image=first
  const id=scene.vector('labels',[feature]);scene.finish([id]);loads[0].onload();expect(images.size).toBe(2)
  scene.vector('labels',[]);scene.finish([id]);expect(images.size).toBe(0)
  const next=scene.image('next-label');expect(next).not.toBe(first);loads[0].onload();expect(images.size).toBe(0)
  feature.properties.__image=next;scene.vector('labels',[feature]);scene.finish([id]);loads[1].onload();expect(images.has(next)).toBe(true)
  scene.destroy();expect(images.size).toBe(0)
 }finally{vi.unstubAllGlobals()}
})
