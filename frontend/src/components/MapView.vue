<script setup lang="ts">
import {onMounted,onBeforeUnmount,watch,ref} from 'vue'
import {Map as LibreMap,ScaleControl,setWorkerUrl,type MapMouseEvent,type StyleSpecification} from 'maplibre-gl'
import type {Feature,FeatureCollection} from 'geojson'
import {toCanvas} from 'html-to-image'
import {drawingCollection,shouldSampleFreehand,type SketchConfig} from '../drawing'
import {frameQueue} from '../frameQueue'
import {MapLibreScene} from '../mapLayerPaint2D'
import {MapLibrePopup} from '../mapLibrePopup'
import {paintFeature,geometryAnchor,fromLibreZoom,toLibreZoom,type PaintFeature} from '../mapLibreData'
import {featureStyle,pointIconUrl,layerStyle,labelBillboard,type LayerStyle} from '../layerStyle'
import type {MapSnapshot} from '../mapSnapshot'
import type {POI,Region,VectorLayer,RasterLayer,StoredLayer} from '../types/spatial'
import {buildings,landmark} from '../demoLayers'
import AppIcon from './AppIcon.vue'
import {mapTools2D} from '../mapTools2D'
import {rangeCoordinates,type Coordinate,type DrawingShape,type Interaction,type MapSymbol,type Measurement} from '../mapInteractions'
import type {ExternalResource} from '../types/external'
import {mapSources,type Basemap,type MapPosition} from '../mapSources'
import {scaleDenominator} from '../scale'
import {bindGlassDrag} from '../mapGlass'
import {normalizeBounds,type MapViewport} from '../viewport'
import {mapPalette} from '../theme'

// MapLibre 6 ships its module worker separately; serve it from our own build.
setWorkerUrl('/maplibre/worker.js')
const props=defineProps<{layerStyles?:Record<number,LayerStyle>;sketch?:SketchConfig;selectedSymbol?:number;movingSymbol?:number;reportState:import('../resourceFeed').ReportState;interaction:Interaction;pins:ExternalResource[];symbols:MapSymbol[];measurement?:Measurement;models:StoredLayer[];drawingShape:DrawingShape;rasters:RasterLayer[];vectors:VectorLayer[];layerOrder:number[];terrainVisible?:boolean;buildingsVisible:boolean;modelVisible:boolean;features:POI[];visible:boolean;drawing:boolean;region?:Region;panelOpen:boolean;busy:boolean;basemap:Basemap;selected:number[];position:MapPosition}>()
const emit=defineEmits<{'draw-feature':[FeatureCollection];'symbol-select':[number,boolean];'symbol-move':[number,Coordinate];measure:[Coordinate[]];symbol:[MapSymbol['kind'],Coordinate[]];viewport:[MapViewport|null];region:[Region];point:[string];vertices:[number];zoom:[number];scale:[number];position:[MapPosition]}>()
const canvas=ref<HTMLElement>(),tileError=ref(false),engineError=ref(''),count=ref(0)
let map:LibreMap|undefined,workspace:MapLibreScene,sketchScene:MapLibreScene,popup:MapLibrePopup,tools:ReturnType<typeof mapTools2D>|undefined,ready=false,disposed=false,resizeObserver:ResizeObserver|undefined,stopGlass:(()=>void)|undefined
let vertices:Coordinate[]=[],drawVertices:Coordinate[]=[],lastFreehandPixel:Coordinate|undefined,hover:Coordinate|undefined
const pointFeature=(point:Coordinate,key:string,style:LayerStyle)=>paintFeature({type:'Feature',geometry:{type:'Point',coordinates:point},properties:{}},key,style)
function metersPerPixel(){if(!map)return 1;const y=map.getCanvas().clientHeight/2;return map.unproject([0,y]).distanceTo(map.unproject([100,y]))/100}
function padding(){return {left:props.panelOpen?(parseFloat(getComputedStyle(canvas.value!).getPropertyValue('--panel-width'))||402)+54:36,top:96,right:110,bottom:170}}
function fitExtent(bounds:[number,number,number,number]){if(!map)return;let [w,s,e,n]=bounds;if(e<w)e+=360;map.fitBounds([[w,s],[e,n]],{padding:padding(),maxZoom:toLibreZoom(14),duration:0})}
function fitFeatures(features:POI[]){if(!features.length)return;const xs=features.map(f=>f.geometry.coordinates[0]!),ys=features.map(f=>f.geometry.coordinates[1]!);fitExtent([Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)])}
function fitResults(){fitFeatures(props.features)}
function getExtent():[number,number,number,number]{const b=map!.getBounds();return [b.getWest(),b.getSouth(),b.getEast(),b.getNorth()]}
function getPosition(){const c=map!.getCenter();return {longitude:c.lng,latitude:c.lat,zoom:fromLibreZoom(map!.getZoom())}}
function emitView(){if(!ready||!map)return;const bounds=normalizeBounds(getExtent()),position=getPosition();emit('viewport',bounds?{bounds,zoom:position.zoom}:null);emit('position',position);emit('zoom',position.zoom);emit('point',`${position.longitude.toFixed(5)}°E, ${position.latitude.toFixed(5)}°N`);emit('scale',scaleDenominator(metersPerPixel()))}
function setBasemap(){if(!ready||!map)return;tileError.value=false;map.setLayoutProperty('base-standard','visibility',props.basemap==='standard'?'visible':'none');map.setLayoutProperty('base-satellite','visibility',props.basemap==='satellite'?'visible':'none')}
function assignPointImage(feature:PaintFeature,style:LayerStyle){feature.properties.__image=workspace.image(pointIconUrl(style));feature.properties.__scale=style.iconSize/48}
function renderVector(layer:VectorLayer){
 const fallback=layerStyle(layer.style),features:PaintFeature[]=[]
 for(const [i,raw] of layer.collection.features.entries()){
  const style=featureStyle(raw,fallback),f=paintFeature(raw,`layer:${layer.id}:${raw.id??i}`,style,props.selected.includes(Number(raw.id)))
  if(layer.geometry_type==='Text'&&raw.geometry.type==='Point'){
   const l=style.label,angle=l.direction*Math.PI/180,dx=l.offsetX*Math.cos(angle)-l.offsetY*Math.sin(angle),dy=l.offsetX*Math.sin(angle)+l.offsetY*Math.cos(angle),p=map!.project(raw.geometry.coordinates as Coordinate),end=map!.unproject([p.x+dx,p.y+dy]).toArray()
   Object.assign(f.properties,{__image:workspace.image(labelBillboard(String(raw.properties?.name??''),style)),__scale:1,__offset:[dx,dy]})
   if(l.arrowVisible){const anchor=raw.geometry.coordinates as Coordinate,geometry:PaintFeature['geometry']=l.arrow==='triangle'?{type:'Polygon',coordinates:[[anchor,map!.unproject([p.x+dx-6,p.y+dy]).toArray(),map!.unproject([p.x+dx+6,p.y+dy]).toArray(),anchor]]}:{type:'LineString',coordinates:l.arrow==='connector'?[anchor,map!.unproject([p.x,p.y+dy]).toArray(),end]:[anchor,end]};const arrow=paintFeature({type:'Feature',geometry,properties:{}},String(f.properties.__key),style);arrow.properties.__fill=style.stroke;arrow.properties.__fillOpacity=style.strokeOpacity;features.push(arrow)}
  }else if(raw.geometry.type==='Point'||raw.geometry.type==='MultiPoint'){if(props.selected.includes(Number(raw.id)))style.iconColor='#ffd43b';assignPointImage(f,style)}
  features.push(f)
  if(style.arrow&&f.geometry.type==='LineString'&&f.geometry.coordinates.length>1){const a=map!.project(f.geometry.coordinates.at(-2)! as Coordinate),b=map!.project(f.geometry.coordinates.at(-1)! as Coordinate),angle=Math.atan2(b.y-a.y,b.x-a.x),size=Math.max(15,style.strokeWidth*4),end=f.geometry.coordinates.at(-1)!,left=map!.unproject([b.x-size*Math.cos(angle-.45),b.y-size*Math.sin(angle-.45)]).toArray(),right=map!.unproject([b.x-size*Math.cos(angle+.45),b.y-size*Math.sin(angle+.45)]).toArray(),arrow=paintFeature({type:'Feature',geometry:{type:'Polygon',coordinates:[[end,left,right,end]]},properties:{}},String(f.properties.__key),style);Object.assign(arrow.properties,{__fill:style.stroke,__fillOpacity:style.strokeOpacity,__width:0});features.push(arrow)}
 }
 return features
}
function renderWorkspace(){
 if(!ready||!map)return
 const groups=new globalThis.Map<number,PaintFeature[]>(),rasters=new globalThis.Map<number,RasterLayer[]>()
 for(const layer of props.vectors)groups.set(layer.id,renderVector(layer))
 if(props.visible)for(const raw of props.features){const id=raw.properties.dataset_id,style=featureStyle(raw);if(props.selected.includes(raw.id))style.iconColor='#ffd43b';const feature=paintFeature(raw,`layer:${id}:${raw.id}`,style,props.selected.includes(raw.id));assignPointImage(feature,style);if(props.selected.includes(raw.id))feature.properties.__scale=(style.iconSize+6)/48;if(!groups.has(id))groups.set(id,[]);groups.get(id)!.push(feature)}
 if(props.buildingsVisible){const style=layerStyle(props.layerStyles?.[-2]);groups.set(-2,buildings.map(b=>paintFeature({type:'Feature',id:b.id,geometry:{type:'Polygon',coordinates:[b.ring]},properties:{name:`模拟建筑 ${-b.id-99} · ${b.height} m`}},'layer:-2:'+b.id,style,props.selected.includes(b.id))))}
 if(props.modelVisible){const style=layerStyle(props.layerStyles?.[-3]);const f=pointFeature([landmark.lng,landmark.lat],'layer:-3:landmark',style);f.properties.__name='模拟地标 · 切换三维查看模型';f.properties.__image=workspace.image('data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><path d="M14 2 26 14 14 26 2 14Z" stroke="#159ed0" stroke-width="3" fill="white"/></svg>'));groups.set(-3,[f])}
 for(const model of props.models){if(model.longitude===undefined||model.latitude===undefined)continue;const f=pointFeature([model.longitude,model.latitude],`layer:${model.id}:model`,layerStyle(props.layerStyles?.[model.id]));f.properties.__name=model.name+' · 三维模型';f.properties.__image=workspace.image('data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28"><path d="M14 2 26 14 14 26 2 14Z" stroke="#159ed0" stroke-width="3" fill="white"/></svg>'));groups.set(model.id,[f])}
 for(const raster of props.rasters)rasters.set(raster.id,[...(rasters.get(raster.id)??[]),raster])
 const rank=(id:number)=>{const i=props.layerOrder.indexOf(id);return i<0?props.layerOrder.length:i},ordered=[...new Set([...groups.keys(),...rasters.keys()])].sort((a,b)=>rank(b)-rank(a)),ids:string[]=[]
 for(const id of ordered){for(const [i,raster] of (rasters.get(id)??[]).entries())ids.push(workspace.raster(`raster-${id}-${i}`,raster));if(groups.has(id))ids.push(workspace.vector('layer-'+id,groups.get(id)!))}
 workspace.finish(ids)
 // Tools and previews remain above data without changing workspace order.
 tools?.paint();paintSketch()
 if(popup.key?.startsWith('layer:')&&!props.layerOrder.includes(Number(popup.key.split(':')[1])))popup.close()
}
function paintSketch(){
 if(!ready)return
 const style=layerStyle({stroke:mapPalette.selection,fill:mapPalette.selection,fillOpacity:.12,dash:'dashed'}),features:PaintFeature[]=[]
 if(props.region)features.push(paintFeature({type:'Feature',geometry:props.region,properties:{}},'query-region',style))
 if(props.drawing&&vertices.length){if(props.drawingShape!=='polygon'&&vertices.length===1&&hover)features.push(paintFeature({type:'Feature',geometry:{type:'Polygon',coordinates:[rangeCoordinates([vertices[0]!,hover],props.drawingShape,48)]},properties:{}},'range-preview',style));else if(vertices.length>1)features.push(paintFeature({type:'Feature',geometry:{type:'LineString',coordinates:vertices},properties:{}},'range-sketch',style));for(const [i,p] of vertices.entries()){const f=pointFeature(p,'range-point-'+i,style);f.properties.__image=sketchScene.image('data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"><circle cx="6" cy="6" r="4" fill="#2098d1" stroke="white" stroke-width="2"/></svg>'));features.push(f)}}
 if(drawVertices.length>1){const geometry={type:'LineString' as const,coordinates:drawVertices};features.push(paintFeature({type:'Feature',geometry,properties:{}},'feature-sketch',layerStyle({stroke:'#159ed0',bezier:props.sketch?.kind==='bezier',dash:'solid'})))}
 sketchScene.finish([sketchScene.vector('preview',features)])
}
function clearSketch(){previewQueue.cancel();vertices=[];hover=undefined;count.value=0;emit('vertices',0);paintSketch()}
function finish(){if(vertices.length>=(props.drawingShape==='polygon'?3:2)&&!props.busy){emit('region',{type:'Polygon',coordinates:[rangeCoordinates(vertices,props.drawingShape)]});clearSketch()}}
function finishDrawing(){if(!props.sketch)return false;const result=drawingCollection(props.sketch,drawVertices);if(!result)return false;emit('draw-feature',result);drawVertices=[];paintSketch();return true}
function sketchTap(point:Coordinate){if(!props.sketch)return false;if(props.sketch.kind==='freehand'){freehandQueue.cancel();if(drawVertices.length){if(drawVertices.length<8000)drawVertices.push(point);finishDrawing()}else{drawVertices=[point];const p=map!.project(point);lastFreehandPixel=[p.x,p.y]};paintSketch();return true}drawVertices.push(point);if(props.sketch.kind==='point'||props.sketch.kind==='text')finishDrawing();else paintSketch();return true}
function syncInteraction(){if(!ready||!map)return;const drawing=props.drawing||!!props.sketch;map.getContainer().classList.toggle('drawing-map',drawing);if(props.sketch?.kind==='freehand'||props.movingSymbol!==undefined)map.dragPan.disable();else map.dragPan.enable();if(drawing)popup.close()}
function showFeature(feature:Feature,key:string,name:string,point?:Coordinate,toggle=true){
 const position=point??geometryAnchor(feature.geometry);if(!position)return
 props.reportState.close();const content=document.createElement('div');content.className='poi-popup';const badge=document.createElement('span'),title=document.createElement('strong'),details=document.createElement('p');badge.textContent=String(feature.properties?.category??'要素信息');title.textContent=name||'地图要素';details.textContent=`WGS84 · ${position.map(n=>n.toFixed(5)).join(', ')}`;content.append(badge,title,details);popup.show(key,position,content,open=>workspace.setOpen(open?key:undefined),toggle)
}
function click(event:MapMouseEvent){
 const point=event.lngLat.toArray();emit('point',`${point[0].toFixed(5)}°E, ${point[1].toFixed(5)}°N`)
 if(tools?.tap(point))return
 if(sketchTap(point))return
 if(props.drawing){if(props.busy||vertices.length>=999||vertices.some(p=>p[0]===point[0]&&p[1]===point[1]))return;vertices.push(point);if(props.drawingShape!=='polygon'&&vertices.length===2){finish();return};count.value=vertices.length;emit('vertices',count.value);paintSketch();return}
 if(tools?.handleClick(event))return
 const feature=workspace.hit(event.point);if(feature)showFeature(feature,String(feature.properties.__key),String(feature.properties.__name),point);else popup.close()
}
const previewQueue=frameQueue<Coordinate>(point=>{hover=point;paintSketch()})
const freehandQueue=frameQueue<Coordinate>(point=>{if(!props.sketch||props.sketch.kind!=='freehand'||!drawVertices.length||!map)return;const p=map.project(point),pixel:Coordinate=[p.x,p.y];if(shouldSampleFreehand(lastFreehandPixel,pixel,drawVertices.length)){lastFreehandPixel=pixel;drawVertices.push(point);paintSketch()}})
function resetView(){clearSketch();map?.jumpTo({center:[props.position.longitude,props.position.latitude],zoom:toLibreZoom(props.position.zoom),padding:{left:0,top:0,right:0,bottom:0}});if(props.features.length)fitResults()}
function focusFeature(feature:POI){if(!props.visible||!ready)return;map!.fitBounds([feature.geometry.coordinates as Coordinate,feature.geometry.coordinates as Coordinate],{padding:padding(),maxZoom:toLibreZoom(15),duration:0});showFeature(feature,`layer:${feature.properties.dataset_id}:${feature.id}`,feature.properties.name,feature.geometry.coordinates as Coordinate,false)}
function pointAt(x:number,y:number):Coordinate|undefined{if(!map)return;return map.unproject([x*map.getCanvas().clientWidth,y*map.getCanvas().clientHeight]).toArray()}
function zoomIn(){map?.zoomIn()}function zoomOut(){map?.zoomOut()}
function finishSymbol(){return tools?.finishSymbol()??false}
async function renderFrame(){if(!map)return;await new Promise<void>(resolve=>{map!.once('render',()=>resolve());map!.triggerRepaint()})}
async function capture(visible=true):Promise<MapSnapshot>{
 if(!ready||!map)throw new Error('二维地图尚未加载完成')
 const previous=map.getLayoutProperty('base-'+props.basemap,'visibility')??'visible'
 try{if(!visible)map.setLayoutProperty('base-'+props.basemap,'visibility','none');if(!map.areTilesLoaded())await new Promise<void>(resolve=>{const done=()=>{clearTimeout(timeout);map?.off('idle',done);resolve()},timeout=setTimeout(done,6000);map!.once('idle',done)});await renderFrame();const image=await toCanvas(canvas.value!,{pixelRatio:1,skipFonts:true,backgroundColor:'#eef4f6',filter:node=>!(node instanceof HTMLElement&&node.classList.contains('maplibregl-control-container'))});return {canvas:image,metersPerPixel:metersPerPixel(),mode:'2d',capturedAt:new Date().toISOString()}}
 finally{if(!disposed)map.setLayoutProperty('base-'+props.basemap,'visibility',previous)}
}
defineExpose({pointAt,finishDrawing,finishSymbol,capture,fitExtent,getExtent,getPosition,fitFeatures,fitResults,resetView,focusFeature,zoomIn,zoomOut})
onMounted(()=>{
 try{
  const style:StyleSpecification={version:8,sources:{'base-standard':{type:'raster',tiles:[mapSources.standard.url],tileSize:256,maxzoom:19,attribution:mapSources.standard.attribution},'base-satellite':{type:'raster',tiles:[mapSources.satellite.url],tileSize:256,maxzoom:19,attribution:mapSources.satellite.attribution}},layers:[{id:'background',type:'background',paint:{'background-color':'#e8eef6'}},{id:'base-standard',type:'raster',source:'base-standard',layout:{visibility:props.basemap==='standard'?'visible':'none'},paint:{'raster-opacity':.52,'raster-saturation':-.5,'raster-fade-duration':0}},{id:'base-satellite',type:'raster',source:'base-satellite',layout:{visibility:props.basemap==='satellite'?'visible':'none'},paint:{'raster-fade-duration':0}}]}
  map=new LibreMap({container:canvas.value!,style,center:[props.position.longitude,props.position.latitude],zoom:toLibreZoom(props.position.zoom),minZoom:-1,maxZoom:18,canvasContextAttributes:{preserveDrawingBuffer:true,antialias:true},attributionControl:{compact:true},renderWorldCopies:false,dragRotate:false,pitchWithRotate:false,maxPitch:0})
  map.doubleClickZoom.disable();map.touchZoomRotate.disableRotation();map.addControl(new ScaleControl({maxWidth:100,unit:'metric'}),'bottom-right')
  map.on('error',event=>{if(('sourceId' in event?event.sourceId:undefined)==='base-'+props.basemap)tileError.value=true;else console.warn('二维地图资源加载失败',event.error.message)})
  map.on('load',()=>{if(disposed||!map)return;ready=true;workspace=new MapLibreScene(map,'workspace');sketchScene=new MapLibreScene(map,'drawing');popup=new MapLibrePopup(map,()=>props.panelOpen);tools=mapTools2D(map,()=>props,popup,p=>emit('measure',p),(kind,p)=>emit('symbol',kind,p),(id,moving)=>emit('symbol-select',id,moving),(id,p)=>emit('symbol-move',id,p));renderWorkspace();syncInteraction();emitView()})
  map.on('click',event=>{if(ready)click(event)});map.on('dblclick',event=>{if(ready)tools?.handleClick(event,true)})
  map.on('mousemove',event=>{if(!ready)return;if(props.sketch?.kind==='freehand')freehandQueue.push(event.lngLat.toArray());if(props.drawing&&props.drawingShape!=='polygon'&&vertices.length===1)previewQueue.push(event.lngLat.toArray());if(!props.drawing&&!props.sketch)map!.getCanvas().style.cursor=props.movingSymbol!==undefined?'move':workspace.hit(event.point)?'pointer':''})
  map.on('moveend',()=>{emitView();if(ready&&props.vectors.some(l=>l.geometry_type==='Text'||l.style?.arrow))renderWorkspace()})
  stopGlass=bindGlassDrag(map.getContainer());resizeObserver=new ResizeObserver(()=>{if(!canvas.value?.clientWidth||!canvas.value.clientHeight)return;map?.resize();emitView()});resizeObserver.observe(canvas.value!)
 }catch(error){engineError.value='无法启动 MapLibre 二维地图，请确认浏览器支持 WebGL。';console.error(error)}
})
watch(()=>[props.rasters,props.vectors,props.features,props.visible,props.selected,props.layerOrder,props.buildingsVisible,props.modelVisible,props.models,props.layerStyles],renderWorkspace)
watch(()=>props.basemap,setBasemap)
watch(()=>props.drawing,()=>{clearSketch();syncInteraction()})
watch(()=>props.region,paintSketch)
watch(()=>props.sketch,()=>{freehandQueue.cancel();drawVertices=[];lastFreehandPixel=undefined;paintSketch();syncInteraction()})
watch(()=>[props.interaction,props.pins,props.symbols,props.measurement,props.models,props.selectedSymbol,props.movingSymbol],()=>{tools?.paint();syncInteraction()},{deep:true})
watch(()=>props.drawingShape,clearSketch)
onBeforeUnmount(()=>{disposed=true;ready=false;freehandQueue.cancel();previewQueue.cancel();resizeObserver?.disconnect();stopGlass?.();popup?.close();tools?.destroy();workspace?.destroy();sketchScene?.destroy();map?.remove()})
</script>
<template>
 <div ref="canvas" class="map-canvas maplibre-map" aria-label="MapLibre 二维地图"></div>
 <div v-if="drawing" class="drawing-instruction glass" role="status"><AppIcon name="polygon" :size="17"/><span>{{drawingShape==='rectangle'?'依次点击矩形的两个对角点':drawingShape==='circle'?'依次点击圆心和半径点':'点击地图添加顶点'}} <b>{{count}} / {{drawingShape==='polygon'?999:2}}</b></span><button v-if="drawingShape==='polygon'" class="primary-button" :disabled="count<3||busy" @click="finish">完成范围（{{count}} 点）<AppIcon name="check" :size="14"/></button></div>
 <div v-if="engineError||tileError" class="tile-warning glass" role="status"><AppIcon name="info" :size="15"/>{{engineError||'底图暂不可用，点位查询仍可正常执行。'}}</div>
</template>
