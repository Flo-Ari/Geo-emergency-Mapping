<script setup lang="ts">
import { onMounted, onBeforeUnmount, watch, ref } from 'vue'
import {frameQueue} from '../frameQueue'
import L from 'leaflet'
import {toCanvas} from 'html-to-image'
import type {MapSnapshot} from '../mapSnapshot'
import type { Feature } from 'geojson'
import type { POI, Region, VectorLayer, RasterLayer } from '../types/spatial'
import { buildings, landmark } from '../demoLayers'
import { closePolygon } from '../geometry'
import AppIcon from './AppIcon.vue'
import {mapTools2D} from '../mapTools2D'
import {rangeCoordinates,type Coordinate,type DrawingShape,type Interaction,type MapSymbol,type Measurement} from '../mapInteractions'
import type {ExternalResource} from '../types/external'
import type {StoredLayer} from '../types/spatial'
import { mapSources, type Basemap, type MapPosition } from '../mapSources'
import { scaleDenominator } from '../scale'
import { bindGlassDrag } from '../mapGlass'
import { normalizeBounds, type MapViewport } from '../viewport'
import { mapPalette } from '../theme'
let demo: L.LayerGroup | undefined
let vectorGroup:L.LayerGroup|undefined
const props = defineProps<{ selectedSymbol?:number;movingSymbol?:number; reportState:import('../resourceFeed').ReportState; interaction:Interaction; pins:ExternalResource[]; symbols:MapSymbol[]; measurement?:Measurement; models:StoredLayer[]; drawingShape:DrawingShape; rasters:RasterLayer[]; vectors:VectorLayer[]; layerOrder:number[]; terrainVisible?: boolean; buildingsVisible: boolean; modelVisible: boolean; features: POI[]; visible: boolean; drawing: boolean; region?: Region; panelOpen: boolean; busy: boolean; basemap: Basemap; selected: number[]; position: MapPosition }>()
const emit = defineEmits<{ 'symbol-select':[number,boolean];'symbol-move':[number,Coordinate]; measure:[Coordinate[]]; symbol:[MapSymbol['kind'],Coordinate[]]; viewport:[MapViewport|null]; region: [Region]; point: [string]; vertices: [number]; zoom: [number]; scale: [number]; position: [MapPosition] }>()
const canvas = ref<HTMLElement>()
const tileError = ref(false)
const count = ref(0),symbolCount=ref(0)
let map: L.Map
let basemap: L.TileLayer
let points: L.LayerGroup
let sketch: L.LayerGroup
let area: L.GeoJSON
let resizeObserver: ResizeObserver
let tools:ReturnType<typeof mapTools2D>|undefined
let previewPolygon:L.Polygon|undefined
const previewQueue=frameQueue<L.LatLng>(latlng=>{if(!props.drawing||props.drawingShape==='polygon'||vertices.length!==1)return;const ring=rangeCoordinates([vertices[0]!,[latlng.lng,latlng.lat]],props.drawingShape,48).map(c=>[c[1],c[0]] as [number,number]);if(previewPolygon)previewPolygon.setLatLngs(ring);else previewPolygon=L.polygon(ring,{color:mapPalette.selection,weight:2,fillOpacity:.15,dashArray:'5 4',className:'range-live-preview',interactive:false}).addTo(sketch)})
let vertices: [number, number][] = []
let hasFitted = false
let stopGlass:(()=>void)|undefined
const markers = new Map<number, L.CircleMarker>()

function padding(): L.FitBoundsOptions {
  return {
    paddingTopLeft: L.point(props.panelOpen ? parseFloat(getComputedStyle(canvas.value!).getPropertyValue('--panel-width')) + 54 : 36, 96),
    paddingBottomRight: L.point(110, 170),
    maxZoom: 14, animate: false,
  }
}
function fitFeatures(features: POI[]) {
  const locations = features.map(f => L.latLng(f.geometry.coordinates[1]!, f.geometry.coordinates[0]!))
  if (locations.length) map.fitBounds(L.latLngBounds(locations), padding())
}
function fitResults() { fitFeatures(props.features) }
function setBasemap() {
  if (basemap) map.removeLayer(basemap)
  tileError.value = false
  const source = mapSources[props.basemap]
  basemap = L.tileLayer(source.url, { crossOrigin:true,maxZoom: 19, keepBuffer:0, updateWhenIdle:true, updateWhenZooming:false, className: props.basemap === 'standard' ? 'context-basemap' : 'satellite-basemap', attribution: source.attribution }).on('tileerror', () => { tileError.value = true }).addTo(map)
}
function pane(id:number){
  const name=`workspace-${id}`;const element=map.getPane(name)??map.createPane(name)
  element.style.zIndex=String(410+props.layerOrder.length-props.layerOrder.indexOf(id));return name
}
function renderVectors(){
  if(!map||!vectorGroup)return
  vectorGroup.clearLayers()
  for(const raster of props.rasters){const b=raster.bounds;L.imageOverlay(raster.url,[[b[1],b[0]],[b[3],b[2]]],{pane:pane(raster.id),opacity:.75}).addTo(vectorGroup)}
  for(const layer of props.vectors){
    const name=pane(layer.id)
    L.geoJSON(layer.collection,{pane:name,style:f=>({color:props.selected.includes(Number(f?.id))?'#b88800':layer.id===-4?'#6b8ab1':'#159ed0',fillColor:props.selected.includes(Number(f?.id))?'#FFD43B':'#48BEFE',fillOpacity:props.selected.includes(Number(f?.id))?.65:.08,weight:layer.id===-4?1:2}),pointToLayer:(f,ll)=>L.circleMarker(ll,{pane:name,radius:7,color:'#fff',fillColor:props.selected.includes(Number(f.id))?'#FFD43B':'#48BEFE',fillOpacity:.9}),onEachFeature:(feature,layer)=>{if(feature.properties?.name){const label=document.createElement('span');label.textContent=String(feature.properties.name);layer.bindTooltip(label)}}}).addTo(vectorGroup)
  }
}
function fitExtent(bounds:[number,number,number,number]){map.fitBounds([[bounds[1],bounds[0]],[bounds[3],bounds[2]]],padding())}
function renderDemoLayers() {
  if(!demo)return
  demo.clearLayers()
  if(props.buildingsVisible)for(const b of buildings)L.polygon(b.ring.map(v=>[v[1]!,v[0]!] as [number,number]),{pane:pane(-2),color:props.selected.includes(b.id)?'#b88800':'#559bbd',fillColor:props.selected.includes(b.id)?'#FFD43B':'#82b8d1',weight:2,fillOpacity:.65}).bindTooltip(`模拟建筑 ${-b.id-99} · ${b.height} m`).addTo(demo)
  if(props.modelVisible)L.marker([landmark.lat,landmark.lng],{pane:pane(-3),icon:L.divIcon({className:'landmark-symbol',html:'<span>◇</span>',iconSize:[28,28],iconAnchor:[14,14]})}).bindTooltip('模拟地标 · 切换三维查看模型').addTo(demo)
}
function renderResults() {
  if (!map) return
  points.clearLayers(); markers.clear()
  if (!props.visible) return
  for (const feature of props.features) {
    const selected = props.selected.includes(feature.id)
    const color = selected ? '#FFD43B' : feature.properties.category === '医院' ? mapPalette.hospital : feature.properties.category === '学校' ? mapPalette.school : mapPalette.other
    const marker = L.circleMarker([feature.geometry.coordinates[1]!, feature.geometry.coordinates[0]!], {
      pane:pane(feature.properties.dataset_id), radius: selected ? 10 : 7, color: selected ? '#b88800' : '#fff', weight: selected ? 3 : 2.5, fillColor: color, fillOpacity: .95,
      className: selected ? 'poi-marker selected-poi' : 'poi-marker',
    })
    const popup = document.createElement('div'); popup.className = 'poi-popup'
    const badge = document.createElement('span'); badge.textContent = feature.properties.category
    const title = document.createElement('strong'); title.textContent = feature.properties.name
    const details = document.createElement('p'); details.textContent = `WGS84 · ${feature.geometry.coordinates.map(n => n.toFixed(5)).join(', ')}`
    // Imported attributes are plain text, never HTML.
    popup.append(badge, title, details)
    marker.bindPopup(popup, { closeButton: true, offset: L.point(0, -6) })
    marker.on('click', () => {
      if (props.drawing) marker.closePopup()
    })
    marker.addTo(points); markers.set(feature.id, marker)
  }
  if (!hasFitted && props.features.length) { fitResults(); hasFitted = true }
}
function clearSketch() { previewQueue.cancel();previewPolygon=undefined; vertices = []; count.value = 0; emit('vertices', 0); sketch?.clearLayers() }
function finish() { if (vertices.length >= (props.drawingShape==='polygon'?3:2) && !props.busy) { emit('region',{type:'Polygon',coordinates:[rangeCoordinates(vertices,props.drawingShape)]}); clearSketch() } }
function resetView() { clearSketch(); map.setView([props.position.latitude, props.position.longitude], props.position.zoom); hasFitted = false; if (props.features.length) { fitResults(); hasFitted = true } }
function focusFeature(feature: POI) {
  if (!props.visible) return
  const marker = markers.get(feature.id)
  if (marker) { map.fitBounds(L.latLngBounds([marker.getLatLng()]), { ...padding(), maxZoom: 15 }); marker.openPopup() }
}
function zoomIn() { map.zoomIn() }
function zoomOut() { map.zoomOut() }
function getExtent(): [number,number,number,number] { const b = map.getBounds(); return [b.getWest(),b.getSouth(),b.getEast(),b.getNorth()] }
function emitViewport(){const bounds=normalizeBounds(getExtent());emit('viewport',bounds?{bounds,zoom:map.getZoom()}:null)}
function emitScale() { const center = map.getCenter(), y = map.getSize().y / 2; const a = map.containerPointToLatLng([0,y]), b = map.containerPointToLatLng([100,y]); emit('scale',scaleDenominator(map.distance(a,b)/100)) }
function getPosition() { const center = map.getCenter(); return { longitude: center.lng, latitude: center.lat, zoom: map.getZoom() } }
async function capture(visible=true):Promise<MapSnapshot>{const previous=basemap.options.opacity??1;try{basemap.setOpacity(visible?previous:0);if(basemap.isLoading())await new Promise<void>(resolve=>{const done=()=>{clearTimeout(timeout);basemap.off('load',done);resolve()};const timeout=setTimeout(done,6000);basemap.once('load',done)});await new Promise<void>(r=>requestAnimationFrame(()=>r()));const image=await toCanvas(canvas.value!,{pixelRatio:1,skipFonts:true,backgroundColor:'#eef4f6',filter:node=>!(node instanceof HTMLElement&&node.classList.contains('leaflet-control-zoom'))});const y=map.getSize().y/2;return {canvas:image,metersPerPixel:map.distance(map.containerPointToLatLng([0,y]),map.containerPointToLatLng([100,y]))/100,mode:'2d',capturedAt:new Date().toISOString()}}finally{basemap.setOpacity(previous)}}
function finishSymbol(){const result=tools?.finishSymbol()??false;symbolCount.value=0;return result}
defineExpose({ finishSymbol,capture, fitExtent, getExtent, getPosition, fitFeatures, fitResults, resetView, focusFeature, zoomIn, zoomOut })

onMounted(() => {
  map = L.map(canvas.value!, { zoomControl: false, doubleClickZoom: false }).setView([props.position.latitude, props.position.longitude], props.position.zoom)
  map.attributionControl.setPrefix(false)
  L.control.scale({ imperial: false, position: 'bottomright' }).addTo(map)
  setBasemap()
  vectorGroup=L.layerGroup().addTo(map);renderVectors()
  demo = L.layerGroup().addTo(map); renderDemoLayers(); points = L.layerGroup().addTo(map); sketch = L.layerGroup().addTo(map); area = L.geoJSON().addTo(map)
  tools=mapTools2D(map,()=>props,points=>emit('measure',points),(kind,points)=>emit('symbol',kind,points),(id,moving)=>emit('symbol-select',id,moving),(id,point)=>emit('symbol-move',id,point))
  stopGlass=bindGlassDrag(map.getContainer())
  map.on('zoomend', () => { emit('zoom', map.getZoom()); emitScale() })
  map.on('moveend', () => { emitScale(); emitViewport(); const center = map.getCenter(); emit('point', `${center.lng.toFixed(5)}°E, ${center.lat.toFixed(5)}°N`); emit('position', getPosition()) })
  map.on('click', (event: L.LeafletMouseEvent) => {
    emit('point', `${event.latlng.lng.toFixed(5)}°E, ${event.latlng.lat.toFixed(5)}°N`)
    if(tools?.tap([event.latlng.lng,event.latlng.lat])){symbolCount.value=tools.pendingCount;return}
    if (!props.drawing || props.busy) return
    const position: [number, number] = [event.latlng.lng, event.latlng.lat]
    if (vertices.some(([lng, lat]) => lng === position[0] && lat === position[1])) return
    if (vertices.length >= 999) return
    vertices.push(position);if(props.drawingShape!=='polygon'&&vertices.length===2){finish();return}; count.value = vertices.length; emit('vertices', count.value)
    sketch.clearLayers()
    L.polyline(vertices.map(([lng, lat]) => [lat, lng]), { color: mapPalette.selection, weight: 2, dashArray: '5 6' }).addTo(sketch)
    vertices.forEach(([lng, lat]) => L.circleMarker([lat, lng], { radius: 4, color: '#fff', weight: 2, fillColor: mapPalette.selection, fillOpacity: 1 }).addTo(sketch))
  })
  map.on('mousemove',(event:L.LeafletMouseEvent)=>{if(props.drawing&&props.drawingShape!=='polygon'&&vertices.length===1)previewQueue.push(event.latlng)})
  emitScale(); emitViewport(); hasFitted = true; renderResults(); if (props.region) area.addData({ type: 'Feature', geometry: props.region, properties: {} } as Feature).setStyle({ color: mapPalette.selection, weight: 2, fillOpacity: .12, dashArray: '5 5' }); emit('zoom', map.getZoom())
  resizeObserver = new ResizeObserver(() => { if (!canvas.value?.clientWidth || !canvas.value.clientHeight) return; map.invalidateSize(); emitScale(); emitViewport() })
  resizeObserver.observe(canvas.value!)
})
watch(()=>[props.rasters,props.vectors,props.selected,props.layerOrder],()=>{renderVectors();renderDemoLayers();renderResults()})
watch(() => [props.features, props.visible, props.selected], renderResults)
watch(()=>[props.buildingsVisible,props.modelVisible,props.selected],renderDemoLayers)
watch(() => props.basemap, () => { if (map) setBasemap() })
watch(() => props.drawing, value => { clearSketch(); if (map) { if (value) map.closePopup(); map.getContainer().classList.toggle('drawing-map', value) } })
watch(() => props.region, value => { area.clearLayers(); if (value) area.addData({ type: 'Feature', geometry: value, properties: {} } as Feature).setStyle({ color: mapPalette.selection, weight: 2, fillOpacity: .12, dashArray: '5 5' }) })
watch(()=>[props.interaction,props.pins,props.symbols,props.measurement,props.models,props.selectedSymbol,props.movingSymbol],()=>{tools?.paint();symbolCount.value=tools?.pendingCount??0},{deep:true})
watch(()=>props.drawingShape,()=>{vertices=[];count.value=0;emit('vertices',0)})
onBeforeUnmount(() => { previewQueue.cancel();resizeObserver?.disconnect(); stopGlass?.(); tools?.destroy(); map?.remove() })
</script>
<template>
  <div ref="canvas" class="map-canvas" aria-label="交互地图"></div>
  <div v-if="drawing" class="drawing-instruction glass" role="status"><AppIcon name="polygon" :size="17"/><span>{{ drawingShape==='rectangle'?'依次点击矩形的两个对角点':drawingShape==='circle'?'依次点击圆心和半径点':'点击地图添加顶点' }} <b>{{ count }} / {{ drawingShape==='polygon'?999:2 }}</b></span><button v-if="drawingShape==='polygon'" class="primary-button" :disabled="count < (drawingShape==='polygon'?3:2) || busy" @click="finish">完成范围（{{ count }} 点）<AppIcon name="check" :size="14"/></button></div>
  <div v-if="interaction.mode==='symbol'&&interaction.symbol==='danger'" class="drawing-instruction glass"><span>点击危险区域顶点 · {{ symbolCount }} 点</span><button class="primary-button" :disabled="symbolCount<3" @click="tools?.finishSymbol();symbolCount=0">完成危险区域</button></div>
  <div v-if="tileError" class="tile-warning glass" role="status"><AppIcon name="info" :size="15"/>底图暂不可用，点位查询仍可正常执行。</div>
</template>
