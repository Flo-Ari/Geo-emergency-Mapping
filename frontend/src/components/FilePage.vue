<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElDialog } from 'element-plus'
import { panField as vPanField } from '../directives/panField'
import AppIcon from './AppIcon.vue'
import type { WorkbenchState } from '../composables/useWorkbench'
import type { MapLayers } from '../composables/useMapLayers'
const props = defineProps<{ state: WorkbenchState; layers: MapLayers; mode: '2d' | '3d' }>()
const emit = defineEmits<{ import: []; export: []; fit: [number]; attributes: [number] }>()
const shown=computed(()=>props.layers.layers.value.filter(l=>l.group===props.layers.activeGroup.value))
const selection=ref<number[]>([])
const allSelected=computed(()=>shown.value.length>0&&shown.value.every(l=>selection.value.includes(l.id)))
watch(()=>props.layers.activeGroup.value,()=>selection.value=[])
function selectAll(checked:boolean){selection.value=checked?shown.value.map(l=>l.id):[]}
function removeSelected(){for(const id of selection.value)props.layers.remove(id);selection.value=[]}
const dragged=ref<number>()
function drop(event:DragEvent,id:number){event.preventDefault();if(dragged.value!==undefined)props.layers.reorder(dragged.value,id);dragged.value=undefined}
const menu = ref<{ id: number; x: number; y: number }>()
const renaming = ref(false), name = ref(''), target = ref(0)
function openMenu(event: MouseEvent, id: number) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  menu.value = menu.value?.id === id ? undefined : { id, x: rect.right + 8, y: Math.min(rect.top, window.innerHeight - 170) }
}
function rename() { target.value = menu.value!.id; name.value = props.layers.layers.value.find(l => l.id === target.value)?.name ?? ''; menu.value = undefined; renaming.value = true }
function save() { if (name.value.trim()) { props.layers.rename(target.value, name.value); renaming.value = false } }
function outside(event: PointerEvent) { if (!(event.target as HTMLElement).closest('.layer-menu,.layer-more')) menu.value = undefined }
function escape(event: KeyboardEvent) { if (event.key === 'Escape') menu.value = undefined }
onMounted(() => { document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape) })
onBeforeUnmount(() => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape) })
</script>
<template>
  <div class="file-page">
    <div class="file-actions">
      <button v-pan-field class="file-action flow-glass" @click="emit('import')"><AppIcon name="upload" :size="18"/><span>导入数据</span></button>
      <button v-pan-field class="file-action flow-glass"  @click="emit('export')"><AppIcon name="download" :size="18"/><span>专题图导出</span></button>
    </div>
    <div class="file-layers-heading"><AppIcon name="layers" :size="15"/><h3>数据图层</h3><div class="layer-tabs" role="tablist" aria-label="图层分类"><button v-for="tab in (['default','user','third_party'] as const)" :key="tab" role="tab" :aria-selected="layers.activeGroup.value===tab" @click="layers.activeGroup.value=tab">{{ tab==='default'?'默认':tab==='user'?'用户':'第三方' }}</button></div></div>
    <div class="layer-bulk"><label><input type="checkbox" :checked="allSelected" :indeterminate="selection.length>0&&!allSelected" aria-label="全选当前分类图层" @change="selectAll(($event.target as HTMLInputElement).checked)"/>全选</label><button class="secondary-button" :disabled="!selection.length" @click="removeSelected">移除所选{{ selection.length?`（${selection.length}）`:'' }}</button></div>
    <div class="file-layer-list" role="region" aria-label="当前分类图层列表">
    <div v-for="layer in shown" :key="layer.id" v-pan-field class="layer-capsule" draggable="true" @dragstart="dragged=layer.id; $event.dataTransfer?.setData('text/plain',String(layer.id))" @dragover.prevent @drop="drop($event,layer.id)" @dragend="dragged=undefined" :class="[{'layer-dragging':dragged===layer.id},layer.kind === 'terrain' && mode === '2d' ? 'terrain-inactive' : 'flow-glass']">
      <input v-model="selection" type="checkbox" class="layer-select" :value="layer.id" :aria-label="`选择图层 ${layer.name}`" @click.stop/><label class="visibility-toggle"><input type="checkbox" role="switch" :aria-label="`显示图层 ${layer.name}`" :disabled="layer.kind === 'terrain' && mode === '2d'" :checked="layer.visible" @change="layers.setVisible(layer.id,($event.target as HTMLInputElement).checked)"/><AppIcon :name="layer.kind === 'vector' || layer.kind === 'raster' ? 'layers' : layer.kind === 'file' ? 'folder' : layer.kind === 'poi' ? 'poi' : layer.kind === 'terrain' ? 'terrain' : layer.kind === 'buildings' ? 'building' : 'model'" :size="17"/><span :title="layer.source">{{ layer.name }}</span></label>
      <a v-if="layer.id<=-10000" class="layer-download" :href="`/api/workspace/layers/${-layer.id-10000}/download`" :aria-label="`下载图层 ${layer.name}`" title="下载数据"><AppIcon name="download" :size="13"/></a><small class="layer-format">{{ layer.format }}</small><button class="icon-button compact layer-more" :aria-label="`管理图层 ${layer.name}`" aria-haspopup="menu" :aria-expanded="menu?.id === layer.id" @click.stop="openMenu($event,layer.id)"><AppIcon name="more" :size="18"/></button>
    </div>
    <p v-if="state.connecting" class="empty-hint" role="status">正在读取数据图层…</p><p v-else-if="!shown.length" class="empty-hint">此分类暂无图层。</p>
    <p v-if="layers.errors.value[0]" class="inline-error">{{ layers.errors.value[0] }}</p>
    </div>
  </div>
  <Teleport to="body"><div v-if="menu" class="layer-menu session-menu" role="menu" aria-label="图层操作" :style="{ left: `${menu.x}px`, top: `${menu.y}px` }"><button v-if="menu.id !== -1" role="menuitem" @click="emit('fit',menu.id); menu = undefined">缩放到图层</button><button v-if="menu.id !== -1" role="menuitem" @click="emit('attributes',menu.id); menu = undefined">打开属性表</button><button role="menuitem" @click="rename">重命名</button><button role="menuitem" class="danger-action" @click="layers.remove(menu.id); menu = undefined">移除图层</button></div></Teleport>
  <ElDialog v-model="renaming" title="重命名图层" width="360px"><form class="session-edit-form" @submit.prevent="save"><label for="layer-name">图层名称</label><input id="layer-name" v-model="name" maxlength="120" required/><div class="dialog-actions"><button class="secondary-button" type="button" @click="renaming = false">取消</button><button class="primary-button" type="submit">保存</button></div></form></ElDialog>
</template>
