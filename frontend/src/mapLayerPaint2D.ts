import {type Map,type GeoJSONSource,type ImageSource,type LayerSpecification,type MapGeoJSONFeature} from 'maplibre-gl'
import type {PaintFeature} from './mapLibreData'
import {collection,darkenColor,rasterCorners} from './mapLibreData'
import type {RasterLayer} from './types/spatial'

/** Native WebGL sources. One source per workspace layer preserves cross-geometry stacking. */
export class MapLibreScene {
 private groups=new globalThis.Map<string,{features:PaintFeature[];layers:string[];raster?:RasterLayer}>()
 private urls=new globalThis.Map<string,string>()
 private nextImage=0
 private opened?:string
 private disposed=false
 constructor(private map:Map,private prefix:string){}
 image(url:string){
  const cached=this.urls.get(url);if(cached)return cached
  const id=`${this.prefix}-image-${this.nextImage++}`;this.urls.set(url,id)
  const image=new Image();image.crossOrigin='anonymous'
  image.onload=()=>{if(this.disposed||this.urls.get(url)!==id)return;const canvas=document.createElement('canvas');canvas.width=image.naturalWidth||48;canvas.height=image.naturalHeight||48;const ctx=canvas.getContext('2d')!;ctx.drawImage(image,0,0);if(!this.map.hasImage(id))this.map.addImage(id,ctx.getImageData(0,0,canvas.width,canvas.height));ctx.globalCompositeOperation='source-atop';ctx.fillStyle='rgba(0,0,0,.2)';ctx.fillRect(0,0,canvas.width,canvas.height);if(!this.map.hasImage(id+'-open'))this.map.addImage(id+'-open',ctx.getImageData(0,0,canvas.width,canvas.height))}
  image.src=url;return id
 }
 private data(features:PaintFeature[]){return collection(features.map(f=>{const p=f.properties,open=p.__key===this.opened;return {...f,properties:{...p,__strokePaint:open?darkenColor(String(p.__stroke)):p.__stroke,__fillPaint:open?darkenColor(String(p.__fill)):p.__fill,__imagePaint:p.__image?String(p.__image)+(open?'-open':''):''}}}))}
 setOpen(key?:string){if(this.opened===key)return;const old=this.opened;this.opened=key;for(const [id,g] of this.groups)if(g.features.some(f=>f.properties.__key===old||f.properties.__key===key))(this.map.getSource(id) as GeoJSONSource|undefined)?.setData(this.data(g.features))}
 vector(key:string,features:PaintFeature[]){
  const id=this.prefix+'-'+key,existing=this.groups.get(id)
  if(existing){existing.features=features;(this.map.getSource(id) as GeoJSONSource).setData(this.data(features));return id}
  this.map.addSource(id,{type:'geojson',data:this.data(features),tolerance:.25})
  const definitions:LayerSpecification[]=[
   {id:id+'-fill',type:'fill',source:id,filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':['get','__fillPaint'],'fill-opacity':['get','__fillOpacity']}},
   ...(['solid','dashed','dotted'] as const).map(dash=>({id:id+'-line-'+dash,type:'line' as const,source:id,filter:['all',['!=',['geometry-type'],'Point'],['==',['get','__dash'],dash]],layout:{'line-cap':'round' as const,'line-join':'round' as const},paint:{'line-color':['get','__strokePaint'],'line-width':['get','__width'],'line-opacity':['get','__strokeOpacity'],...(dash==='solid'?{}:{'line-dasharray':dash==='dashed'?[5,3]:[1,2.5]})}} as LayerSpecification)),
   {id:id+'-point',type:'symbol',source:id,filter:['all',['==',['geometry-type'],'Point'],['has','__image']],layout:{'icon-image':['get','__imagePaint'],'icon-size':['get','__scale'],'icon-offset':['get','__offset'],'icon-rotate':['get','__rotate'],'icon-allow-overlap':true,'icon-ignore-placement':true,'icon-rotation-alignment':'viewport'},paint:{'icon-opacity':['get','__opacity']}}
  ]
  definitions.forEach(layer=>this.map.addLayer(layer));this.groups.set(id,{features,layers:definitions.map(l=>l.id)});return id
 }
 raster(key:string,raster:RasterLayer){
  const id=this.prefix+'-'+key,g=this.groups.get(id),coordinates=rasterCorners(raster.bounds)
  if(g){if(g.raster?.url!==raster.url||(g.raster?.bounds.join(',')!==raster.bounds.join(',')))(this.map.getSource(id) as ImageSource).updateImage({url:raster.url,coordinates});g.raster=raster;return id}
  this.map.addSource(id,{type:'image',url:raster.url,coordinates});this.map.addLayer({id:id+'-raster',type:'raster',source:id,paint:{'raster-opacity':.75,'raster-fade-duration':0}});this.groups.set(id,{features:[],layers:[id+'-raster'],raster});return id
 }
 finish(ids:string[]){
  const keep=new Set(ids)
  for(const [id,g] of this.groups)if(!keep.has(id)){for(const layer of [...g.layers].reverse())if(this.map.getLayer(layer))this.map.removeLayer(layer);if(this.map.getSource(id))this.map.removeSource(id);this.groups.delete(id)}
  // Given bottom-to-top; moving each successive group to the top preserves all layer types.
  for(const id of ids)for(const layer of this.groups.get(id)?.layers??[])this.map.moveLayer(layer)
  // Discard old viewport label textures rather than accumulating every place ever visited.
  const used=new Set([...this.groups.values()].flatMap(g=>g.features.map(f=>f.properties.__image)))
  for(const [url,id] of this.urls)if(!used.has(id)){for(const key of [id,id+'-open'])if(this.map.hasImage(key))this.map.removeImage(key);this.urls.delete(url)}
 }
 hit(point:{x:number;y:number}):MapGeoJSONFeature|undefined{const layers=[...this.groups.values()].flatMap(g=>g.layers).filter(id=>this.map.getLayer(id));return layers.length?this.map.queryRenderedFeatures([point.x,point.y],{layers}).find(f=>f.properties.__key):undefined}
 has(key:string){return [...this.groups.values()].some(g=>g.features.some(f=>f.properties.__key===key))}
 destroy(){this.disposed=true;this.finish([]);for(const id of this.urls.values())for(const key of [id,id+'-open'])if(this.map.hasImage(key))this.map.removeImage(key);this.urls.clear()}
}
