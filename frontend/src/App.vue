<script setup lang="ts">
import {measureInteraction} from './interactionGis'
import ArtifactDialog from './components/ArtifactDialog.vue'
import {startPlatformBridge,requestBrowserCommand} from './platformBridge'
import {fireTemplate} from './fireTemplates'
import {defaultThematic,preparePrintImages,type ThematicOptions} from './thematic'
import {renderSnapshotThematic} from './mapSnapshot'
import {makePrintElement} from './printElements'
import {directoryPicker,saveResponse} from './fileSaving'
import type {ThematicArtifact} from './types/workspace'
import {copyStyle,styleClipboard} from './styleClipboard'
import {reportSelection,resourcePoint,isNewsResource} from './resourceFeed'
import {locateDevice} from './geolocation'
import SymbolEditor from './components/SymbolEditor.vue'
import {moveMapSymbol} from './symbolEditing'
import type {MapSnapshot} from './mapSnapshot'
import { computed, nextTick, shallowRef, defineAsyncComponent, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { panField as vPanField } from './directives/panField'
import AppIcon from './components/AppIcon.vue'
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
import type {SketchConfig} from './drawing'
import {layerStyle} from './layerStyle'
import type {FeatureCollection} from 'geojson'
import type {Bounds} from './thematic'
import { bboxText, inViewport } from './viewport'
import { demoAttributes } from './demoLayers'
import type { ModelStatus, FetchRange } from './types/fetch'
import ImportDialog from './components/ImportDialog.vue'
import { useChatSessions } from './composables/useChatSessions'
import { useWorkbench } from './composables/useWorkbench'
import type { POI } from './types/spatial'
import type { ChatMessage, PanelView } from './types/workspace'
const { state, page, totalPages, query, refresh, reset, selectRegion } = useWorkbench()
const MapView = defineAsyncComponent({loader:()=>import('./components/MapView.vue'),loadingComponent:()=>h('div',{class:'map-loading',role:'status'},'正在加载 MapLibre 二维地图…'),errorComponent:()=>h('div',{class:'map-loading',role:'alert'},'二维地图加载失败，请刷新页面重试。')})
const Map3D = defineAsyncComponent({ loader: () => import('./components/Map3D.vue'), loadingComponent: () => h('div', { class: 'map-loading', role: 'status' }, '正在加载 Cesium 三维地图…'), errorComponent: () => h('div', { class: 'map-loading', role: 'alert' }, '三维地图加载失败，请切回二维重试。') })
interface MapController {pointAt(x:number,y:number):Coordinate|undefined; capture(visible:boolean):Promise<MapSnapshot>;finishDrawing():boolean;finishSymbol():boolean; getExtent(): Bounds; getPosition(): MapPosition; fitFeatures(features: POI[]): void; fitExtent(bounds:Bounds):void; fitResults(): void; focusFeature(feature: POI): void; resetView(): void; zoomIn(): void; zoomOut(): void }
const taskMessages=useTaskMessages(), taskIndex=ref(0)

const currentTask=ref(taskMessages.entries.value.at(-1))
function cycleTask() { const entries=taskMessages.entries.value;if(entries.length){taskIndex.value=(taskIndex.value+1)%entries.length;currentTask.value=entries[taskIndex.value]} }
const mapView = ref<MapController>()
const layers = useMapLayers(state)
const layerStyles=computed(()=>Object.fromEntries(layers.layers.value.map(l=>[l.id,l.style])))
const layerOrder=computed(()=>layers.layers.value.map(l=>l.id))
const selectedSymbol=ref<number>(),movingSymbol=ref<number>()
const editingSymbol=computed(()=>symbols.value.find(s=>s.id===selectedSymbol.value))
function selectSymbol(id:number,moving=false){auxOpen.value=undefined;selectedSymbol.value=id;movingSymbol.value=moving?id:undefined;if(interaction.value.mode)interaction.value={...interaction.value,mode:null};state.drawing=false}
function commitSymbol(id:number,point:Coordinate){symbols.value=symbols.value.map(s=>s.id===id?moveMapSymbol(s,point):s);movingSymbol.value=undefined}
function editSymbol(patch:Partial<MapSymbol>){symbols.value=symbols.value.map(s=>s.id===selectedSymbol.value?{...s,...patch}:s)}
function finishSymbols(){mapView.value?.finishSymbol();interaction.value={...interaction.value,mode:null};state.drawing=false}
const reportState=reportSelection()
const mode = ref<'2d' | '3d'>('3d')
const sketch=ref<SketchConfig>()
const auxOpen=ref<'draw'|'measure'>(),drawingShape=ref<DrawingShape>('polygon')
const interaction=ref<Interaction>({mode:null,unit:'m',rulerStep:100,symbol:'arrow'}),measurement=ref<Measurement>(),symbols=ref<MapSymbol[]>([]),pins=ref<ExternalResource[]>([]),resourceRevision=ref(0),measurementError=ref('')
const savedRangeLayer=ref<number>()
watch(()=>layers.layers.value.map(l=>l.id),ids=>{if(savedRangeLayer.value!==undefined&&!ids.includes(savedRangeLayer.value)){state.region=undefined;savedRangeLayer.value=undefined}})
function chooseSymbol(kind:SymbolKind){sketch.value=undefined;selectedSymbol.value=undefined;movingSymbol.value=undefined;interaction.value={...interaction.value,mode:'symbol',symbol:kind};state.drawing=false}

const drawToolActive=computed(()=>auxOpen.value==='draw'||!!sketch.value||interaction.value.mode==='symbol'||(state.drawing&&interaction.value.mode!=='area'))
const measureToolActive=computed(()=>auxOpen.value==='measure'||['distance','area','ruler'].includes(interaction.value.mode??'')||!!measurement.value||!!measurementError.value)
function closeMapTools(){sketch.value=undefined;auxOpen.value=undefined;interaction.value={...interaction.value,mode:null};state.drawing=false;measurement.value=undefined;measurementError.value=''}
function toggleMapTools(tool:'draw'|'measure'){const closing=auxOpen.value===tool;closeMapTools();if(!closing)auxOpen.value=tool}
function chooseSketch(config:SketchConfig){state.drawing=false;interaction.value={...interaction.value,mode:null};sketch.value={...config}}
async function saveSketch(collection:FeatureCollection){const config=sketch.value;if(!config)return;sketch.value=undefined;try{const id=await layers.saveDrawing(config.kind,collection);layers.setStyle(id,layerStyle({icon:config.icon,bezier:config.kind==='bezier'}));layers.activeGroup.value='user';showView('files')}catch(e){message('assistant',errorMessage(e))}}
let externalTimer:ReturnType<typeof setInterval>|undefined,latestResourceId=0
function chooseDraw(shape:DrawingShape){sketch.value=undefined;selectedSymbol.value=undefined;movingSymbol.value=undefined;interaction.value={...interaction.value,mode:null};drawingShape.value=shape;rangeConsumer.value='query';showView('range');state.drawing=false;requestAnimationFrame(()=>state.drawing=true);auxOpen.value=undefined}
function chooseMeasure(kind:'distance'|'area'|'ruler'){sketch.value=undefined;selectedSymbol.value=undefined;movingSymbol.value=undefined;measurementError.value='';measurement.value=undefined;state.drawing=false;interaction.value={...interaction.value,mode:kind,unit:kind==='area'?'km2':'m'};if(kind==='ruler')interaction.value.rulerStep=rulerStepForScale(scale.value??100000);if(kind==='area'){rangeConsumer.value='measure';drawingShape.value='polygon';state.drawing=true}}
async function measureDistance(points:Coordinate[]){try{const result=measureInteraction('distance',points);measurement.value={kind:'distance',coordinates:points,value:result.meters!,method:result.method};measurementError.value=''}catch(e){measurementError.value=errorMessage(e)}}
async function addSymbol(kind:SymbolKind,coordinates:Coordinate[],temporary=false){const name=kind==='evacuation'?'疏散方向':'行动箭头',collection:FeatureCollection={type:'FeatureCollection',features:[{type:'Feature',geometry:{type:'LineString',coordinates},properties:{name}}]},style=layerStyle({arrow:kind==='evacuation'?'evacuation':'arrow',stroke:kind==='evacuation'?'#dd8425':'#486943',strokeWidth:6});const id=temporary?layers.addTemporary('line',collection,name,style):await layers.saveDrawing('line',collection);layers.setStyle(id,style);layers.rename(id,name);interaction.value={...interaction.value,mode:null};layers.activeGroup.value='user';showView('files')}
function openResource(item:ExternalResource){if(item.layer_id&&item.resource_type!=='text'){layers.activeGroup.value='third_party';void fitLayer(-item.layer_id-10000);return};const point=resourcePoint(item);if(!point){notification.value=item.location.precision;clearTimeout(notificationTimer);notificationTimer=setTimeout(()=>notification.value='',6000);return};pins.value=[...pins.value.filter(r=>r.id!==item.id),{...item}].slice(-100);const approximate=item.location.precision.includes('代表点');mapView.value?.fitExtent([point[0]-(approximate?.12:.015),point[1]-(approximate?.08:.01),point[0]+(approximate?.12:.015),point[1]+(approximate?.08:.01)])}
async function pollExternal(){try{const result=await api.externalResources();const latest=result.items[0]?.id??0;if(latest!==latestResourceId){latestResourceId=latest;resourceRevision.value++;await layers.reload()}}catch{/* A failed poll never clears the existing map. */}}

const isLayerVisible=(id:number)=>layers.layers.value.some(l=>l.id===id&&l.visible)&&(id!==-2&&id!==-3||!!layers.viewport.value&&demoAttributes(id).some(f=>inViewport(f.geometry.coordinates,layers.viewport.value!.bounds)))
const basemap = ref<Basemap>('standard')
const basemapOpen = ref(false)
const position = ref<MapPosition>({ longitude: 114.30, latitude: 30.58, zoom: 12 })
const tableId = ref<number>()
const tableLayer = computed(() => layers.layers.value.find(l => l.id === tableId.value))
const tableFeatures = computed(() => tableId.value === undefined ? [] : layers.attributes(tableId.value))
const tableSelection = computed(() => { const ids = new Set(tableFeatures.value.map(f => f.id)); return layers.selected.value.filter(id => ids.has(id)) })
function switchMode() {closeMapTools();movingSymbol.value=undefined; position.value = mapView.value?.getPosition() ?? position.value; mode.value = mode.value === '2d' ? '3d' : '2d' }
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
function hideUI(){closeMapTools();basemapOpen.value=false;helpOpen.value=false;uiHidden.value=true}
function restoreUI(event:KeyboardEvent){if(event.key==='Escape'){uiHidden.value=false;movingSymbol.value=undefined;closeMapTools();basemapOpen.value=false;helpOpen.value=false}}
const activeView = ref<PanelView>('files'),feedTab=ref<'live'|'news'>('live')
const sessions = useChatSessions()
const artifactOpen=ref<ThematicArtifact>();let stopPlatform:(()=>void)|undefined
const agentPrint=ref<ThematicOptions>(structuredClone(defaultThematic))
const importOpen = ref(false),incomingFile=shallowRef<File>()
function pageDrop(event:DragEvent){if((event.target as HTMLElement).closest('.composer-area,.search-composer'))return;if(!event.dataTransfer?.files.length)return;event.preventDefault();incomingFile.value=event.dataTransfer.files[0];showView('files');importOpen.value=true}
const helpOpen = ref(false)
const thematicOpen = ref(false)
const scale = ref<number>()
const fetchRange=ref<FetchRange>()
const rangeConsumer = ref<'query'|'fetch'|'measure'>('query')
const agentBusy = ref(false)
const modelStatus = ref<ModelStatus>({configured:false,base_url:'',model:'',protocol:'chat',send_reasoning:false})
const locked = ref(sessionStorage.getItem('geoinfoagent.logged-out') === '1')
const mapSnapshot=shallowRef<MapSnapshot>(),captureBusy=ref(false),captureError=ref('');let captureVersion=0,captureQueue=Promise.resolve()
function captureMap(visible=true){const version=++captureVersion;captureBusy.value=true;captureError.value='';captureQueue=captureQueue.then(async()=>{if(version!==captureVersion)return;try{const image=await mapView.value?.capture(visible);if(!image)throw new Error('地图尚未就绪');if(version===captureVersion)mapSnapshot.value=image}catch(e){if(version===captureVersion)captureError.value=errorMessage(e)}finally{if(version===captureVersion)captureBusy.value=false}});return captureQueue}

function openThematic() {mapSnapshot.value=undefined;thematicOpen.value=true;void captureMap() }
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
  if(!modelStatus.value.configured&&/火灾|森林/.test(text)&&/模板|专题图|制图/.test(text)){message('user',text);agentBusy.value=true;try{const result=await requestBrowserCommand('thematic.template',{template:/机位/.test(text)?'fire-positions':'fire-isolation'});message('assistant','已重新绘制临时图层并生成模板示意专题图，图层未保存，刷新后清除；未分析实际灾情。');sessions.current.value.messages.at(-1)!.artifacts=[result.artifact]}catch(e){message('assistant',errorMessage(e))}finally{agentBusy.value=false}return}
  if(!attachments.length){
    agentBusy.value=true
    try{const interpreted=await api.interpretInput(text,bboxText(state.viewport));if(interpreted.intent==='news'&&!modelStatus.value.configured){message('user',text);const news=await api.news(bboxText(state.viewport));pins.value=news.items.filter(resourcePoint).slice().reverse();feedTab.value='news';showView('live');message('assistant',news.warning||`已获取${news.place.name}的新闻。新闻坐标按来源或原文地名定位，无法确认位置的条目不在地图标注。`);return}const item=interpreted.record;if(item){message('user',text);message('assistant','已识别并记录为'+({damage:'灾损',rescue:'救援',command:'行动指令'}[item.category])+'实况，位置：'+item.location.name+'（'+item.location.precision+'）。');resourceRevision.value++;feedTab.value='live';showView('live');openResource(item);return}}
    catch(e){message('assistant','需求识别或信息获取未完成：'+errorMessage(e));return}finally{agentBusy.value=false}
  }
  if(!modelStatus.value.configured&&/新闻|资讯/.test(text)&&/查询|查看|最新|有哪些|周边|附近/.test(text)){
    message('user',text);feedTab.value='news';showView('live');message('assistant','已打开当前视图位置的地理新闻，内容从新闻源获取并每分钟更新。');return
  }
  if(modelStatus.value.configured){
    const history=sessions.current.value.messages.slice(-16).map(m=>({role:m.role,content:m.text.slice(0,6000)}))
    message('user',text,attachments.map(a=>a.name));agentBusy.value=true;taskMessages.publish('智能体任务：正在分析需求…','agent')
    try{const reply=await api.chat({text,history,bbox:bboxText(state.viewport),geometry:state.region??null,effort:sessions.current.value.effort,attachments});if(reply.result){layers.layerMode.value=false;state.result=reply.result;if(reply.query){const f=reply.query.filters;state.filters={name:f.name,category:f.category,dataset_id:f.dataset_id};state.region=reply.query.geometry??undefined;state.applied={filters:{...state.filters},region:state.region}}showView('results')}if(reply.news){pins.value=reply.news.items.filter(resourcePoint).slice().reverse();feedTab.value='news';showView('live')}if(reply.resource){resourceRevision.value++;feedTab.value=isNewsResource(reply.resource)?'news':'live';showView('live');openResource(reply.resource)}message('assistant',reply.text);if(reply.artifacts?.length)sessions.current.value.messages.at(-1)!.artifacts=reply.artifacts;taskMessages.publish('智能体任务：本轮分析已完成','agent')}catch(e){message('assistant',errorMessage(e));taskMessages.publish('智能体任务：处理失败，请查看对话','agent')}finally{agentBusy.value=false}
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
    try{const result=measureInteraction('area',region.coordinates[0]! as Coordinate[]);measurement.value={kind:'area',coordinates:region.coordinates[0]! as Coordinate[],value:result.square_meters!,method:result.method};measurementError.value=''}catch(e){measurementError.value=errorMessage(e)}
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
  closeMapTools()
  basemapOpen.value=false
  helpOpen.value=false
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
async function renderAgentPrint(args:Record<string,any>){
 if(args.options){const candidate={...structuredClone(agentPrint.value),...args.options};if(candidate.elements?.some((e:any)=>e.src&&!e.src.startsWith('data:image/')))throw new Error('图片只能来自已上传的图片数据');agentPrint.value=candidate}
 if(args.title){const title=agentPrint.value.elements.find(e=>e.kind==='title');if(title)title.text=String(args.title).slice(0,200)}
 await nextTick();await new Promise<void>(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())));await captureMap(agentPrint.value.basemapVisible)
 if(!mapSnapshot.value||captureError.value)throw new Error(captureError.value||'地图截图失败')
 const canvas=document.createElement('canvas');await preparePrintImages(agentPrint.value,layers.legend.value);renderSnapshotThematic(canvas,mapSnapshot.value,agentPrint.value,layers.legend.value)
 return {image_data:canvas.toDataURL('image/png'),title:agentPrint.value.elements.find(e=>e.kind==='title')?.text||'专题图'}
}
async function executePlatform(action:string,args:Record<string,any>):Promise<Record<string,any>>{
 taskMessages.publish('智能体工具：'+action,'agent-tool')
 const id=Number(args.id),ok={completed:true}
 switch(action){
 case 'workspace.inspect':return {mode:mode.value,basemap:basemap.value,bounds:state.viewport,layers:layers.layers.value.map(({id,name,kind,geometry_type,visible,style})=>({id,name,kind,geometry_type,visible,style})),print:agentPrint.value,session:sessions.current.value.id}
 case 'map.view':if(!['2d','3d'].includes(args.mode))throw new Error('mode 必须为 2d 或 3d');if(mode.value!==args.mode)switchMode();await nextTick();return ok
 case 'map.basemap':if(!['standard','satellite'].includes(args.basemap))throw new Error('底图类型无效');basemap.value=args.basemap;return ok
 case 'map.fit':if(!Array.isArray(args.bounds)||args.bounds.length!==4||args.bounds.some((n:any)=>!Number.isFinite(n)))throw new Error('bounds 必须为四个数值');mapView.value?.fitExtent(args.bounds as Bounds);return ok
 case 'map.reset':mapView.value?.resetView();return ok
 case 'map.zoom':if(args.direction==='out')mapView.value?.zoomOut();else mapView.value?.zoomIn();return ok
 case 'map.locate':await locateMe();if(notification.value!=='已定位至当前设备位置')throw new Error(notification.value);return ok
 case 'map.ruler':if(mode.value!=='3d')throw new Error('三维测量尺需要三维视图');chooseMeasure('ruler');interaction.value={...interaction.value,unit:args.unit||'m',rulerStep:Number(args.step)||100};return ok
 case 'map.measure':if(args.coordinates){return args.precision==='postgis'?await api.measure(args.kind,args.coordinates):measureInteraction(args.kind,args.coordinates)}chooseMeasure(args.kind==='area'?'area':'distance');return {awaiting_user:true}
 case 'map.draw':{if(args.geometry){const kind=args.kind||'point';const layerId=layers.addTemporary(kind,{type:'FeatureCollection',features:[{type:'Feature',geometry:args.geometry,properties:{name:args.text||'绘制要素',__text:kind==='text'}}]},args.name||'智能体临时绘制',args.style);return {id:layerId,temporary:true}}if(['rectangle','circle','polygon'].includes(args.kind))chooseDraw(args.kind);else if(['point','line','bezier','freehand','text'].includes(args.kind))chooseSketch({kind:args.kind,icon:args.icon||'poi',text:args.text||'文字'});else throw new Error('未知绘制类型');return {awaiting_user:true}}
 case 'map.symbol':if(!['arrow','evacuation'].includes(args.kind))throw new Error('符号类型无效');if(args.coordinates){await addSymbol(args.kind,args.coordinates,true);return ok}chooseSymbol(args.kind);return {awaiting_user:true}
 case 'layer.update':if(!layers.layers.value.some(l=>l.id===id))throw new Error('图层不存在');if(args.name)layers.rename(id,args.name);if(args.visible!==undefined)layers.setVisible(id,!!args.visible);if(args.style)layers.setStyle(id,layerStyle(args.style));if(args.removed)layers.remove(id);return ok
 case 'layer.copy-style':{const layer=layers.layers.value.find(l=>l.id===id);if(!layer)throw new Error('图层不存在');copyStyle(layer.geometry_type||layer.kind,layer.style);return ok}
 case 'layer.paste-style':{const layer=layers.layers.value.find(l=>l.id===id);if(!layer||!styleClipboard.value||styleClipboard.value.kind!==(layer.geometry_type||layer.kind))throw new Error('请先复制同类要素的样式');layers.setStyle(id,styleClipboard.value.style);return ok}
 case 'layer.reorder':layers.reorder(Number(args.from),Number(args.to));return ok
 case 'layer.attributes':openAttributes(id);return ok
 case 'layer.select':layers.selectForLayer(id,args.ids||[]);return ok
 case 'layer.labels':return {id:await layers.addLabels(id)}
 case 'layer.download':{const picker=directoryPicker();if(!picker)throw new Error('浏览器不支持文件夹选择');const dir=await picker.call(window,{id:'cli-layer-save',mode:'readwrite'});const local=layers.localCollection(id);const response=local?new Response(JSON.stringify(local)):id===-2||id===-3?new Response(JSON.stringify({type:'FeatureCollection',features:demoAttributes(id)})):await fetch(id<=-10000?`/api/workspace/layers/${-id-10000}/download`:id===-4?'/api/administrative/download':`/api/layers/${id}/download`);if(!response.ok)throw new Error('图层下载失败');const layer=layers.layers.value.find(l=>l.id===id);const ext=layer?.format==='GeoTIFF'?'tif':layer?.format==='GeoJSON'?'geojson':layer?.format?.toLowerCase()||'geojson';await saveResponse(dir,(layer?.name||'图层')+'.'+ext,response);return {saved:true}}
 case 'file.import':showView('files');importOpen.value=true;return {awaiting_user:true}
 case 'panel.open':if(!['files','filters','results','fetch','events','live','disaster','range','chart'].includes(args.view))throw new Error('工具页面无效');showView(args.view);return ok
 case 'ui.visibility':uiHidden.value=!args.visible;return ok
 case 'ui.fullscreen':await toggleFullscreen();return {fullscreen:fullscreen.value}
 case 'session.manage':{const op=args.operation;if(op==='create')sessions.create();else if(op==='select')sessions.select(String(args.id));else if(op==='rename')sessions.rename(String(args.id),String(args.name));else if(op==='pin')sessions.togglePin(String(args.id));else if(op==='delete')sessions.remove(String(args.id));else if(op==='group')sessions.group(String(args.id),args.group_id||null);else if(op==='group-create')sessions.createGroup(String(args.id||sessions.current.value.id),String(args.name));else if(op==='group-rename')sessions.renameGroup(String(args.group_id),String(args.name));else if(op==='effort')sessions.setEffort(args.effort);return {groups:sessions.data.value.groups,sessions:sessions.sessions.value.map(({id,title,pinned,groupId})=>({id,title,pinned,groupId}))}}
 case 'thematic.configure':agentPrint.value={...agentPrint.value,...args.options};return {options:agentPrint.value}
 case 'thematic.render':return renderAgentPrint(args)
 case 'thematic.template':{
 if(!['fire-isolation','fire-positions'].includes(args.template))throw new Error('请选择 fire-isolation 或 fire-positions')
 if(args.bounds)mapView.value?.fitExtent(args.bounds);await nextTick()
 // Cesium updates its camera matrices during rendering; wait for a frame before screen picking.
 if(!mapView.value)throw new Error('地图尚未就绪')
 await mapView.value.capture(true)
 const bounds:Bounds=args.bounds||state.viewport||[114.2,30.5,114.4,30.7]
 const template=fireTemplate(args.template,(x,y)=>mapView.value?.pointAt(x,.02+y*.9)??[bounds[0]+(bounds[2]-bounds[0])*x,bounds[3]-(bounds[3]-bounds[1])*y])
 layers.clearTemporary()
 const added:number[]=[]
 for(const item of template.layers)added.push(layers.addTemporary(item.kind,item.collection,item.name,item.style))
 await layers.reload();await new Promise(r=>setTimeout(r,250));await Promise.all(added.map(id=>layers.load(id)));await nextTick();await new Promise(r=>setTimeout(r,800))
 const title=makePrintElement('title');title.text=args.title||template.title
 agentPrint.value={...structuredClone(defaultThematic),elements:[title,...template.elements],mapBox:{x:.02,y:.0833,width:.96,height:.8167},widgets:{legend:{x:args.template==='fire-positions'?.79:.025,y:.73,width:.18,height:.16},north:{x:.9,y:.12,width:.055,height:.11},scale:{x:.08,y:.86,width:.26,height:.035}},legendFontSize:17,legendRows:8,legendColumns:1}
 layers.activeGroup.value='user';showView('files');return {...await renderAgentPrint({}),layers:added,template:true,temporary:true}
 }
 default:throw new Error('未知浏览器工具：'+action)
 }
}
onMounted(async () => { stopPlatform=startPlatformBridge(executePlatform); document.addEventListener('fullscreenchange',syncFullscreen);document.addEventListener('keydown',restoreUI);syncFullscreen();await pollExternal();await Promise.all([refresh(),layers.reload()]);externalTimer=setInterval(()=>void pollExternal(),30000);taskMessages.publish('工作区已就绪') })
onBeforeUnmount(() => {stopPlatform?.();clearTimeout(notificationTimer);clearInterval(externalTimer);document.removeEventListener('fullscreenchange',syncFullscreen);document.removeEventListener('keydown',restoreUI)})
</script>
<template>
  <main @dragover="($event.dataTransfer?.types.includes('Files'))&&$event.preventDefault()" @drop="pageDrop" v-show="!locked" class="geo-workspace" :class="{ 'panel-hidden': !panelOpen, 'ui-hidden':uiHidden }">
    <component :is="mode === '2d' ? MapView : Map3D" ref="mapView" :layer-styles="layerStyles" :sketch="sketch" @draw-feature="saveSketch" :selected-symbol="selectedSymbol" :moving-symbol="movingSymbol" @symbol-select="selectSymbol" @symbol-move="commitSymbol" :report-state="reportState" :interaction="interaction" :pins="pins" :symbols="symbols" :measurement="measurement" :models="layers.modelLayers.value" :drawing-shape="drawingShape" @measure="measureDistance" @symbol="addSymbol" @viewport="layers.setViewport" :rasters="layers.rasterLayers.value" :vectors="layers.vectorLayers.value" :layer-order="layerOrder" :features="layers.features.value" :terrain-visible="isLayerVisible(-1)" :buildings-visible="isLayerVisible(-2)" :model-visible="isLayerVisible(-3)" :visible="true" :basemap="basemap" :selected="layers.selected.value" :position="position" @position="position = $event" :drawing="state.drawing" :region="state.region" :panel-open="panelOpen" :busy="state.busy" @region="selectMapRegion" @point="coordinate = $event" @vertices="vertices = $event" @scale="scale = $event" @zoom="zoom = $event"/>
    <header class="app-header">
      <nav class="header-brand" aria-label="主导航">
        <button class="brand-reset" aria-label="重置" :disabled="state.busy" @click="resetWorkspace"><span class="brand-mark"><img src="/logo.svg?v=15" alt=""/></span><span class="brand-names"><strong>灾害应急制图系统</strong><span>Geo-emergency Mapping</span></span></button>
        <button v-pan-field class="icon-button menu-button accent-button" :aria-expanded="panelOpen" aria-label="切换智能体面板" title="智能体面板" @click="panelOpen = !panelOpen"><AppIcon name="agent" :size="21"/></button>
        <button v-pan-field class="header-button file-menu-button accent-button" aria-label="文件" title="文件" :aria-pressed="panelOpen && activeView === 'files'" @click="showView('files')"><AppIcon name="folder" :size="17"/></button>

      </nav>
      <AgentProfile :busy="state.busy || agentBusy" @configured="modelStatus=$event" @logout="loggedOut"/>
    </header>
    <WorkbenchPanel @artifact="artifactOpen=$event" v-model:feed-tab="feedTab" :resource-revision="resourceRevision" @resource="openResource" :fetch-range="fetchRange" @fetch-range="fetchRange=$event" @acquired="layers.reload()" v-show="panelOpen" :state="state" :vertices="vertices" :active-view="activeView" :page="page" :total-pages="totalPages" :messages="sessions.current.value.messages" :sessions="sessions" :layers="layers" :mode="mode" @fit="fitLayer" @attributes="openAttributes" @fetch-draw="startFetchRange" :agent-busy="agentBusy" :model-connected="modelStatus.configured" @query="submitFilters" @search="searchName" @draw="toggleDraw" @view="showView" @import="importOpen = true" @export="openThematic" @page="queryPage" @select="focusFeature"/>
    <nav class="map-toolrail normal-glass" aria-label="地图工具">
      <button v-pan-field class="accent-button rail-button dimension-button" :aria-label="mode === '2d' ? '切换三维地图' : '切换二维地图'" :title="mode === '2d' ? '切换 Cesium 三维地图' : '切换二维地图'" @click="switchMode">{{ mode === '2d' ? '3D' : '2D' }}</button>
      <button v-pan-field class="accent-button rail-button" :class="{ active: basemapOpen }" title="图层：切换底图" aria-label="图层" :aria-expanded="basemapOpen" @click="basemapOpen = !basemapOpen"><AppIcon name="layers"/></button>
      <button v-pan-field class="accent-button rail-button" title="定位" aria-label="定位" :disabled="locating" @click="locateMe"><AppIcon name="locate"/></button>
      <button v-pan-field class="accent-button rail-button" :class="{ active: drawToolActive }" title="绘制" aria-label="绘制" :aria-pressed="drawToolActive" :disabled="state.busy" @click="toggleMapTools('draw')"><AppIcon name="polygon"/></button>

      <button v-pan-field class="accent-button rail-button" title="测量" aria-label="测量" :class="{active:measureToolActive}" :aria-pressed="measureToolActive" :aria-expanded="auxOpen==='measure'" @click="toggleMapTools('measure')"><AppIcon name="measure"/></button>
      <button v-pan-field class="accent-button rail-button" title="放大地图" aria-label="放大地图" :disabled="zoom >= 19" @click="mapView?.zoomIn()"><AppIcon name="plus"/></button>
      <button v-pan-field class="accent-button rail-button" title="缩小地图" aria-label="缩小地图" :disabled="zoom <= 0" @click="mapView?.zoomOut()"><AppIcon name="minus"/></button>
      <button v-pan-field class="accent-button rail-button" :title="fullscreen ? '退出全屏' : '全屏'" :aria-label="fullscreen ? '退出全屏' : '全屏'" :aria-pressed="fullscreen" @click="toggleFullscreen"><AppIcon :name="fullscreen ? 'fullscreen-exit' : 'fullscreen'"/></button>
      <button v-pan-field class="accent-button rail-button" title="隐藏 UI（按 Esc 恢复）" aria-label="隐藏 UI（按 Esc 恢复）" @click="hideUI"><AppIcon name="eye-off"/></button>
      <button v-pan-field class="accent-button rail-button" title="重置" aria-label="重置" :disabled="state.busy" @click="resetWorkspace"><AppIcon name="reset" :size="25.5"/></button>

      <button v-pan-field class="accent-button rail-button" :class="{ active: helpOpen }" title="使用说明" aria-label="使用说明" :aria-expanded="helpOpen" @click="helpOpen = !helpOpen"><AppIcon name="info" :size="25.5"/></button>
    </nav>
    <SymbolEditor v-if="editingSymbol" :symbol="editingSymbol" :moving="movingSymbol===editingSymbol.id" @close="selectedSymbol=undefined;movingSymbol=undefined" @remove="symbols=symbols.filter(s=>s.id!==selectedSymbol);selectedSymbol=undefined;movingSymbol=undefined" @update="editSymbol" @move="movingSymbol=movingSymbol===editingSymbol.id?undefined:editingSymbol.id"/>
    <MapToolsPanel :sketch="sketch" @sketch="chooseSketch" @finish-drawing="mapView?.finishDrawing()" v-if="auxOpen" @finish="finishSymbols" :open="auxOpen" :mode="mode" :interaction="interaction" :measurement="measurement" @close="closeMapTools" @draw="chooseDraw" @measure="chooseMeasure" @symbol="chooseSymbol" @update="interaction={...interaction,...$event}" @clear="measurement=undefined;interaction={...interaction,mode:null};state.drawing=false"/>
    <div v-if="measurement||measurementError||interaction.mode" class="measurement-readout normal-glass" :class="{'below-drawing':state.drawing}" role="status"><span v-if="measurement">{{ formatMeasure(measurement.value,interaction.unit,measurement.kind==='area') }} · {{ measurement.method }}</span><span v-else-if="measurementError">{{ measurementError }}</span><span v-else>{{ interaction.mode==='distance'?'依次点击两点测量距离':interaction.mode==='area'?'绘制自定义范围测量面积':interaction.mode==='ruler'?'三维目视尺 · 拖动原点移动，点击 ↻ 旋转':'点击地图放置指示符号' }}</span><button class="icon-button compact" aria-label="结束地图工具" @click="closeMapTools"><AppIcon name="close" :size="14"/></button></div>
    <section v-if="basemapOpen" v-pan-field class="basemap-popover normal-glass" aria-label="底图图层"><header><h2>底图图层</h2><button class="icon-button compact" aria-label="关闭底图图层" @click="basemapOpen = false"><AppIcon name="close" :size="15"/></button></header><label v-pan-field class="accent-button"><input v-model="basemap" type="radio" value="standard" name="basemap"/>标准地图</label><label v-pan-field class="accent-button"><input v-model="basemap" type="radio" value="satellite" name="basemap"/>卫星地图</label></section>
    <section v-if="helpOpen" class="help-popover glass" aria-label="使用说明"><header><h2>开始一次空间探索</h2><button class="icon-button compact" aria-label="关闭使用说明" @click="helpOpen = false"><AppIcon name="close" :size="15"/></button></header><ol><li>在“文件”中管理图层、导入数据和制作专题图。</li><li>选择工具，在面板上方填写参数或查看结果。</li><li>输入设施名称，执行查询并核对地图。</li></ol><p>通过右上角头像配置模型 API；未配置时对话执行设施名称查询。</p><p>范围包含边界点。样例不代表真实设施。</p></section>
    <section class="map-readout" aria-label="任务消息与地图坐标">
      <div class="task-ticker" role="status"><AppIcon name="info" :size="16"/><span class="task-item task-message" :title="currentTask?.text" @animationiteration="cycleTask">{{ currentTask?.text || '工作区已就绪' }}</span></div>
      <div class="coordinate-row" aria-label="地图坐标"><span class="readout-crs">WGS84</span><span class="readout-coordinate">{{ coordinate }}</span><span class="readout-scale">比例尺 <b>{{ scale ? `1:${Math.min(999999999,Math.max(1,Math.round(scale)))}` : '—' }}</b></span></div>
    </section>
    <div v-if="notification" class="notification glass" role="status"><AppIcon name="check" :size="17"/>{{ notification }}</div>
    <div v-if="sessions.storageError.value" class="session-storage-error" role="alert">{{ sessions.storageError.value }}</div>
    <AttributeTable v-if="tableLayer" :open="true" :name="tableLayer.name" :features="tableFeatures" :selected="tableSelection" :loading="Boolean(layers.loading.value[tableLayer.id])" :error="layers.errors.value[tableLayer.id]" @close="tableId = undefined" @selection="selectAttributes" @retry="layers.load(tableLayer.id,true)"/>
    <ThematicDialog :snapshot="mapSnapshot" :capture-busy="captureBusy" :capture-error="captureError" @capture="captureMap" :open="thematicOpen" :legend="layers.legend.value" @close="thematicOpen=false"/>
    <ArtifactDialog :artifact="artifactOpen" @close="artifactOpen=undefined"/><ImportDialog :incoming="incomingFile" v-model="importOpen" @imported="imported"/>
  </main>
  <section v-if="locked" class="logged-out-screen"><AppIcon name="user" :size="42"/><h1>已登出本地工作会话</h1><p>模型配置已保存在用户数据库，登录原账号后可继续使用。</p><button class="primary-button" @click="enterWorkspace">进入本地工作区</button></section>
</template>
