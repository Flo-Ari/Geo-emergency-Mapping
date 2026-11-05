<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Cartesian2, Cartesian3, Color, ColorMaterialProperty, ConstantProperty, GeoJsonDataSource, Rectangle, SingleTileImageryProvider, HeadingPitchRange, Matrix4, HeightReference, ArcGISTiledElevationTerrainProvider, EllipsoidTerrainProvider, ImageryLayer, Math as CesiumMath, PolygonHierarchy, PointGraphics, ScreenSpaceEventHandler, ScreenSpaceEventType, UrlTemplateImageryProvider, Viewer } from 'cesium'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import type { POI, Region, VectorLayer, RasterLayer } from '../types/spatial'
import { mapSources, heightToZoom, zoomToHeight, type Basemap, type MapPosition } from '../mapSources'
import { scaleDenominator } from '../scale'
import { normalizeBounds, type MapViewport } from '../viewport'
import { mapPalette } from '../theme'
import { buildings, landmark } from '../demoLayers'
import { closePolygon } from '../geometry'
import AppIcon from './AppIcon.vue'
import { bindGlassDrag } from '../mapGlass'
const props = defineProps<{ rasters:RasterLayer[]; vectors:VectorLayer[]; layerOrder:number[]; terrainVisible: boolean; buildingsVisible: boolean; modelVisible: boolean; features: POI[]; selected: number[]; basemap: Basemap; position: MapPosition; region?: Region; drawing: boolean; busy: boolean; visible?: boolean; panelOpen?: boolean }>()
const emit = defineEmits<{ viewport:[MapViewport|null]; point: [string]; zoom: [number]; scale: [number]; position: [MapPosition]; vertices: [number]; region: [Region] }>()
const canvas = ref<HTMLElement>(), error = ref(''), terrainError = ref(''), tileError = ref(false), count = ref(0)
let viewer: Viewer | undefined, handler: ScreenSpaceEventHandler | undefined, observer: ResizeObserver | undefined
let terrain: ArcGISTiledElevationTerrainProvider | undefined, terrainLoading = false
let vertices: [number, number][] = []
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
  viewer.camera.lookAt(Cartesian3.fromDegrees(position.longitude, position.latitude), new HeadingPitchRange(0, CesiumMath.toRadians(-55), zoomToHeight(position.zoom, position.latitude, Math.max(viewer.canvas.clientWidth, viewer.canvas.clientHeight)) / Math.sin(CesiumMath.toRadians(55))))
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
    try{source=await GeoJsonDataSource.load({...layer.collection,features:layer.collection.features.map(f=>({...f,id:String(f.id),properties:{...f.properties,__geoinfo_feature_id:f.id}}))},{clampToGround:true,stroke:Color.fromCssColorString(layer.id===-4?'#6b8ab1':'#159ed0'),strokeWidth:2,fill:Color.fromCssColorString('#48BEFE').withAlpha(.10),markerColor:Color.fromCssColorString('#48BEFE')})}catch{if(version===vectorVersion)error.value='部分矢量图层无法加载，请切回二维检查数据。';continue}
    if(version!==vectorVersion||current.isDestroyed())return
    for(const entity of source.entities.values){if(props.selected.includes(Number(entity.properties?.__geoinfo_feature_id?.getValue()??entity.id))){if(entity.polygon){entity.polygon.material=new ColorMaterialProperty(Color.YELLOW.withAlpha(.65));entity.polygon.height=new ConstantProperty(2);entity.polygon.heightReference=new ConstantProperty(HeightReference.RELATIVE_TO_GROUND);entity.polygon.outlineColor=new ConstantProperty(Color.fromCssColorString('#b88800'))}if(entity.polyline){entity.polyline.material=new ColorMaterialProperty(Color.YELLOW);entity.polyline.width=new ConstantProperty(3)}if(entity.billboard){entity.billboard.show=new ConstantProperty(false);entity.point=new PointGraphics({pixelSize:14,color:Color.YELLOW,outlineColor:Color.fromCssColorString('#b88800'),outlineWidth:2,heightReference:HeightReference.CLAMP_TO_GROUND,disableDepthTestDistance:Infinity})}}}
    await current.dataSources.add(source);vectorSources.push(source)
  }
  if(!current.isDestroyed())current.scene.requestRender()
}
function fitExtent(bounds:[number,number,number,number]){viewer?.camera.setView({destination:Rectangle.fromDegrees(...bounds)})}
function renderFeatures() {
  if (!viewer) return
  viewer.entities.removeAll()
  const selected = new Set(props.selected)
  for (const feature of props.features) {
    const isSelected = selected.has(feature.id)
    const color = isSelected ? '#FFD43B' : feature.properties.category === '医院' ? mapPalette.hospital : feature.properties.category === '学校' ? mapPalette.school : mapPalette.other
    viewer.entities.add({ id: `poi-${feature.id}`, name: feature.properties.name, position: Cartesian3.fromDegrees(feature.geometry.coordinates[0]!, feature.geometry.coordinates[1]!, 5), point: { pixelSize: isSelected ? 19 : 12, color: Color.fromCssColorString(color), outlineColor: Color.fromCssColorString(isSelected ? '#b88800' : '#ffffff'), outlineWidth: isSelected ? 3 : 2, disableDepthTestDistance: Number.POSITIVE_INFINITY } })
  }
  if (props.buildingsVisible) for(const b of buildings) viewer.entities.add({id:`building-${b.id}`,name:`武汉模拟建筑 ${-b.id-99}`,polygon:{hierarchy:new PolygonHierarchy(Cartesian3.fromDegreesArray(b.ring.flat())),height:0,extrudedHeight:b.height,heightReference:HeightReference.CLAMP_TO_GROUND,extrudedHeightReference:HeightReference.RELATIVE_TO_GROUND,material:Color.fromCssColorString(selected.has(b.id)?'#FFD43B':'#82b8d1').withAlpha(.9),outline:true,outlineColor:Color.fromCssColorString('#e8f8ff')}})
  if (props.modelVisible) viewer.entities.add({id:'landmark-model',name:'模拟地标三维模型',position:Cartesian3.fromDegrees(landmark.lng,landmark.lat),model:{uri:'/models/landmark.gltf',heightReference:HeightReference.CLAMP_TO_GROUND,minimumPixelSize:35,maximumScale:8,color:selected.has(landmark.id)?Color.YELLOW:Color.WHITE}})
  if (props.region) viewer.entities.add({ id: 'query-region', polygon: { hierarchy: new PolygonHierarchy(Cartesian3.fromDegreesArray(props.region.coordinates[0]!.flat())), material: Color.fromCssColorString('#48BEFE').withAlpha(.17), height: 1, outline: true, outlineColor: Color.fromCssColorString(mapPalette.selection) } })
  if (vertices.length) {
    const positions = vertices.map(([lng, lat]) => Cartesian3.fromDegrees(lng, lat, 8))
    if (positions.length > 1) viewer.entities.add({ id: 'query-sketch', polyline: { positions, width: 3, material: Color.fromCssColorString(mapPalette.selection) } })
    for (let i = 0; i < positions.length; i++) viewer.entities.add({ id: `vertex-${i}`, position: positions[i], point: { pixelSize: 8, color: Color.fromCssColorString(mapPalette.selection), outlineColor: Color.WHITE, outlineWidth: 2, disableDepthTestDistance: Infinity } })
  }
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
function finish() { if (vertices.length >= 3 && !props.busy) emit('region', closePolygon(vertices)) }
defineExpose({ fitExtent, getExtent, getPosition, fitFeatures, fitResults, focusFeature, resetView, zoomIn, zoomOut })
onMounted(() => {
  try {
    viewer = new Viewer(canvas.value!, { baseLayer: false, terrainProvider: new EllipsoidTerrainProvider(), baseLayerPicker: false, geocoder: false, homeButton: false, sceneModePicker: false, navigationHelpButton: false, animation: false, timeline: false, fullscreenButton: false, infoBox: false, selectionIndicator: false, msaaSamples: 1, requestRenderMode: true, maximumRenderTimeChange: Infinity, showRenderLoopErrors: false, skyBox: false, skyAtmosphere: false })
    viewer.resolutionScale = Math.min(1, 1600 / Math.max(canvas.value!.clientWidth, 1))
    viewer.scene.highDynamicRange = false
    viewer.scene.backgroundColor = Color.fromCssColorString('#e8f4fc')
    viewer.scene.globe.preloadAncestors=false;viewer.scene.globe.preloadSiblings=false
    viewer.scene.globe.baseColor = Color.fromCssColorString('#d4e6f0')
    viewer.scene.screenSpaceCameraController.minimumZoomDistance = 150
    viewer.scene.renderError.addEventListener(() => { error.value = '三维渲染暂不可用，请切回二维地图。' })
    setBasemap(); stopGlass=bindGlassDrag(viewer.canvas); void setTerrain(); setPosition(props.position); renderFeatures(); void renderVectors(); emitScale();emitViewport()
    viewer.camera.moveEnd.addEventListener(() => { emitScale();emitViewport(); const p = getPosition(); emit('position', p); emit('zoom', p.zoom); emit('point', `${p.longitude.toFixed(5)}°E, ${p.latitude.toFixed(5)}°N`) })
    handler = new ScreenSpaceEventHandler(viewer.scene.canvas)
    handler.setInputAction((e: { position: Parameters<Viewer['camera']['pickEllipsoid']>[0] }) => {
      if (!viewer) return
      const point = viewer.camera.pickEllipsoid(e.position, viewer.scene.globe.ellipsoid)
      if (!point) return
      const p = viewer.scene.globe.ellipsoid.cartesianToCartographic(point)
      const lng = CesiumMath.toDegrees(p.longitude), lat = CesiumMath.toDegrees(p.latitude)
      emit('point', `${lng.toFixed(5)}°E, ${lat.toFixed(5)}°N`)
      if (props.drawing && !props.busy && vertices.length < 999 && !vertices.some(v => v[0] === lng && v[1] === lat)) { vertices.push([lng, lat]); count.value = vertices.length; emit('vertices', count.value); renderFeatures() }
    }, ScreenSpaceEventType.LEFT_CLICK)
    observer = new ResizeObserver(() => { if (viewer && canvas.value?.clientWidth && canvas.value.clientHeight) { viewer.resolutionScale = Math.min(1, 1600 / Math.max(canvas.value!.clientWidth, 1)); viewer.resize(); viewer.scene.requestRender(); emitScale();emitViewport() } }); observer.observe(canvas.value!)
  } catch (e) { error.value = '无法启动 Cesium 三维视图，请确认浏览器支持 WebGL，或切回二维地图。'; console.error(e) }
})
watch(()=>[props.rasters,props.layerOrder],()=>{void renderRasters()})
watch(()=>[props.vectors,props.selected,props.layerOrder],()=>{void renderVectors()})
watch(() => [props.features, props.selected, props.region,props.buildingsVisible,props.modelVisible], renderFeatures)
watch(() => props.basemap, setBasemap)
watch(() => props.terrainVisible, setTerrain)
watch(() => props.drawing, () => { vertices = []; count.value = 0; emit('vertices', 0); renderFeatures() })
onBeforeUnmount(() => { rasterVersion++;vectorVersion++; observer?.disconnect(); handler?.destroy(); stopGlass?.(); if (viewer && !viewer.isDestroyed()) viewer.destroy() })
</script>
<template><div ref="canvas" class="map-canvas cesium-map" aria-label="Cesium 三维地图"></div><div v-if="error || tileError || terrainError" class="tile-warning glass" role="status">{{ error || terrainError || '影像暂不可用，三维点位仍可查看。' }}</div><div v-if="drawing" class="drawing-instruction glass" role="status"><AppIcon name="polygon" :size="17"/><span>点击地图添加顶点 <b>{{ count }} / 999</b></span><button class="primary-button" :disabled="count < 3 || busy" @click="finish">完成范围（{{ count }} 点）</button></div></template>
