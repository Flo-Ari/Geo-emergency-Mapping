<script setup lang="ts">
import {drawingCollection,shouldSampleFreehand,type SketchConfig} from '../drawing'
import type {FeatureCollection} from 'geojson'
import {paintVector3D} from '../mapLayerPaint3D'
import {featureStyle,pointIconUrl,layerStyle,type LayerStyle} from '../layerStyle'
import {BillboardGraphics} from 'cesium'
import {frameQueue} from '../frameQueue'
import type {MapSnapshot} from '../mapSnapshot'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { CallbackProperty,ArcType,Cartesian2, Cartesian3, CustomDataSource, JulianDate, Color, ColorMaterialProperty, ConstantProperty, GeoJsonDataSource, Rectangle, SingleTileImageryProvider, HeadingPitchRange, Matrix4, HeightReference, ArcGISTiledElevationTerrainProvider, EllipsoidTerrainProvider, ImageryLayer, Math as CesiumMath, PolygonHierarchy, PointGraphics, ScreenSpaceEventHandler, ScreenSpaceEventType, UrlTemplateImageryProvider, Viewer } from 'cesium'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import type { POI, Region, VectorLayer, RasterLayer } from '../types/spatial'
import { mapSources, heightToZoom, zoomToHeight, type Basemap, type MapPosition } from '../mapSources'
import { scaleDenominator } from '../scale'
import { normalizeBounds, type MapViewport } from '../viewport'
import { mapPalette } from '../theme'
import { buildings, landmark } from '../demoLayers'
import { closePolygon } from '../geometry'
import AppIcon from './AppIcon.vue'
import {mapTools3D} from '../mapTools3D'
import {rangeCoordinates,type Coordinate,type DrawingShape,type Interaction,type MapSymbol,type Measurement} from '../mapInteractions'
import type {ExternalResource} from '../types/external'
import type {StoredLayer} from '../types/spatial'
import { bindGlassDrag } from '../mapGlass'
const props = defineProps<{ layerStyles?:Record<number,LayerStyle>;sketch?:SketchConfig; selectedSymbol?:number;movingSymbol?:number; reportState:import('../resourceFeed').ReportState; interaction:Interaction; pins:ExternalResource[]; symbols:MapSymbol[]; measurement?:Measurement; models:StoredLayer[]; drawingShape:DrawingShape; rasters:RasterLayer[]; vectors:VectorLayer[]; layerOrder:number[]; terrainVisible: boolean; buildingsVisible: boolean; modelVisible: boolean; features: POI[]; selected: number[]; basemap: Basemap; position: MapPosition; region?: Region; drawing: boolean; busy: boolean; visible?: boolean; panelOpen?: boolean }>()
const emit = defineEmits<{ 'draw-feature':[FeatureCollection]; 'symbol-select':[number,boolean];'symbol-move':[number,Coordinate]; measure:[Coordinate[]]; symbol:[MapSymbol['kind'],Coordinate[]]; viewport:[MapViewport|null]; point: [string]; zoom: [number]; scale: [number]; position: [MapPosition]; vertices: [number]; region: [Region] }>()
const symbolCount=ref(0)
let drawVertices:Coordinate[]=[],lastFreehandPixel:[number,number]|undefined,freehandPositions:Cartesian3[]=[]
const freehandQueue=frameQueue<Cartesian2>(pixel=>{if(props.sketch?.kind!=='freehand'||!drawVertices.length||!viewer)return;const screen:[number,number]=[pixel.x,pixel.y];if(!shouldSampleFreehand(lastFreehandPixel,screen,drawVertices.length))return;const point=pickGround(pixel);if(!point)return;const c=viewer.scene.globe.ellipsoid.cartesianToCartographic(point);lastFreehandPixel=screen;drawVertices.push([CesiumMath.toDegrees(c.longitude),CesiumMath.toDegrees(c.latitude)]);paintFreehand()})
function paintFreehand(){if(!viewer)return;freehandPositions=drawVertices.map(p=>Cartesian3.fromDegrees(...p));if(!sketchSource.entities.getById('freehand-preview'))sketchSource.entities.add({id:'freehand-preview',polyline:{positions:new CallbackProperty(()=>freehandPositions,false),width:2,clampToGround:true,material:Color.fromCssColorString('#159ed0')}});viewer.scene.requestRender()}
function finishDrawing(){if(!props.sketch)return false;const collection=drawingCollection(props.sketch,drawVertices);if(!collection)return false;emit('draw-feature',collection);drawVertices=[];return true}
function sketchTap(point:Coordinate){if(!props.sketch)return false;if(props.sketch.kind==='freehand'){freehandQueue.cancel();if(drawVertices.length){if(drawVertices.length<8000)drawVertices.push(point);finishDrawing()}else{drawVertices.push(point);paintFreehand()}return true}drawVertices.push(point);if(props.sketch.kind==='point'||props.sketch.kind==='text')finishDrawing();else{sketchSource.entities.removeAll();for(const p of drawVertices)sketchSource.entities.add({position:Cartesian3.fromDegrees(...p),point:{pixelSize:7,color:Color.WHITE,outlineColor:Color.fromCssColorString('#159ed0'),outlineWidth:2,heightReference:HeightReference.CLAMP_TO_GROUND}});if(drawVertices.length>1)sketchSource.entities.add({polyline:{positions:drawVertices.map(p=>Cartesian3.fromDegrees(...p)),width:2,clampToGround:true,material:Color.fromCssColorString('#159ed0')}});viewer?.scene.requestRender()}return true}
watch(()=>props.sketch,()=>{freehandQueue.cancel();drawVertices=[];lastFreehandPixel=undefined;freehandPositions=[];sketchSource.entities.removeAll();if(viewer){viewer.scene.screenSpaceCameraController.enableInputs=props.sketch?.kind!=='freehand';viewer.scene.requestRender()}})
const canvas = ref<HTMLElement>(), error = ref(''), terrainError = ref(''), tileError = ref(false), count = ref(0)
let viewer: Viewer | undefined, handler: ScreenSpaceEventHandler | undefined, observer: ResizeObserver | undefined
let terrain: ArcGISTiledElevationTerrainProvider | undefined, terrainLoading = false
let tools:ReturnType<typeof mapTools3D>|undefined
let vertices: [number, number][] = [],hover:Coordinate|undefined
const sketchSource=new CustomDataSource('range-sketch')
function pickGround(position:Cartesian2){if(!viewer)return;const ray=viewer.camera.getPickRay(position);return ray?viewer.scene.globe.pick(ray,viewer.scene)??viewer.camera.pickEllipsoid(position,viewer.scene.globe.ellipsoid):undefined}
let sketchPositions:Cartesian3[]=[],sketchHierarchy=new PolygonHierarchy([]),sketchArea=false
function renderSketch(){
 if(!viewer)return
 const ring=props.drawing&&props.drawingShape!=='polygon'&&vertices.length===1&&hover?rangeCoordinates([vertices[0]!,hover],props.drawingShape,48):undefined
 sketchArea=!!ring
 sketchPositions=(props.drawing?(ring??vertices):[]).map(c=>{const pos=Cartesian3.fromDegrees(...c),carto=viewer!.scene.globe.ellipsoid.cartesianToCartographic(pos);return Cartesian3.fromDegrees(...c,(viewer!.scene.globe.getHeight(carto)??0)+3)})
 sketchHierarchy=new PolygonHierarchy(sketchPositions)
 const preview=sketchSource.entities.getById('range-live-preview')
 if(!preview)sketchSource.entities.add({id:'range-live-preview',polygon:{show:new CallbackProperty(()=>sketchArea,false),hierarchy:new CallbackProperty(()=>sketchHierarchy,false),perPositionHeight:true,arcType:ArcType.NONE,material:Color.fromCssColorString('#48BEFE').withAlpha(.15)},polyline:{show:new CallbackProperty(()=>sketchPositions.length>1,false),positions:new CallbackProperty(()=>sketchPositions,false),arcType:ArcType.NONE,width:2,material:Color.fromCssColorString(mapPalette.selection)}})
 for(const entity of [...sketchSource.entities.values])if(entity.id.startsWith('range-vertex-')&&(!props.drawing||Number(entity.id.slice(13))>=vertices.length))sketchSource.entities.remove(entity)
 if(props.drawing)vertices.forEach((p,i)=>{const id='range-vertex-'+i;if(!sketchSource.entities.getById(id))sketchSource.entities.add({id,position:Cartesian3.fromDegrees(...p),point:{pixelSize:8,color:Color.ORANGE,heightReference:HeightReference.CLAMP_TO_GROUND}})})
 viewer.scene.requestRender()
}
const previewQueue=frameQueue<Cartesian2>(position=>{if(!props.drawing||props.drawingShape==='polygon'||vertices.length!==1)return;const p=pickGround(position);if(!p)return;const c=viewer!.scene.globe.ellipsoid.cartesianToCartographic(p);hover=[CesiumMath.toDegrees(c.longitude),CesiumMath.toDegrees(c.latitude)];renderSketch()})
let stopGlass:(()=>void)|undefined
function getPosition(): MapPosition {
  if (!viewer) return props.position
  const camera = viewer.camera.positionCartographic
  const center = viewer.camera.pickEllipsoid(new Cartesian2(viewer.canvas.clientWidth / 2, viewer.canvas.clientHeight / 2), viewer.scene.globe.ellipsoid)
  const p = center ? viewer.scene.globe.ellipsoid.cartesianToCartographic(center) : camera
  return { longitude: CesiumMath.toDegrees(p.longitude), latitude: CesiumMath.toDegrees(p.latitude), zoom: heightToZoom(camera.height, CesiumMath.toDegrees(p.latitude), Math.max(viewer.canvas.clientWidth, viewer.canvas.clientHeight)) }
}
function getExtent(): [number,number,number,number] { const r = viewer?.camera.computeViewRectangle(); return r ? [CesiumMath.toDegrees(r.west),CesiumMath.toDegrees(r.south),CesiumMath.toDegrees(r.east),CesiumMath.toDegrees(r.north)] : [props.position.longitude-.1,props.position.latitude-.1,props.position.longitude+.1,props.position.latitude+.1] }
function emitViewport(){const rect=viewer?.camera.computeViewRectangle();const bounds=rect?normalizeBounds([CesiumMath.toDegrees(rect.west),CesiumMath.toDegrees(rect.south),CesiumMath.toDegrees(rect.east),CesiumMath.toDegrees(rect.north)]):null;emit('viewport',bounds?{bounds,zoom:getPosition().zoom}:null)}
function emitScale() {
  if (!viewer) return
  const x=viewer.canvas.clientWidth/2, y=viewer.canvas.clientHeight/2
  const a=viewer.camera.pickEllipsoid(new Cartesian2(x-50,y),viewer.scene.globe.ellipsoid), b=viewer.camera.pickEllipsoid(new Cartesian2(x+50,y),viewer.scene.globe.ellipsoid)
  if (a && b) emit('scale',scaleDenominator(Cartesian3.distance(a,b)/100))
}
function setPosition(position: MapPosition) {
  if (!viewer) return
  viewer.camera.lookAt(Cartesian3.fromDegrees(position.longitude, position.latitude), new HeadingPitchRange(0, CesiumMath.toRadians(-45), zoomToHeight(position.zoom, position.latitude, Math.max(viewer.canvas.clientWidth, viewer.canvas.clientHeight)) / Math.sin(CesiumMath.toRadians(45))))
  viewer.camera.lookAtTransform(Matrix4.IDENTITY)
}
function setBasemap() {
  if (!viewer) return
  tileError.value = false
  const source = mapSources[props.basemap]
  const provider = new UrlTemplateImageryProvider({ url: source.url, credit: source.credit, maximumLevel: 19 })
  provider.errorEvent.addEventListener(() => { tileError.value = true })
  viewer.imageryLayers.removeAll()
  viewer.imageryLayers.add(new ImageryLayer(provider));void renderRasters()
  viewer.scene.requestRender()
}
async function setTerrain() {
  if (!viewer) return
  if (!props.terrainVisible) { viewer.terrainProvider=new EllipsoidTerrainProvider(); viewer.scene.requestRender(); return }
  if (terrain) {viewer.terrainProvider=terrain;viewer.scene.requestRender();return}
  if (terrainLoading) return
  terrainLoading=true;terrainError.value=''
  try {
    const provider=await ArcGISTiledElevationTerrainProvider.fromUrl('https://elevation3d.arcgis.com/arcgis/rest/services/WorldElevation3D/Terrain3D/ImageServer')
    if(!viewer || viewer.isDestroyed())return
    terrain=provider
    provider.errorEvent.addEventListener(()=>{terrainError.value='地形服务暂不可用，当前仍可浏览三维模型。'})
    if(props.terrainVisible)viewer.terrainProvider=provider
    viewer.scene.requestRender()
  } catch {terrainError.value='地形服务连接失败，可关闭后重新打开地形图层重试。'}
  finally {terrainLoading=false}
}
let rasterVersion=0
const rasterImagery:ImageryLayer[]=[]
async function renderRasters(){
  if(!viewer)return
  const current=viewer,version=++rasterVersion
  for(const image of rasterImagery)if(current.imageryLayers.contains(image))current.imageryLayers.remove(image,true)
  rasterImagery.length=0
  for(const layer of [...props.rasters].reverse()){
    try{const provider=await SingleTileImageryProvider.fromUrl(layer.url,{rectangle:Rectangle.fromDegrees(...layer.bounds)})
    if(version!==rasterVersion||current.isDestroyed())return
    const image=current.imageryLayers.addImageryProvider(provider);image.alpha=.75;rasterImagery.push(image)}catch{terrainError.value='部分栅格预览无法加载，仍可下载原始成果。'}
  }
  if(!current.isDestroyed())current.scene.requestRender()
}
let vectorVersion=0
const vectorSources:GeoJsonDataSource[]=[]
async function renderVectors(){
  if(!viewer)return
  const current=viewer,version=++vectorVersion
  for(const source of vectorSources)current.dataSources.remove(source,true)
  vectorSources.length=0
  for(const layer of [...props.vectors].reverse()){
    let source:GeoJsonDataSource
    try{source=await paintVector3D(current,layer,props.layerOrder.length-props.layerOrder.indexOf(layer.id))}catch{if(version===vectorVersion)error.value='部分矢量图层无法加载，请切回二维检查数据。';continue}
    if(version!==vectorVersion||current.isDestroyed())return
    for(const entity of source.entities.values){if(props.selected.includes(Number(entity.properties?.__geoinfo_feature_id?.getValue()??entity.id))){if(entity.polygon){entity.polygon.material=new ColorMaterialProperty(Color.YELLOW.withAlpha(.65));entity.polygon.height=new ConstantProperty(2);entity.polygon.heightReference=new ConstantProperty(HeightReference.RELATIVE_TO_GROUND);entity.polygon.outlineColor=new ConstantProperty(Color.fromCssColorString('#b88800'))}if(entity.polyline){entity.polyline.material=new ColorMaterialProperty(Color.YELLOW);entity.polyline.width=new ConstantProperty(3)}if(entity.billboard){entity.billboard.show=new ConstantProperty(false);entity.point=new PointGraphics({pixelSize:14,color:Color.YELLOW,outlineColor:Color.fromCssColorString('#b88800'),outlineWidth:2,heightReference:HeightReference.CLAMP_TO_GROUND,})}}}
    await current.dataSources.add(source);if(version!==vectorVersion||current.isDestroyed()){if(!current.isDestroyed())current.dataSources.remove(source,true);return}vectorSources.push(source)
  }
  if(!current.isDestroyed())current.scene.requestRender()
}
function fitExtent(bounds:[number,number,number,number]){if(!viewer)return;const target=viewer.camera.getRectangleCameraCoordinates(Rectangle.fromDegrees(...bounds));if(!target)return;const height=viewer.scene.globe.ellipsoid.cartesianToCartographic(target).height;setPosition({longitude:(bounds[0]+bounds[2])/2,latitude:(bounds[1]+bounds[3])/2,zoom:heightToZoom(Math.max(150,height), (bounds[1]+bounds[3])/2,Math.max(viewer.canvas.clientWidth,viewer.canvas.clientHeight))})}
function renderFeatures() {
  if (!viewer) return
  viewer.entities.removeAll()
  const selected = new Set(props.selected)
  for (const feature of props.features) {
    const isSelected = selected.has(feature.id)
    const style=featureStyle(feature);if(isSelected)style.iconColor='#ffd43b'
    viewer.entities.add({id:`poi-${feature.id}`,name:feature.properties.name,position:Cartesian3.fromDegrees(...feature.geometry.coordinates as [number,number]),billboard:new BillboardGraphics({image:pointIconUrl(style),width:style.iconSize+(isSelected?6:0),height:style.iconSize+(isSelected?6:0),color:Color.WHITE.withAlpha(style.iconOpacity),heightReference:HeightReference.CLAMP_TO_GROUND})})
  }
  if (props.buildingsVisible) for(const b of buildings) viewer.entities.add({id:`building-${b.id}`,name:`武汉模拟建筑 ${-b.id-99}`,polygon:{hierarchy:new PolygonHierarchy(Cartesian3.fromDegreesArray(b.ring.flat())),height:0,extrudedHeight:b.height,heightReference:HeightReference.CLAMP_TO_GROUND,extrudedHeightReference:HeightReference.RELATIVE_TO_GROUND,material:Color.fromCssColorString(selected.has(b.id)?'#FFD43B':layerStyle(props.layerStyles?.[-2]).fill).withAlpha(selected.has(b.id)?.65:layerStyle(props.layerStyles?.[-2]).fillOpacity),outline:true,outlineColor:Color.fromCssColorString(layerStyle(props.layerStyles?.[-2]).stroke).withAlpha(layerStyle(props.layerStyles?.[-2]).strokeOpacity)}})
  if (props.modelVisible) viewer.entities.add({id:'landmark-model',name:'武汉市模拟三维模型',position:Cartesian3.fromDegrees(landmark.lng,landmark.lat),model:{uri:'/models/landmark.gltf',heightReference:HeightReference.CLAMP_TO_GROUND,minimumPixelSize:35,maximumScale:8,color:selected.has(landmark.id)?Color.YELLOW:Color.WHITE}})
  if (props.region) viewer.entities.add({ id: 'query-region', polygon: { hierarchy: new PolygonHierarchy(Cartesian3.fromDegreesArray(props.region.coordinates[0]!.flat())), material: Color.fromCssColorString('#48BEFE').withAlpha(.17), height: 1, outline: true, outlineColor: Color.fromCssColorString(mapPalette.selection) } })
  renderSketch()
  tools?.refreshPopup()
  viewer.scene.requestRender()
}
function fitFeatures(features: POI[]) {
  if (!features.length || !viewer) return
  const lngs = features.map(f => f.geometry.coordinates[0]!), lats = features.map(f => f.geometry.coordinates[1]!)
  const longitude = (Math.min(...lngs) + Math.max(...lngs)) / 2, latitude = (Math.min(...lats) + Math.max(...lats)) / 2
  const span = Math.max(Math.max(...lngs) - Math.min(...lngs), Math.max(...lats) - Math.min(...lats))
  const height = Math.max(3000, span * 180000)
  setPosition({ longitude, latitude, zoom: heightToZoom(height, latitude, Math.max(viewer.canvas.clientWidth, viewer.canvas.clientHeight)) })
}
function fitResults() { fitFeatures(props.features) }
function focusFeature(feature: POI) { setPosition({ longitude: feature.geometry.coordinates[0]!, latitude: feature.geometry.coordinates[1]!, zoom: 15 }) }
function resetView() { fitResults() }
function zoomIn() { if (viewer) viewer.camera.zoomIn(viewer.camera.positionCartographic.height * .5) }
function zoomOut() { if (viewer) viewer.camera.zoomOut(viewer.camera.positionCartographic.height) }
function finish() { if (vertices.length >= (props.drawingShape==='polygon'?3:2) && !props.busy){emit('region',{type:'Polygon',coordinates:[rangeCoordinates(vertices,props.drawingShape)]});vertices=[];hover=undefined;count.value=0;renderFeatures()} }
async function capture(visible=true):Promise<MapSnapshot>{if(!viewer)throw new Error('三维地图尚未就绪');const current=viewer,base=current.imageryLayers.get(0),show=base?.show;try{if(base)base.show=visible;if(!current.scene.globe.tilesLoaded)await new Promise<void>(resolve=>{const done=()=>{if(current.scene.globe.tilesLoaded){clearTimeout(timeout);current.scene.globe.tileLoadProgressEvent.removeEventListener(done);resolve()}};const timeout=setTimeout(()=>{current.scene.globe.tileLoadProgressEvent.removeEventListener(done);resolve()},6000);current.scene.globe.tileLoadProgressEvent.addEventListener(done);current.scene.requestRender()});const image=await new Promise<HTMLCanvasElement>((resolve,reject)=>{const timeout=setTimeout(()=>{remove();reject(new Error('地图截图超时，请重新截取当前视图'))},8000);const remove=current.scene.postRender.addEventListener(()=>{remove();clearTimeout(timeout);try{const photo=document.createElement('canvas');photo.width=current.canvas.width;photo.height=current.canvas.height;photo.getContext('2d')!.drawImage(current.canvas,0,0);resolve(photo)}catch(e){reject(e)}});current.scene.requestRender()});const x=current.canvas.clientWidth/2,y=current.canvas.clientHeight/2,a=pickGround(new Cartesian2(x-50,y)),b=pickGround(new Cartesian2(x+50,y));return {canvas:image,metersPerPixel:(a&&b?Cartesian3.distance(a,b)/100:1)*current.canvas.clientWidth/image.width,mode:'3d',capturedAt:new Date().toISOString()}}finally{if(base)base.show=show!;current.scene.requestRender()}}
function finishSymbol(){const result=tools?.finishSymbol()??false;symbolCount.value=0;return result}
function pointAt(x:number,y:number):Coordinate|undefined{if(!viewer)return;const p=pickGround(new Cartesian2(x*viewer.canvas.clientWidth,y*viewer.canvas.clientHeight));if(!p)return;const c=viewer.scene.globe.ellipsoid.cartesianToCartographic(p);return [CesiumMath.toDegrees(c.longitude),CesiumMath.toDegrees(c.latitude)]}
defineExpose({ pointAt,finishDrawing,finishSymbol,capture, fitExtent, getExtent, getPosition, fitFeatures, fitResults, focusFeature, resetView, zoomIn, zoomOut })
onMounted(() => {
  try {
    viewer = new Viewer(canvas.value!, { baseLayer: false, terrainProvider: new EllipsoidTerrainProvider(), baseLayerPicker: false, geocoder: false, homeButton: false, sceneModePicker: false, navigationHelpButton: false, animation: false, timeline: false, fullscreenButton: false, infoBox: false, selectionIndicator: false, msaaSamples: 1, requestRenderMode: true, maximumRenderTimeChange: Infinity, showRenderLoopErrors: false, skyBox: false, skyAtmosphere: false })
    viewer.screenSpaceEventHandler.removeInputAction(ScreenSpaceEventType.LEFT_DOUBLE_CLICK)
    viewer.resolutionScale = Math.min(1, 1600 / Math.max(canvas.value!.clientWidth, 1))
    viewer.scene.highDynamicRange = false
    viewer.scene.backgroundColor = Color.fromCssColorString('#e8f4fc')
    viewer.scene.globe.preloadAncestors=false;viewer.scene.globe.preloadSiblings=false
    viewer.scene.globe.baseColor = Color.fromCssColorString('#d4e6f0')
    viewer.scene.screenSpaceCameraController.minimumZoomDistance = 150
    viewer.scene.renderError.addEventListener((_scene,problem) => { console.error('三维场景渲染失败：'+String(problem?.stack??problem?.message??problem));error.value = '三维渲染暂不可用，请切回二维地图。' })
    void viewer.dataSources.add(sketchSource)
    tools=mapTools3D(viewer,()=>props,points=>emit('measure',points),(kind,points)=>emit('symbol',kind,points),(id,moving)=>emit('symbol-select',id,moving),(id,point)=>emit('symbol-move',id,point));setBasemap(); stopGlass=bindGlassDrag(viewer.canvas); void setTerrain(); setPosition(props.position); renderFeatures(); void renderVectors(); emitScale();emitViewport()
    viewer.camera.moveEnd.addEventListener(() => { emitScale();emitViewport(); const p = getPosition(); emit('position', p); emit('zoom', p.zoom); emit('point', `${p.longitude.toFixed(5)}°E, ${p.latitude.toFixed(5)}°N`) })
    handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((e: { position: Parameters<Viewer['camera']['pickEllipsoid']>[0] }) => {
      if (!viewer) return
      if(tools?.handleClick(e.position))return
      const point = pickGround(e.position)
      if (!point) return
      const p = viewer.scene.globe.ellipsoid.cartesianToCartographic(point)
      const lng = CesiumMath.toDegrees(p.longitude), lat = CesiumMath.toDegrees(p.latitude)
      emit('point', `${lng.toFixed(5)}°E, ${lat.toFixed(5)}°N`)
      if(tools?.tap([lng,lat])){symbolCount.value=tools.pendingCount;return}
      if(sketchTap([lng,lat]))return
      if(!props.drawing){const entity=viewer.scene.pick(e.position)?.id;if(entity?.position){const position=entity.position.getValue(JulianDate.now());if(position){const c=viewer.scene.globe.ellipsoid.cartesianToCartographic(position);tools?.openFeature(entity,entity.name||String(entity.id),[CesiumMath.toDegrees(c.longitude),CesiumMath.toDegrees(c.latitude)],`WGS84 · ${CesiumMath.toDegrees(c.longitude).toFixed(5)}, ${CesiumMath.toDegrees(c.latitude).toFixed(5)}`);return}}}
      if (props.drawing && !props.busy && vertices.length < 999 && !vertices.some(v => v[0] === lng && v[1] === lat)) { vertices.push([lng, lat]);if(props.drawingShape!=='polygon'&&vertices.length===2){finish();return}; count.value = vertices.length; emit('vertices', count.value); renderFeatures() }
    }, ScreenSpaceEventType.LEFT_CLICK)
    handler.setInputAction((e:{endPosition:Cartesian2})=>{if(props.sketch?.kind==='freehand')freehandQueue.push(Cartesian2.clone(e.endPosition));if(props.drawing&&props.drawingShape!=='polygon'&&vertices.length===1)previewQueue.push(Cartesian2.clone(e.endPosition))},ScreenSpaceEventType.MOUSE_MOVE)
    observer = new ResizeObserver(() => { if (viewer && canvas.value?.clientWidth && canvas.value.clientHeight) { viewer.resolutionScale = Math.min(1, 1600 / Math.max(canvas.value!.clientWidth, 1)); viewer.resize(); viewer.scene.requestRender(); emitScale();emitViewport() } }); observer.observe(canvas.value!)
  } catch (e) { error.value = '无法启动 Cesium 三维视图，请确认浏览器支持 WebGL，或切回二维地图。'; console.error(e) }
})
watch(()=>[props.rasters,props.layerOrder],()=>{void renderRasters()})
watch(()=>[props.vectors,props.selected,props.layerOrder],()=>{void renderVectors()})
watch(() => [props.features, props.selected, props.region,props.buildingsVisible,props.modelVisible,props.layerStyles], renderFeatures)
watch(() => props.basemap, setBasemap)
watch(() => props.terrainVisible, setTerrain)
watch(() => props.drawing, () => { vertices = [];hover=undefined; count.value = 0; emit('vertices', 0); renderFeatures() })
watch(()=>[props.interaction,props.pins,props.symbols,props.measurement,props.models,props.movingSymbol],()=>{tools?.paint();symbolCount.value=tools?.pendingCount??0},{deep:true})
watch(()=>props.drawingShape,()=>{vertices=[];count.value=0;emit('vertices',0)})
onBeforeUnmount(() => { freehandQueue.cancel();previewQueue.cancel();rasterVersion++;vectorVersion++; observer?.disconnect(); handler?.destroy(); stopGlass?.(); tools?.destroy(); if (viewer && !viewer.isDestroyed()) viewer.destroy() })
</script>
<template><div ref="canvas" class="map-canvas cesium-map" aria-label="Cesium 三维地图"></div><div v-if="error || tileError || terrainError" class="tile-warning glass" role="status">{{ error || terrainError || '影像暂不可用，三维点位仍可查看。' }}</div><div v-if="drawing" class="drawing-instruction glass" role="status"><AppIcon name="polygon" :size="17"/><span>{{ drawingShape==='rectangle'?'依次点击矩形的两个对角点':drawingShape==='circle'?'依次点击圆心和半径点':'点击地图添加顶点' }} <b>{{ count }} / {{ drawingShape==='polygon'?999:2 }}</b></span><button v-if="drawingShape==='polygon'" class="primary-button" :disabled="count < (drawingShape==='polygon'?3:2) || busy" @click="finish">完成范围（{{ count }} 点）</button></div></template>
