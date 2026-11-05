<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { ElDialog } from 'element-plus'
import { panField as vPanField } from '../directives/panField'
import AppIcon from './AppIcon.vue'
import ThematicColor from './ThematicColor.vue'
import ThematicTextStyle from './ThematicTextStyle.vue'
import ThematicMapFrame from './ThematicMapFrame.vue'
import { defaultThematic, renderThematic, sceneFeatures, type ThematicOptions, type ThematicScene, type Bounds } from '../thematic'
import { defaultWidgets, defaultMapBox, exportFormats, transformBox, type Decoration, type ExportFormat, type WidgetBox } from '../thematicLayout'
import { directoryPicker, type SaveDirectory } from '../fileSaving'
import { saveThematic } from '../thematicExport'
import type { POI, Region } from '../types/spatial'
const props=defineProps<{open:boolean;features:POI[];bounds:Bounds;region?:Region;selected:number[];source:string;scene?:ThematicScene}>()
const emit=defineEmits<{close:[]}>()
const options=reactive<ThematicOptions>(structuredClone(defaultThematic)),canvas=ref<HTMLCanvasElement>(),paper=ref<HTMLElement>(),busy=ref(false),saving=ref(false),error=ref(''),ready=ref(false),saved=ref('')
const expanded=ref(false),pickingFolder=ref(false)
const format=ref<ExportFormat>('png'),directory=shallowRef<SaveDirectory>(),active=ref<Decoration>('legend')
const decorations:Record<Decoration,string>={map:'地图',title:'标题',subtitle:'副标题',footer:'底部文字',legend:'图例',north:'指北针',scale:'比例尺'}
const canExport=computed(()=>ready.value&&!busy.value&&!saving.value&&!pickingFolder.value&&Boolean(directory.value))
function isVisible(kind:Decoration){return options.visible[kind]}
const activeBox=computed(()=>options.widgets[active.value])
let controller:AbortController|undefined,timer:ReturnType<typeof setTimeout>|undefined,version=0,locationVersion=0,repaint:((options:ThematicOptions)=>void)|undefined
let drag:{kind:Decoration;box:WidgetBox;x:number;y:number;width:number;height:number;resize:boolean}|undefined
async function preview(){
 const current=++version;controller?.abort();controller=new AbortController();await nextTick()
 if(!canvas.value||!props.open)return
 busy.value=true;ready.value=false;error.value=''
 try{
  const result=await renderThematic(canvas.value,props.features,props.bounds,props.region,props.selected,structuredClonePlain(),controller.signal,props.scene)
  if(current===version){repaint=result.repaint;repaint(options);ready.value=true}
 }catch(e){if(current===version&&(e as Error).name!=='AbortError')error.value=(e as Error).message}
 finally{if(current===version)busy.value=false}
}
function structuredClonePlain():ThematicOptions{return JSON.parse(JSON.stringify(options))}
function schedulePreview(){clearTimeout(timer);ready.value=false;controller?.abort();timer=setTimeout(preview,180)}
watch(()=>props.open,open=>{locationVersion++;pickingFolder.value=false;if(open){directory.value=undefined;options.dataSource=props.source;options.extent=props.features.length||sceneFeatures(props.scene).length?'features':'view';saved.value='';schedulePreview()}else{controller?.abort();version++;clearTimeout(timer);busy.value=false;drag=undefined;expanded.value=false}})
watch(()=>[options.layout,options.extent,options.basemap,options.pointSize,options.labels,options.symbols],()=>{if(props.open)schedulePreview()})
watch(()=>options.layout,layout=>{options.widgets.map=defaultMapBox(layout)})
watch(options,()=>{saved.value='';if(props.open&&ready.value)repaint?.(options)})
function boxStyle(kind:Decoration){const box=options.widgets[kind];return {left:`${box.x*100}%`,top:`${box.y*100}%`,width:`${box.width*100}%`,height:`${box.height*100}%`}}
function begin(event:PointerEvent,kind:Decoration,resize=false){
 if(!ready.value||event.button!==0||!paper.value)return
 active.value=kind
 const rect=paper.value.getBoundingClientRect()
 drag={kind,box:{...options.widgets[kind]},x:event.clientX,y:event.clientY,width:rect.width,height:rect.height,resize}
 ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}
function move(event:PointerEvent){if(drag)options.widgets[drag.kind]=transformBox(drag.box,(event.clientX-drag.x)/drag.width,(event.clientY-drag.y)/drag.height,drag.resize)}
function end(){drag=undefined}
function nudge(event:KeyboardEvent,kind:Decoration){
 const directions:Record<string,[number,number]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]},d=directions[event.key]
 if(!d)return
 event.preventDefault();active.value=kind;options.widgets[kind]=transformBox(options.widgets[kind],d[0]*.005,d[1]*.005,event.shiftKey)
}
function resetPosition(){options.widgets[active.value]=active.value==='map'?defaultMapBox(options.layout):{...defaultWidgets[active.value]}}
async function chooseDirectory(){
 error.value='';const picker=directoryPicker()
 if(!picker){error.value='当前浏览器不支持选择导出文件夹，无法导出。请使用支持文件夹选择的桌面浏览器。';return}
 const current=++locationVersion;pickingFolder.value=true
 try{const folder=await picker.call(window,{id:'thematic-export',mode:'readwrite'});if(current===locationVersion&&props.open)directory.value=folder}catch(e){if(current===locationVersion&&(e as Error).name!=='AbortError')error.value='无法选择文件夹，请检查浏览器的文件访问权限。'}finally{if(current===locationVersion)pickingFolder.value=false}
}
async function download(){
 if(!canvas.value||!canExport.value||!directory.value)return
 saving.value=true;error.value='';saved.value=''
 try{const result=await saveThematic(canvas.value,format.value,options.title,directory.value);saved.value=`已保存至 ${result.folder} / ${result.name}`}
 catch(e){error.value=(e as Error).message}finally{saving.value=false}
}
function escapePreview(event:KeyboardEvent){if(props.open&&expanded.value&&event.key==='Escape'){event.preventDefault();event.stopImmediatePropagation();expanded.value=false}}
onMounted(()=>document.addEventListener('keydown',escapePreview,true))
onBeforeUnmount(()=>{controller?.abort();clearTimeout(timer);document.removeEventListener('keydown',escapePreview,true)})
</script>
<template>
 <ElDialog :model-value="open" title="专题图设置" :width="expanded ? 'calc(100vw - 32px)' : 'min(1240px,calc(100vw - 60px))'" :top="expanded ? '2vh' : '5vh'" class="thematic-dialog" :class="{'preview-expanded':expanded}" :close-on-press-escape="!expanded" @update:model-value="!$event&&emit('close')">
  <div class="thematic-layout">
   <form class="thematic-sidebar" @submit.prevent="download"><div class="thematic-options">
    <details open class="thematic-section"><summary>标题</summary><div class="map-decorations"><label><input v-model="options.visible.title" type="checkbox" aria-label="是否显示标题"/>是否显示</label></div><label class="sr-only" for="map-title">专题图标题</label><input id="map-title" v-model="options.title" maxlength="80" @focus="active='title'"/><ThematicTextStyle v-model="options.textStyles.title" v-model:box="options.widgets.title" label="标题"/></details>
    <details class="thematic-section"><summary>副标题</summary><div class="map-decorations"><label><input v-model="options.visible.subtitle" type="checkbox" aria-label="是否显示副标题"/>是否显示</label></div><label class="sr-only" for="map-subtitle">副标题</label><input id="map-subtitle" v-model="options.subtitle" maxlength="120" @focus="active='subtitle'"/><ThematicTextStyle v-model="options.textStyles.subtitle" v-model:box="options.widgets.subtitle" label="副标题"/></details>
    <details class="thematic-section"><summary>地图</summary><div class="map-decorations"><label><input v-model="options.visible.map" type="checkbox" aria-label="是否显示地图"/>是否显示</label></div><ThematicMapFrame v-model="options.widgets.map" @focusin="active='map'"/><small class="field-hint">拖动地图框调整位置，右下角调整大小；以中心等比裁剪，不拉伸地图。</small></details>
    <details class="thematic-section"><summary>版式与底图</summary><div class="thematic-field-pair"><label>版式<select v-model="options.layout" aria-label="版式"><option value="landscape">横向 · 3:2</option><option value="portrait">纵向 · 32:45</option></select></label><label>底图<select v-model="options.basemap" aria-label="专题图底图"><option value="standard">标准地图</option><option value="satellite">卫星地图</option><option value="none">无底图</option></select></label></div></details>
    <details class="thematic-section"><summary>制图范围</summary><label class="sr-only" for="map-extent">制图范围</label><select id="map-extent" v-model="options.extent"><option value="features" :disabled="!features.length&&!sceneFeatures(scene).length">可见要素范围</option><option value="view">当前地图视野</option><option value="region" :disabled="!region">已选地图范围</option></select></details>
    <details class="thematic-section"><summary>要素符号</summary><div class="map-decorations"><label><input v-model="options.symbols" type="checkbox" aria-label="是否显示要素符号"/>是否显示</label></div><label for="map-point-size">点位大小</label><input id="map-point-size" v-model.number="options.pointSize" type="range" min="3" max="14"/><div class="map-decorations"><label><input v-model="options.labels" type="checkbox"/>要素名称</label></div></details>
    <details class="thematic-section"><summary>图例</summary><div class="map-decorations"><label><input v-model="options.visible.legend" type="checkbox" aria-label="是否显示图例"/>是否显示</label></div>
     <label>字体<select v-model="options.legendFont" aria-label="图例字体"><option value='"Microsoft YaHei",sans-serif'>微软雅黑 / 黑体</option><option value='SimSun,"Noto Serif CJK SC",serif'>宋体 / 衬线体</option><option value='Arial,sans-serif'>Arial</option><option value='monospace'>等宽字体</option></select></label>
     <div class="thematic-field-pair"><label>字号<input v-model.number="options.legendFontSize" aria-label="图例字号" type="number" min="10" max="72"/></label><label>行数<input v-model.number="options.legendRows" aria-label="图例行数" type="number" min="1" max="30"/></label><label>列数<input v-model.number="options.legendColumns" aria-label="图例列数" type="number" min="1" max="10"/></label></div>
     <ThematicColor v-model="options.legendBackground" label="图例背景"/><small class="field-hint">行列不足时自动增加行数，确保完整列出图例。</small>
    </details>
    <details class="thematic-section"><summary>指北针</summary><div class="map-decorations"><label><input v-model="options.visible.north" type="checkbox" aria-label="是否显示指北针"/>是否显示</label></div><label>样式<select v-model="options.northStyle" aria-label="指北针样式"><option value="arrow">经典箭头</option><option value="compass">罗盘</option><option value="minimal">简约线形</option></select></label></details>
    <details class="thematic-section"><summary>比例尺</summary><div class="map-decorations"><label><input v-model="options.visible.scale" type="checkbox" aria-label="是否显示比例尺"/>是否显示</label></div><label>样式<select v-model="options.scaleStyle" aria-label="比例尺样式"><option value="line">单线刻度</option><option value="blocks">黑白分段</option><option value="double">双线刻度</option></select></label><ThematicColor v-model="options.scaleBackground" label="比例尺背景"/></details>
    <details class="thematic-section"><summary>底部文字</summary><div class="map-decorations"><label><input v-model="options.visible.footer" type="checkbox" aria-label="是否显示底部文字"/>是否显示</label></div><label>制图者<input v-model="options.author" maxlength="80" aria-label="制图者"/></label><label>日期<input v-model="options.footerDate" maxlength="80" aria-label="制图日期"/></label><label>数据来源<input v-model="options.dataSource" maxlength="400" aria-label="专题图数据来源"/></label><label>底部说明<input v-model="options.footerText" maxlength="240" aria-label="地图底部说明"/></label><ThematicTextStyle v-model="options.textStyles.footer" v-model:box="options.widgets.footer" label="底部文字"/><small class="field-hint">底图来源署名随所选底图自动保留。</small></details>
    <details open class="thematic-section"><summary>导出设置</summary><div class="export-controls"><label>文件类型<select v-model="format" aria-label="导出文件类型"><option v-for="(item,key) in exportFormats" :key="key" :value="key">{{ item.label }}</option></select></label><div class="export-location"><span>导出位置</span><button v-pan-field class="secondary-button flow-glass" type="button" :disabled="saving||pickingFolder" @click="chooseDirectory">{{ pickingFolder?'选择中…':'选择文件夹' }}</button></div><small>{{ directory?.name || '请先选择导出文件夹' }}<button v-if="directory" class="text-button" type="button" :disabled="saving" @click="directory=undefined">清除位置</button></small><button class="primary-button" type="submit" :disabled="!canExport" :title="!directory ? '请先选择导出文件夹' : '保存专题图至已选文件夹'">{{ saving?'正在保存…':`导出专题图 ${format.toUpperCase()}` }}</button></div></details></div>
   </form>
   <section class="thematic-preview" aria-label="专题图预览">
    <div class="thematic-editor-heading"><strong>版面预览</strong><span>拖动地图或元素移动 · 右下角缩放</span><button v-pan-field class="secondary-button flow-glass preview-zoom" type="button" :aria-label="expanded?'退出放大预览':'放大版面预览'" :title="expanded?'退出放大预览（Esc）':'放大版面预览'" @click="expanded=!expanded"><AppIcon :name="expanded?'fullscreen-exit':'fullscreen'" :size="16"/>{{ expanded?'还原':'放大' }}</button></div>
    <div class="thematic-paper-stage"><div ref="paper" class="thematic-paper" :class="{ 'is-rendering':!ready }" :style="{aspectRatio:options.layout==='landscape'?'3 / 2':'1280 / 1800'}"><canvas ref="canvas" aria-label="专题图画布"></canvas>
     <div v-if="ready" class="decoration-overlay"><template v-for="(label,kind) in decorations" :key="kind"><div v-if="isVisible(kind)" class="decoration-handle" :class="{active:active===kind}" :style="boxStyle(kind)" role="button" tabindex="0" :aria-label="`调整${label}位置与大小`" @pointerdown.stop.prevent="begin($event,kind)" @pointermove="move" @pointerup="end" @pointercancel="end" @keydown="nudge($event,kind)"><span class="decoration-label">{{ label }}</span><button type="button" class="decoration-resize" :aria-label="`缩放${label}`" @pointerdown.stop.prevent="begin($event,kind,true)" @pointermove.stop="move" @pointerup.stop="end" @pointercancel="end"></button></div></template></div>
    </div></div>
    <div class="decoration-status"><span>{{ decorations[active] }} · {{ Math.round(activeBox.width*100) }}% × {{ Math.round(activeBox.height*100) }}%</span><button type="button" class="secondary-button" @click="resetPosition">重置位置与大小</button></div>
    <p class="field-hint">可用方向键微调位置，Shift + 方向键调整大小。地图等比裁剪，比例尺按地图框尺寸重算距离。</p>
    <p v-if="busy" role="status">正在绘制专题图…</p><p v-if="saved" role="status" class="export-success">{{ saved }}</p><p v-if="error" class="inline-error" role="alert">{{ error }}<button v-if="!ready&&!busy" class="secondary-button" @click="preview">重试</button></p>
   </section>
  </div>
 </ElDialog>
</template>
