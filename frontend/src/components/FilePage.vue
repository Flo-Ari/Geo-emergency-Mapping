<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {directoryPicker,saveResponse} from '../fileSaving'
import LayerSwatch from './LayerSwatch.vue'
import {demoAttributes} from '../demoLayers'
import { panField as vPanField } from '../directives/panField'
import AppIcon from './AppIcon.vue'
import LayerStyleEditor from './LayerStyleEditor.vue'
import type { WorkbenchState } from '../composables/useWorkbench'
import type { MapLayers } from '../composables/useMapLayers'
const props = defineProps<{ state: WorkbenchState; layers: MapLayers; mode: '2d' | '3d' }>()
const emit = defineEmits<{ fit: [number]; attributes: [number] }>()
const shown=computed(()=>props.layers.layers.value.filter(l=>l.group===props.layers.activeGroup.value))
const styleId=ref<number>()
const styleTarget=computed(()=>props.layers.layers.value.find(l=>l.id===styleId.value))
function layerType(layer:typeof props.layers.layers.value[number]){if(!layer)return 'other';return layer.geometry_type==='Text'?'text':layer.kind==='raster'?'raster':layer.kind==='terrain'?'terrain':['model','asset-model'].includes(layer.kind)?'model':layer.geometry_type?.includes('Line')?'line':layer.geometry_type?.includes('Polygon')||layer.kind==='buildings'?'polygon':layer.kind==='poi'||layer.geometry_type?.includes('Point')?'point':'other'}
const typeLabels={point:'点要素',line:'线要素',polygon:'面要素',text:'文字要素',raster:'遥感与栅格影像',terrain:'地形',model:'三维模型',other:'其他'}
const grouped=computed(()=>{const groups:{key:number;type:string;label:string;items:typeof shown.value}[]=[];for(const layer of shown.value){const type=layerType(layer),last=groups.at(-1);if(last?.type===type)last.items.push(layer);else groups.push({key:layer.id,type,label:typeLabels[type],items:[layer]})}return groups})
const labelError=ref('')
async function labels(id:number){try{await props.layers.addLabels(id);labelError.value=''}catch(e){labelError.value=(e as Error).message}}
const selection=ref<number[]>([])
const allSelected=computed(()=>shown.value.length>0&&shown.value.every(l=>selection.value.includes(l.id)))
watch(()=>props.layers.activeGroup.value,()=>selection.value=[])
function selectAll(checked:boolean){selection.value=checked?shown.value.map(l=>l.id):[]}
function removeSelected(){for(const id of selection.value)props.layers.remove(id);selection.value=[]}
const displaySelection=computed(()=>shown.value.filter(l=>selection.value.includes(l.id)&&!(l.kind==='terrain'&&props.mode==='2d')))
function showSelected(){for(const layer of displaySelection.value)props.layers.setVisible(layer.id,true)}
const dragged=ref<number>()
function drop(event:DragEvent,id:number){event.preventDefault();if(dragged.value!==undefined)props.layers.reorder(dragged.value,id);dragged.value=undefined}
const menu = ref<{ id: number; x: number; y: number }>()
const renaming = ref(false), name = ref(''), target = ref(0)
function openMenu(event: MouseEvent, id: number) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  menu.value = menu.value?.id === id ? undefined : { id, x: rect.right + 8, y: Math.min(rect.top, window.innerHeight - 170) }
}
function rename() { target.value = menu.value!.id; name.value = props.layers.layers.value.find(l => l.id === target.value)?.name ?? ''; menu.value = undefined; renaming.value = true }
function save() { if(!renaming.value)return;if(name.value.trim())props.layers.rename(target.value,name.value);renaming.value=false }
async function download(){const id=menu.value!.id;menu.value=undefined;const layer=props.layers.layers.value.find(l=>l.id===id)!;try{const picker=directoryPicker();if(!picker)throw new Error('此浏览器不支持选择保存文件夹');const folder=await picker.call(window,{id:'layer-download',mode:'readwrite'});const local=props.layers.localCollection(id);const response=local?new Response(JSON.stringify(local)):id===-2||id===-3?new Response(JSON.stringify({type:'FeatureCollection',features:demoAttributes(id)})):await fetch(id<=-10000?`/api/workspace/layers/${-id-10000}/download`:id===-4?'/api/administrative/download':`/api/layers/${id}/download`);if(!response.ok)throw new Error('下载失败');const ext=layer.format==='GeoTIFF'?'tif':layer.format==='GeoJSON'?'geojson':layer.format.toLowerCase();await saveResponse(folder,`${layer.name}.${ext}`,response)}catch(e){if((e as Error).name!=='AbortError')labelError.value=(e as Error).message}}
function outside(event: PointerEvent) { if (!(event.target as HTMLElement).closest('.layer-menu,.layer-more')) menu.value = undefined }
function escape(event: KeyboardEvent) { if (event.key === 'Escape') menu.value = undefined }
onMounted(() => { document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape) })
onBeforeUnmount(() => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape) })
</script>
<template>
  <div class="file-page">
    <div class="file-layers-heading"><AppIcon name="layers" :size="15"/><h3>数据图层</h3><div class="layer-tabs" role="tablist" aria-label="图层分类"><button v-for="tab in (['user','default','third_party'] as const)" :key="tab" role="tab" :aria-selected="layers.activeGroup.value===tab" @click="layers.activeGroup.value=tab">{{ tab==='default'?'默认':tab==='user'?'用户':'第三方' }}</button></div></div>
    <div class="layer-bulk"><label><input type="checkbox" :checked="allSelected" :indeterminate="selection.length>0&&!allSelected" aria-label="全选当前分类图层" @change="selectAll(($event.target as HTMLInputElement).checked)"/>全选</label><button v-pan-field class="accent-button" :disabled="!displaySelection.length" aria-label="显示所选图层" @click="showSelected"><AppIcon name="eye" :size="13"/>显示</button><button class="secondary-button" :disabled="!selection.length" @click="removeSelected">移除所选{{ selection.length?`（${selection.length}）`:'' }}</button></div>
    <div class="file-layer-list" role="region" aria-label="当前分类图层列表">
    <details v-for="section in grouped" :key="section.key" class="layer-type-group" open><summary>{{ section.label }}</summary>
    <div v-for="layer in section.items" :key="layer.id" v-pan-field class="layer-capsule" draggable="true" title="拖动调整顺序，上方图层覆盖下方图层" @dragstart="dragged=layer.id; $event.dataTransfer?.setData('text/plain',String(layer.id))" @dragover.prevent @drop="drop($event,layer.id)" @dragend="dragged=undefined" :class="[{'layer-dragging':dragged===layer.id},layer.kind === 'terrain' && mode === '2d' ? 'terrain-inactive' : 'accent-button']">
      <input v-model="selection" type="checkbox" class="layer-select" :value="layer.id" :aria-label="`选择图层 ${layer.name}`" @click.stop/><button class="icon-button compact layer-visibility frameless-button" :aria-label="`${layer.visible?'隐藏':'显示'}图层 ${layer.name}`" :aria-pressed="layer.visible" :disabled="layer.kind==='terrain'&&mode==='2d'" @click="layers.setVisible(layer.id,!layer.visible)"><AppIcon :name="layer.visible?'eye':'eye-off'" :size="17"/></button><button v-if="['point','line','polygon','text'].includes(layerType(layer))" class="layer-edit secondary-button" :aria-label="`编辑图层 ${layer.name}`" @click="styleId=layer.id"><LayerSwatch :kind="layerType(layer)" :style="layer.style"/></button><div class="visibility-toggle layer-name"><input v-if="renaming&&target===layer.id" v-model="name" class="inline-layer-name" :aria-label="`重命名 ${layer.name}`" autofocus @vue:mounted="({el}:any)=>el.focus()" @keydown.enter.prevent="save" @keydown.esc.stop="renaming=false" @blur="save" @pointerdown.stop @dragstart.prevent/><span v-else :title="layer.source">{{ layer.name }}</span></div><small class="layer-format">{{ layer.format }}</small><button class="icon-button compact layer-more" :aria-label="`管理图层 ${layer.name}`" aria-haspopup="menu" :aria-expanded="menu?.id === layer.id" @click.stop="openMenu($event,layer.id)"><AppIcon name="more" :size="18"/></button>
    </div>
    </details><p v-if="labelError" class="inline-error">{{ labelError }}</p>
    <p v-if="state.connecting" class="empty-hint" role="status">正在读取数据图层…</p><p v-else-if="!shown.length" class="empty-hint">此分类暂无图层。</p>
    <p v-if="layers.errors.value[0]" class="inline-error">{{ layers.errors.value[0] }}</p>
    </div>
  </div>
  <Teleport to="body"><div v-if="menu" class="layer-menu session-menu" role="menu" aria-label="图层操作" :style="{ left: `${menu.x}px`, top: `${menu.y}px` }"><button v-if="menu.id !== -1" role="menuitem" @click="emit('fit',menu.id); menu = undefined">缩放到图层</button><button v-if="menu.id !== -1" role="menuitem" @click="emit('attributes',menu.id); menu = undefined">打开属性表</button><button role="menuitem" @click="download">下载</button><button role="menuitem" @click="rename">重命名</button><button role="menuitem" class="danger-action" @click="layers.remove(menu.id); menu = undefined">移除图层</button></div></Teleport>
  <LayerStyleEditor v-if="styleTarget" :name="styleTarget.name" :kind="layerType(styleTarget)" :value="styleTarget.style" :has-labels="layers.layers.value.some(l=>l.annotation_source===styleTarget!.id&&l.visible)" @close="styleId=undefined" @change="layers.setStyle(styleTarget!.id,$event)" @labels="labels(styleTarget!.id)"/>
</template>
