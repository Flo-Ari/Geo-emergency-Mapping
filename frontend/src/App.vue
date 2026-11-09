<script setup lang="ts">
import {reportSelection} from './resourceFeed'
import {locateDevice} from './geolocation'
import SymbolEditor from './components/SymbolEditor.vue'
import {moveMapSymbol} from './symbolEditing'
import type {MapSnapshot} from './mapSnapshot'
import { computed, shallowRef, defineAsyncComponent, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { panField as vPanField } from './directives/panField'
import AppIcon from './components/AppIcon.vue'
import MapView from './components/MapView.vue'
import MapToolsPanel from './components/MapToolsPanel.vue'
import type {ExternalResource} from './types/external'
import {rulerStepForScale,formatMeasure,type Interaction,type DrawingShape,type Coordinate,type MapSymbol,type SymbolKind,type Measurement} from './mapInteractions'
import WorkbenchPanel from './components/WorkbenchPanel.vue'
import AttributeTable from './components/AttributeTable.vue'
import { useMapLayers } from './composables/useMapLayers'
import type { Basemap, MapPosition } from './mapSources'
import ThematicDialog from './components/ThematicDialog.vue'
import AgentProfile from './components/AgentProfile.vue'
import { api, errorMessage } from './api/client'
import type { ChatAttachment } from './attachments'
import { useTaskMessages } from './composables/useTaskMessages'
import type { Bounds } from './thematic'
import { bboxText, inViewport } from './viewport'
import { demoAttributes } from './demoLayers'
import type { ModelStatus, FetchRange } from './types/fetch'
import ImportDialog from './components/ImportDialog.vue'
import { useChatSessions } from './composables/useChatSessions'
import { useWorkbench } from './composables/useWorkbench'
import type { POI } from './types/spatial'
import type { ChatMessage, PanelView } from './types/workspace'
const { state, page, totalPages, query, refresh, reset, selectRegion } = useWorkbench()
const Map3D = defineAsyncComponent({ loader: () => import('./components/Map3D.vue'), loadingComponent: () => h('div', { class: 'map-loading', role: 'status' }, '正在加载 Cesium 三维地图…'), errorComponent: () => h('div', { class: 'map-loading', role: 'alert' }, '三维地图加载失败，请切回二维重试。') })
interface MapController { capture(visible:boolean):Promise<MapSnapshot>;finishSymbol():boolean; getExtent(): Bounds; getPosition(): MapPosition; fitFeatures(features: POI[]): void; fitExtent(bounds:Bounds):void; fitResults(): void; focusFeature(feature: POI): void; resetView(): void; zoomIn(): void; zoomOut(): void }
const taskMessages=useTaskMessages(), taskIndex=ref(0)

const currentTask=ref(taskMessages.entries.value.at(-1))
function cycleTask() { const entries=taskMessages.entries.value;if(entries.length){taskIndex.value=(taskIndex.value+1)%entries.length;currentTask.value=entries[taskIndex.value]} }
const mapView = ref<MapController>()
const layers = useMapLayers(state)
const layerOrder=computed(()=>layers.layers.value.map(l=>l.id))
const selectedSymbol=ref<number>(),movingSymbol=ref<number>()
const editingSymbol=computed(()=>symbols.value.find(s=>s.id===selectedSymbol.value))
function selectSymbol(id:number,moving=false){auxOpen.value=undefined;selectedSymbol.value=id;movingSymbol.value=moving?id:undefined;if(interaction.value.mode)interaction.value={...interaction.value,mode:null};state.drawing=false}
function commitSymbol(id:number,point:Coordinate){symbols.value=symbols.value.map(s=>s.id===id?moveMapSymbol(s,point):s);movingSymbol.value=undefined}
function editSymbol(patch:Partial<MapSymbol>){symbols.value=symbols.value.map(s=>s.id===selectedSymbol.value?{...s,...patch}:s)}
function finishSymbols(){mapView.value?.finishSymbol();interaction.value={...interaction.value,mode:null};state.drawing=false}
const reportState=reportSelection()
const mode = ref<'2d' | '3d'>('3d')
const auxOpen=ref<'draw'|'measure'|'symbols'>(),drawingShape=ref<DrawingShape>('polygon')
const interaction=ref<Interaction>({mode:null,unit:'m',rulerStep:100,symbol:'arrow'}),measurement=ref<Measurement>(),symbols=ref<MapSymbol[]>([]),pins=ref<ExternalResource[]>([]),resourceRevision=ref(0),measurementError=ref('')
const savedRangeLayer=ref<number>()
watch(()=>layers.layers.value.map(l=>l.id),ids=>{if(savedRangeLayer.value!==undefined&&!ids.includes(savedRangeLayer.value)){state.region=undefined;savedRangeLayer.value=undefined}})
function chooseSymbol(kind:SymbolKind){selectedSymbol.value=undefined;movingSymbol.value=undefined;interaction.value={...interaction.value,mode:'symbol',symbol:kind};state.drawing=false}
function toggleSymbols(){selectedSymbol.value=undefined;movingSymbol.value=undefined;if(auxOpen.value==='symbols'){auxOpen.value=undefined;interaction.value={...interaction.value,mode:null}}else{auxOpen.value='symbols';state.drawing=false}}
function closeMapTools(){auxOpen.value=undefined;interaction.value={...interaction.value,mode:null};state.drawing=false}
let externalTimer:ReturnType<typeof setInterval>|undefined,latestResourceId=0
function chooseDraw(shape:DrawingShape){selectedSymbol.value=undefined;movingSymbol.value=undefined;interaction.value={...interaction.value,mode:null};drawingShape.value=shape;rangeConsumer.value='query';showView('range');state.drawing=false;requestAnimationFrame(()=>state.drawing=true);auxOpen.value=undefined}
function chooseMeasure(kind:'distance'|'area'|'ruler'){selectedSymbol.value=undefined;movingSymbol.value=undefined;measurementError.value='';measurement.value=undefined;state.drawing=false;interaction.value={...interaction.value,mode:kind,unit:kind==='area'?'km2':'m'};if(kind==='ruler')interaction.value.rulerStep=rulerStepForScale(scale.value??100000);if(kind==='area'){rangeConsumer.value='measure';drawingShape.value='polygon';state.drawing=true}}
async function measureDistance(points:Coordinate[]){try{const result=await api.measure('distance',points);measurement.value={kind:'distance',coordinates:points,value:result.meters!,method:result.method};measurementError.value=''}catch(e){measurementError.value=errorMessage(e)}}
function addSymbol(kind:SymbolKind,coordinates:Coordinate[]){symbols.value=[...symbols.value,{id:Date.now(),kind,coordinates}].slice(-100)}
function openResource(item:ExternalResource){if(item.layer_id&&item.resource_type!=='text'){layers.activeGroup.value='third_party';void fitLayer(-item.layer_id-10000);return};pins.value=[...pins.value.filter(r=>r.id!==item.id),{...item}].slice(-100);mapView.value?.fitExtent([item.location.longitude-.015,item.location.latitude-.01,item.location.longitude+.015,item.location.latitude+.01])}
async function pollExternal(){try{const result=await api.externalResources();const latest=result.items[0]?.id??0;if(latest!==latestResourceId){latestResourceId=latest;resourceRevision.value++;await layers.reload()}}catch{/* A failed poll never clears the existing map. */}}

const isLayerVisible=(id:number)=>layers.layers.value.some(l=>l.id===id&&l.visible)&&(id!==-2&&id!==-3||!!layers.viewport.value&&demoAttributes(id).some(f=>inViewport(f.geometry.coordinates,layers.viewport.value!.bounds)))
const basemap = ref<Basemap>('standard')
const basemapOpen = ref(false)
const position = ref<MapPosition>({ longitude: 114.30, latitude: 30.58, zoom: 12 })
const tableId = ref<number>()
const tableLayer = computed(() => layers.layers.value.find(l => l.id === tableId.value))
const tableFeatures = computed(() => tableId.value === undefined ? [] : layers.attributes(tableId.value))
const tableSelection = computed(() => { const ids = new Set(tableFeatures.value.map(f => f.id)); return layers.selected.value.filter(id => ids.has(id)) })
function switchMode() {movingSymbol.value=undefined; position.value = mapView.value?.getPosition() ?? position.value; state.drawing = false; interaction.value={...interaction.value,mode:null}; mode.value = mode.value === '2d' ? '3d' : '2d' }
async function fitLayer(id:number){
  const bounds=await layers.bounds(id);if(!bounds)return
  layers.layerMode.value=true;layers.setVisible(id,true)
  const view:Bounds=[bounds[0]===bounds[2]?bounds[0]-.0001:bounds[0],bounds[1]===bounds[3]?bounds[1]-.0001:bounds[1],bounds[0]===bounds[2]?bounds[2]+.0001:bounds[2],bounds[1]===bounds[3]?bounds[3]+.0001:bounds[3]]
  mapView.value?.fitExtent(view)
}
async function openAttributes(id: number) { tableId.value = id; layers.layerMode.value = true; layers.setVisible(id, true); await layers.load(id) }
function selectAttributes(ids: number[]) { if (tableId.value !== undefined) { layers.layerMode.value = true; layers.setVisible(tableId.value, true); layers.selectForLayer(tableId.value, ids) } }
async function queryPage(page: number) { layers.layerMode.value = false; await query(page) }
const panelOpen = ref(true),uiHidden=ref(false),fullscreen=ref(false)
function syncFullscreen(){const previous=fullscreen.value;fullscreen.value=Boolean(document.fullscreenElement);if(previous&&!fullscreen.value)uiHidden.value=false}
async function toggleFullscreen(){
 try{if(document.fullscreenElement)await document.exitFullscreen();else if(document.documentElement.requestFullscreen)await document.documentElement.requestFullscreen();else throw new Error('unsupported')}
 catch{notification.value='浏览器未允许网页全屏，可按 F11 进入全屏。';clearTimeout(notificationTimer);notificationTimer=setTimeout(()=>notification.value='',5000)}
}
function hideUI(){state.drawing=false;interaction.value={...interaction.value,mode:null};auxOpen.value=undefined;basemapOpen.value=false;helpOpen.value=false;uiHidden.value=true}
function restoreUI(event:KeyboardEvent){if(event.key==='Escape'){uiHidden.value=false;movingSymbol.value=undefined;state.drawing=false;interaction.value={...interaction.value,mode:null};auxOpen.value=undefined}}
const activeView = ref<PanelView>('files'),feedTab=ref<'live'|'news'>('live')
const sessions = useChatSessions()
const importOpen = ref(false)
const helpOpen = ref(false)
const thematicOpen = ref(false)
const exportBounds = ref<Bounds>([114.2,30.5,114.4,30.7])
const scale = ref<number>()
const fetchRange=ref<FetchRange>()
const rangeConsumer = ref<'query'|'fetch'|'measure'>('query')
const agentBusy = ref(false)
const modelStatus = ref<ModelStatus>({configured:false,base_url:'',model:'',protocol:'chat',send_reasoning:false})
const locked = ref(sessionStorage.getItem('geoinfoagent.logged-out') === '1')
const mapSnapshot=shallowRef<MapSnapshot>(),captureBusy=ref(false),captureError=ref('');let captureVersion=0,captureQueue=Promise.resolve()
function captureMap(visible=true){const version=++captureVersion;captureBusy.value=true;captureError.value='';captureQueue=captureQueue.then(async()=>{if(version!==captureVersion)return;try{const image=await mapView.value?.capture(visible);if(!image)throw new Error('地图尚未就绪');if(version===captureVersion)mapSnapshot.value=image}catch(e){if(version===captureVersion)captureError.value=errorMessage(e)}finally{if(version===captureVersion)captureBusy.value=false}});return captureQueue}

function openThematic() { exportBounds.value=mapView.value?.getExtent()??[114.2,30.5,114.4,30.7];mapSnapshot.value=undefined;thematicOpen.value=true;void captureMap() }
function startFetchRange() { if(state.busy||agentBusy.value)return;rangeConsumer.value='fetch';interaction.value={...interaction.value,mode:null};drawingShape.value='polygon';showView('fetch');state.drawing=!state.drawing }
function loggedOut() { uiHidden.value=false;locked.value=true;sessionStorage.setItem('geoinfoagent.logged-out','1');importOpen.value=false;thematicOpen.value=false }
function enterWorkspace() { locked.value=false;sessionStorage.removeItem('geoinfoagent.logged-out') }
const locating=ref(false)
async function locateMe(){locating.value=true;try{const p=await locateDevice(navigator.geolocation);position.value={longitude:p.longitude,latitude:p.latitude,zoom:16};mapView.value?.fitExtent([p.longitude-.003,p.latitude-.003,p.longitude+.003,p.latitude+.003]);notification.value='已定位至当前设备位置'}catch(e){notification.value=errorMessage(e)}finally{locating.value=false;clearTimeout(notificationTimer);notificationTimer=setTimeout(()=>notification.value='',6000)}}

const vertices = ref(0)
const zoom = ref(12)
const coordinate = ref('114.30000°E, 30.58000°N')
const notification = ref('')
let notificationTimer: ReturnType<typeof setTimeout> | undefined
function message(role: ChatMessage['role'], text: string, attachments?:string[]) {
  sessions.append(role, text,attachments)
}
watch(() => state.summary?.notificationId, (id,previous) => {
  if (!id || id===previous || !state.summary) return
  message('assistant', `${state.summary.kind}完成：匹配 ${state.result.total} 个点位，本页显示 ${state.result.features.length} 个。`)
})
watch(() => state.error, error => { if (error) message('assistant', `查询未完成：${error}`) })
function showView(view: PanelView) { activeView.value = view; panelOpen.value = true }
function toggleDraw() {
  if (state.busy) return
  interaction.value={...interaction.value,mode:null};drawingShape.value='polygon'
  rangeConsumer.value = 'query'
  showView('range')
  state.drawing = !state.drawing
}
async function searchName(text: string, attachments: ChatAttachment[]=[]) {
  if (state.busy || agentBusy.value) return
  if(!state.viewport){message('assistant','请先将地图移动到可查看的区域。');return}
  if(!attachments.length){
    agentBusy.value=true
    try{const item=await api.interpretLive(text,bboxText(state.viewport));if(item){message('user',text);message('assistant','已识别并记录为'+({damage:'灾损',rescue:'救援',command:'行动指令'}[item.category])+'实况，位置：'+item.location.name+'（'+item.location.precision+'）。');resourceRevision.value++;feedTab.value='live';showView('live');openResource(item);return}}
    catch(e){message('assistant','实况识别未完成：'+errorMessage(e));return}finally{agentBusy.value=false}
  }
  if(!modelStatus.value.configured&&/新闻|资讯/.test(text)&&/查询|查看|最新|有哪些|周边|附近/.test(text)){
    message('user',text);feedTab.value='news';showView('live');message('assistant','已打开当前视图位置的地理新闻，内容从新闻源获取并每分钟更新。');return
  }
  if(modelStatus.value.configured){
    const history=sessions.current.value.messages.slice(-16).map(m=>({role:m.role,content:m.text.slice(0,6000)}))
    message('user',text,attachments.map(a=>a.name));agentBusy.value=true;taskMessages.publish('智能体任务：正在分析需求…','agent')
    try{const reply=await api.chat({text,history,bbox:bboxText(state.viewport),geometry:state.region??null,effort:sessions.current.value.effort,attachments});if(reply.result){layers.layerMode.value=false;state.result=reply.result;if(reply.query){const f=reply.query.filters;state.filters={name:f.name,category:f.category,dataset_id:f.dataset_id};state.region=reply.query.geometry??undefined;state.applied={filters:{...state.filters},region:state.region}}showView('results')}if(reply.resource){resourceRevision.value++;feedTab.value='live';showView('live');openResource(reply.resource)}message('assistant',reply.text);taskMessages.publish('智能体任务：本轮分析已完成','agent')}catch(e){message('assistant',errorMessage(e));taskMessages.publish('智能体任务：处理失败，请查看对话','agent')}finally{agentBusy.value=false}
    return
  }
  layers.layerMode.value = false
  message('user', text)
  state.filters.name = text
  showView('results')
  await query()
}
async function submitFilters() {
  if (state.busy) return
  layers.layerMode.value = false
  message('user', `筛选：${state.filters.name || '全部名称'} / ${state.filters.category || '全部类别'}`)
  await query()
}
async function selectMapRegion(region:Parameters<typeof selectRegion>[0]){
  state.drawing=false
  if(rangeConsumer.value==='measure'){
    try{const result=await api.measure('area',region.coordinates[0]!);measurement.value={kind:'area',coordinates:region.coordinates[0]! as Coordinate[],value:result.square_meters!,method:result.method};measurementError.value=''}catch(e){measurementError.value=errorMessage(e)}
    return
  }
  try{
    const id=await layers.saveRange(region,drawingShape.value)
    savedRangeLayer.value=id
    fetchRange.value={label:layers.layers.value.find(l=>l.id===id)?.name??'自定义范围',layer_id:-id-10000}
    layers.activeGroup.value='user';showView('files')
  }catch(e){message('assistant',`范围保存失败：${errorMessage(e)}`);return}
  if(rangeConsumer.value==='fetch'){state.region=region;return}
  layers.layerMode.value=false
  await selectRegion(region)
}
async function resetWorkspace() {
  if (state.busy) return
  layers.layerMode.value = true
  await reset()
  activeView.value = 'files'
  mapView.value?.resetView()
}
async function imported(text: string) {
  notification.value = text
  taskMessages.publish(`数据导入：${text}`)
  clearTimeout(notificationTimer)
  notificationTimer = setTimeout(() => { notification.value = '' }, 5000)
  await refresh();await layers.reload()
  showView('files')
}
function focusFeature(feature: POI) { layers.setVisible(feature.properties.dataset_id, true); requestAnimationFrame(() => mapView.value?.focusFeature(feature)) }
watch(()=>state.busy,(busy,old)=>{if(busy)taskMessages.publish('空间处理：正在执行查询…','spatial');else if(old)taskMessages.publish(state.error?'空间处理：查询未完成':`空间处理完成：匹配 ${state.result.total} 个要素`,'spatial')})
onMounted(async () => { document.addEventListener('fullscreenchange',syncFullscreen);document.addEventListener('keydown',restoreUI);syncFullscreen();await pollExternal();await Promise.all([refresh(),layers.reload()]);externalTimer=setInterval(()=>void pollExternal(),30000);taskMessages.publish('工作区已就绪') })
onBeforeUnmount(() => {clearTimeout(notificationTimer);clearInterval(externalTimer);document.removeEventListener('fullscreenchange',syncFullscreen);document.removeEventListener('keydown',restoreUI)})
</script>
<template>
  <main v-show="!locked" class="geo-workspace" :class="{ 'panel-hidden': !panelOpen, 'ui-hidden':uiHidden }">
    <component :is="mode === '2d' ? MapView : Map3D" ref="mapView" :selected-symbol="selectedSymbol" :moving-symbol="movingSymbol" @symbol-select="selectSymbol" @symbol-move="commitSymbol" :report-state="reportState" :interaction="interaction" :pins="pins" :symbols="symbols" :measurement="measurement" :models="layers.modelLayers.value" :drawing-shape="drawingShape" @measure="measureDistance" @symbol="addSymbol" @viewport="layers.setViewport" :rasters="layers.rasterLayers.value" :vectors="layers.vectorLayers.value" :layer-order="layerOrder" :features="layers.features.value" :terrain-visible="isLayerVisible(-1)" :buildings-visible="isLayerVisible(-2)" :model-visible="isLayerVisible(-3)" :visible="true" :basemap="basemap" :selected="layers.selected.value" :position="position" @position="position = $event" :drawing="state.drawing" :region="state.region" :panel-open="panelOpen" :busy="state.busy" @region="selectMapRegion" @point="coordinate = $event" @vertices="vertices = $event" @scale="scale = $event" @zoom="zoom = $event"/>
    <header class="app-header">
      <nav class="header-brand" aria-label="主导航">
        <span class="brand-mark"><img src="/logo.svg?v=15" alt=""/></span><strong>Geoemercency Mapping</strong><span class="brand-separator"></span><span class="brand-description">灾害应急制图系统</span>
        <button v-pan-field class="icon-button menu-button flow-glass" :aria-expanded="panelOpen" aria-label="切换智能体面板" title="智能体面板" @click="panelOpen = !panelOpen"><AppIcon name="agent" :size="21"/></button>
        <button v-pan-field class="header-button file-menu-button flow-glass" aria-label="文件" title="文件" :aria-pressed="panelOpen && activeView === 'files'" @click="showView('files')"><AppIcon name="folder" :size="17"/></button>

      </nav>
      <AgentProfile :busy="state.busy || agentBusy" @configured="modelStatus=$event" @logout="loggedOut"/>
    </header>
    <WorkbenchPanel v-model:feed-tab="feedTab" :resource-revision="resourceRevision" @resource="openResource" :fetch-range="fetchRange" @fetch-range="fetchRange=$event" @acquired="layers.reload()" v-show="panelOpen" :state="state" :vertices="vertices" :active-view="activeView" :page="page" :total-pages="totalPages" :messages="sessions.current.value.messages" :sessions="sessions" :layers="layers" :mode="mode" @fit="fitLayer" @attributes="openAttributes" @fetch-draw="startFetchRange" :agent-busy="agentBusy" :model-connected="modelStatus.configured" @query="submitFilters" @search="searchName" @draw="toggleDraw" @view="showView" @import="importOpen = true" @export="openThematic" @page="queryPage" @select="focusFeature"/>
    <nav class="map-toolrail normal-glass" aria-label="地图工具">
      <button v-pan-field class="flow-glass rail-button dimension-button" :aria-label="mode === '2d' ? '切换三维地图' : '切换二维地图'" :title="mode === '2d' ? '切换 Cesium 三维地图' : '切换二维地图'" @click="switchMode">{{ mode === '2d' ? '3D' : '2D' }}</button>
      <button v-pan-field class="flow-glass rail-button" :class="{ active: basemapOpen }" title="图层：切换底图" aria-label="图层" :aria-expanded="basemapOpen" @click="basemapOpen = !basemapOpen"><AppIcon name="layers"/></button>
      <button v-pan-field class="flow-glass rail-button" title="定位" aria-label="定位" :disabled="locating" @click="locateMe"><AppIcon name="locate"/></button>
      <button v-pan-field class="flow-glass rail-button" :class="{ active: state.drawing }" title="绘制范围" aria-label="绘制范围" :aria-pressed="state.drawing" :disabled="state.busy" @click="auxOpen=auxOpen==='draw'?undefined:'draw'"><AppIcon name="polygon"/></button>

      <button v-pan-field class="flow-glass rail-button" title="测量" aria-label="测量" :aria-expanded="auxOpen==='measure'" @click="auxOpen=auxOpen==='measure'?undefined:'measure'"><AppIcon name="measure"/></button>
      <button v-pan-field class="flow-glass rail-button" title="指示符号" aria-label="指示符号" :aria-expanded="auxOpen==='symbols'" @click="toggleSymbols"><AppIcon name="flag"/></button>
      <button v-pan-field class="flow-glass rail-button" title="放大地图" aria-label="放大地图" :disabled="zoom >= 19" @click="mapView?.zoomIn()"><AppIcon name="plus"/></button>
      <button v-pan-field class="flow-glass rail-button" title="缩小地图" aria-label="缩小地图" :disabled="zoom <= 0" @click="mapView?.zoomOut()"><AppIcon name="minus"/></button>
      <button v-pan-field class="flow-glass rail-button" :title="fullscreen ? '退出全屏' : '全屏'" :aria-label="fullscreen ? '退出全屏' : '全屏'" :aria-pressed="fullscreen" @click="toggleFullscreen"><AppIcon :name="fullscreen ? 'fullscreen-exit' : 'fullscreen'"/></button>
      <button v-pan-field class="flow-glass rail-button" title="隐藏 UI（按 Esc 恢复）" aria-label="隐藏 UI（按 Esc 恢复）" @click="hideUI"><AppIcon name="eye-off"/></button>
      <button v-pan-field class="flow-glass rail-button" title="重置地图与筛选" aria-label="重置地图与筛选" :disabled="state.busy" @click="resetWorkspace"><AppIcon name="reset" :size="25.5"/></button>

      <button v-pan-field class="flow-glass rail-button" :class="{ active: helpOpen }" title="使用说明" aria-label="使用说明" :aria-expanded="helpOpen" @click="helpOpen = !helpOpen"><AppIcon name="info" :size="25.5"/></button>
    </nav>
    <SymbolEditor v-if="editingSymbol" :symbol="editingSymbol" :moving="movingSymbol===editingSymbol.id" @close="selectedSymbol=undefined;movingSymbol=undefined" @remove="symbols=symbols.filter(s=>s.id!==selectedSymbol);selectedSymbol=undefined;movingSymbol=undefined" @update="editSymbol" @move="movingSymbol=movingSymbol===editingSymbol.id?undefined:editingSymbol.id"/>
    <MapToolsPanel v-if="auxOpen" @finish="finishSymbols" :open="auxOpen" :mode="mode" :interaction="interaction" :measurement="measurement" @close="closeMapTools" @draw="chooseDraw" @measure="chooseMeasure" @symbol="chooseSymbol" @update="interaction={...interaction,...$event}" @clear="measurement=undefined;interaction={...interaction,mode:null};state.drawing=false" @clear-symbols="symbols=[];interaction={...interaction,mode:null}"/>
    <div v-if="measurement||measurementError||interaction.mode" class="measurement-readout normal-glass" :class="{'below-drawing':state.drawing||(interaction.mode==='symbol'&&interaction.symbol==='danger')}" role="status"><span v-if="measurement">{{ formatMeasure(measurement.value,interaction.unit,measurement.kind==='area') }} · {{ measurement.method }}</span><span v-else-if="measurementError">{{ measurementError }}</span><span v-else>{{ interaction.mode==='distance'?'依次点击两点测量距离':interaction.mode==='area'?'绘制自定义范围测量面积':interaction.mode==='ruler'?'三维目视尺 · 拖动原点移动，点击 ↻ 旋转':'点击地图放置指示符号' }}</span><button class="icon-button compact" aria-label="结束地图工具" @click="measurement=undefined;interaction={...interaction,mode:null};state.drawing=false"><AppIcon name="close" :size="14"/></button></div>
    <section v-if="basemapOpen" v-pan-field class="basemap-popover normal-glass" aria-label="底图图层"><header><h2>底图图层</h2><button class="icon-button compact" aria-label="关闭底图图层" @click="basemapOpen = false"><AppIcon name="close" :size="15"/></button></header><label v-pan-field class="flow-glass"><input v-model="basemap" type="radio" value="standard" name="basemap"/>标准地图</label><label v-pan-field class="flow-glass"><input v-model="basemap" type="radio" value="satellite" name="basemap"/>卫星地图</label></section>
    <section v-if="helpOpen" class="help-popover glass" aria-label="使用说明"><header><h2>开始一次空间探索</h2><button class="icon-button compact" aria-label="关闭使用说明" @click="helpOpen = false"><AppIcon name="close" :size="15"/></button></header><ol><li>在“文件”中管理图层、导入数据和制作专题图。</li><li>选择工具，在面板上方填写参数或查看结果。</li><li>输入设施名称，执行查询并核对地图。</li></ol><p>通过右上角头像配置模型 API；未配置时对话执行设施名称查询。</p><p>范围包含边界点。样例不代表真实设施。</p></section>
    <section class="map-readout" aria-label="任务消息与地图坐标">
      <div class="task-ticker" role="status"><AppIcon name="info" :size="16"/><span class="task-item task-message" :title="currentTask?.text" @animationiteration="cycleTask">{{ currentTask?.text || '工作区已就绪' }}</span></div>
      <div class="coordinate-row" aria-label="地图坐标"><span class="readout-crs">WGS84</span><span class="readout-coordinate">{{ coordinate }}</span><span class="readout-scale">比例尺 <b>{{ scale ? `1:${Math.min(999999999,Math.max(1,Math.round(scale)))}` : '—' }}</b></span></div>
    </section>
    <div v-if="notification" class="notification glass" role="status"><AppIcon name="check" :size="17"/>{{ notification }}</div>
    <div v-if="sessions.storageError.value" class="session-storage-error" role="alert">{{ sessions.storageError.value }}</div>
    <AttributeTable v-if="tableLayer" :open="true" :name="tableLayer.name" :features="tableFeatures" :selected="tableSelection" :loading="Boolean(layers.loading.value[tableLayer.id])" :error="layers.errors.value[tableLayer.id]" @close="tableId = undefined" @selection="selectAttributes" @retry="layers.load(tableLayer.id,true)"/>
    <ThematicDialog :snapshot="mapSnapshot" :capture-busy="captureBusy" :capture-error="captureError" @capture="captureMap" :open="thematicOpen" :scene="{buildings:isLayerVisible(-2),model:isLayerVisible(-3),vectors:layers.vectorLayers.value,rasters:layers.rasterLayers.value,models:layers.modelLayers.value,order:layerOrder,symbols:symbols.filter(s=>s.coordinates.some(c=>inViewport(c,exportBounds)))}" :source="layers.layers.value.filter(l=>l.visible&&l.kind!=='terrain').map(l=>`${l.name} · ${l.source}`).join('; ') || '当前工作区'" :features="layers.features.value" :bounds="exportBounds" :region="state.region" :selected="layers.selected.value" @close="thematicOpen=false"/>
    <ImportDialog v-model="importOpen" @imported="imported"/>
  </main>
  <section v-if="locked" class="logged-out-screen"><AppIcon name="user" :size="42"/><h1>已登出本地工作会话</h1><p>模型配置已保存在用户数据库，登录原账号后可继续使用。</p><button class="primary-button" @click="enterWorkspace">进入本地工作区</button></section>
</template>
