<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, errorMessage } from '../api/client'
import type { MapLayers } from '../composables/useMapLayers'
import type { FetchRange } from '../types/fetch'
import { panField as vPanField } from '../directives/panField'
import AppIcon from './AppIcon.vue'
interface Node {code:string;name:string;level:string;children?:Node[]}
const props=defineProps<{kind:'custom'|'china';layers:MapLayers;selection?:FetchRange}>()
const emit=defineEmits<{close:[];draw:[];choose:[FetchRange]}>()
const dialog=ref<HTMLElement>(),previousFocus=document.activeElement as HTMLElement|null
function keyboard(event:KeyboardEvent){if(event.key==='Escape'){event.stopPropagation();emit('close')}if(event.key==='Tab'){const items=dialog.value?.querySelectorAll<HTMLElement>('button:not(:disabled),input:not(:disabled),select:not(:disabled)');if(!items?.length)return;const first=items[0]!,last=items[items.length-1]!;if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus()}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus()}}}
onBeforeUnmount(()=>previousFocus?.focus())
const tree=ref<Node>(),province=ref('42'),city=ref('4201'),checked=ref<Record<string,string>>({}),custom=ref<number>(),busy=ref(false),error=ref(''),search=ref('')
const provinceNode=computed(()=>tree.value?.children?.find(n=>n.code===province.value))
const cityNode=computed(()=>provinceNode.value?.children?.find(n=>n.code===city.value))
const counties=computed(()=>cityNode.value?.children?.filter(n=>!search.value||n.name.includes(search.value)||n.code.includes(search.value))??[])
function changeProvince(){city.value=provinceNode.value?.children?.[0]?.code??'';search.value=''}
function toggle(node:Node){if(checked.value[node.code])delete checked.value[node.code];else checked.value[node.code]=node.name}
async function confirm(){
  busy.value=true;error.value=''
  try{
    if(props.kind==='china'){
      if(!Object.keys(checked.value).length)throw new Error('请至少选择一个行政区域。')
      emit('choose',{label:Object.values(checked.value).join('、'),codes:Object.keys(checked.value)})
    }else{
      if(custom.value===undefined)throw new Error('请选择一个范围图层，或在地图中绘制。')
      if(custom.value===-4){emit('choose',{label:'2026中国行政区划',codes:['CN']});emit('close');return}
      emit('choose',{label:props.layers.layers.value.find(l=>l.id===custom.value)?.name??'自定义范围',layer_id:-custom.value-10000})
    }
    emit('close')
  }catch(e){error.value=errorMessage(e)}finally{busy.value=false}
}
onMounted(async()=>{dialog.value?.focus();if(props.kind==='china'){busy.value=true;try{tree.value=await api.administrativeTree();if(props.selection?.codes){const names=new Map<string,string>();const walk=(n:Node)=>{names.set(n.code,n.name);n.children?.forEach(walk)};walk(tree.value!);for(const code of props.selection.codes)if(names.has(code))checked.value[code]=names.get(code)!}}catch(e){error.value=errorMessage(e)}finally{busy.value=false}}})
</script>
<template>
  <div class="range-picker-backdrop" @wheel.stop @click.self="emit('close')">
    <section ref="dialog" tabindex="-1" class="range-picker normal-glass" role="dialog" aria-modal="true" :aria-label="kind==='custom'?'自定义范围':'中国区县'" @keydown="keyboard">
      <header><h3>{{ kind==='custom'?'自定义范围':'中国区县' }}</h3><button class="icon-button compact" aria-label="关闭范围选择" @click="emit('close')"><AppIcon name="close" :size="17"/></button></header>
      <div class="range-picker-content">
        <template v-if="kind==='custom'">
          <p class="field-hint">选择面图层中的全部面要素作为裁剪范围。</p>
          <label v-for="layer in layers.rangeLayers.value" :key="layer.id" class="range-option"><input v-model="custom" type="radio" name="custom-range" :value="layer.id"/>{{ layer.name }}<small>GeoJSON</small></label>
          <p v-if="!layers.rangeLayers.value.length" class="empty-hint">还没有范围图层，请先绘制或导入面数据。</p>
          <button v-pan-field class="secondary-button accent-button range-draw" @click="emit('draw');emit('close')"><AppIcon name="polygon" :size="17"/>绘制范围</button>
        </template>
        <template v-else-if="tree">
          <p class="field-hint">区、县为同一级。可选择全国、省、市或一个及多个区县，边界来自项目本地数据。</p>
          <label class="range-option"><input type="checkbox" :checked="!!checked.CN" @change="toggle(tree)"/>中国 · 全国范围</label>
          <label class="fetch-field">省 / 自治区 / 直辖市<AppSelect v-model="province" aria-label="行政区省份" @change="changeProvince"><option v-for="node in tree.children" :key="node.code" :value="node.code">{{ node.name }}</option></AppSelect></label>
          <label v-if="provinceNode" class="range-option"><input type="checkbox" :checked="!!checked[provinceNode.code]" @change="toggle(provinceNode)"/>{{ provinceNode.name }} · 全省范围</label>
          <label class="fetch-field">市 / 地区<AppSelect v-model="city" aria-label="行政区城市" @change="search='' "><option v-for="node in provinceNode?.children" :key="node.code" :value="node.code">{{ node.name }}</option></AppSelect></label>
          <label v-if="cityNode" class="range-option"><input type="checkbox" :checked="!!checked[cityNode.code]" @change="toggle(cityNode)"/>{{ cityNode.name }} · 全市范围</label>
          <input v-model="search" class="county-search" placeholder="筛选区 / 县名称或代码" aria-label="筛选区县"/>
          <div class="county-options"><label v-for="node in counties" :key="node.code" class="range-option"><input type="checkbox" :checked="!!checked[node.code]" @change="toggle(node)"/><span>{{ node.name }}</span><small>{{ node.code }}</small></label></div>
          <div v-if="Object.keys(checked).length" class="selected-ranges"><button v-for="(name,code) in checked" :key="code" :aria-label="`移除范围 ${name}`" @click="delete checked[code]">{{ name }} ×</button></div>
        </template>
        <p v-if="busy" class="empty-hint" role="status">正在读取范围…</p><p v-if="error" class="inline-error" role="alert">{{ error }}</p>
      </div>
      <footer><span>{{ kind==='china'?`已选 ${Object.keys(checked).length} 个区域`:'使用 WGS84 经纬度' }}</span><button class="primary-button" :disabled="busy || (kind==='china'?!Object.keys(checked).length:custom===undefined)" @click="confirm">使用此范围</button></footer>
    </section>
  </div>
</template>
