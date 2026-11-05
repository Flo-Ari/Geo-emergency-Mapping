<script setup lang="ts">
import { isSendKey } from '../chatInput'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { panField as vPanField } from '../directives/panField'
import { attachmentAccept, readAttachment, type ChatAttachment } from '../attachments'
import AppIcon from './AppIcon.vue'
import FetchPanel from './FetchPanel.vue'
import FilePage from './FilePage.vue'
import SessionRail from './SessionRail.vue'
import type { MapLayers } from '../composables/useMapLayers'
import type { SessionManager, ThinkingEffort } from '../composables/useChatSessions'
import ResultsPanel from './ResultsPanel.vue'
import type { WorkbenchState } from '../composables/useWorkbench'
import type { ChatMessage, PanelView } from '../types/workspace'
import type { FetchRange } from '../types/fetch'
import type { POI } from '../types/spatial'
const props = defineProps<{ fetchRange?:FetchRange; state: WorkbenchState; vertices: number; activeView: PanelView; page: number; totalPages: number; messages: ChatMessage[]; sessions: SessionManager; agentBusy: boolean; modelConnected: boolean; layers: MapLayers; mode: '2d'|'3d' }>()
const emit = defineEmits<{
  query: []; search: [string, ChatAttachment[]]; draw: []; view: [PanelView]; import: []; export: []; page: [number]; select: [POI]; fit: [number]; attributes: [number]; fetchDraw: []; fetchRange:[FetchRange]; acquired:[];
}>()
const composerInput=ref<HTMLTextAreaElement>()
function resizeComposer(){const el=composerInput.value;if(el){el.style.height='auto';el.style.height=`${Math.max(40,Math.min(150,el.scrollHeight))}px`}}
function composerKeydown(event:KeyboardEvent){if(isSendKey(event)){event.preventDefault();if(!event.repeat)search()}}
const input = ref(''), attachments=ref<ChatAttachment[]>([]), attachmentError=ref(''), fileInput=ref<HTMLInputElement>(), dragging=ref(false), reading=ref(false)
watch(input,async()=>{await nextTick();resizeComposer()})
async function addFiles(files:FileList|null) {
  if(!files||props.agentBusy||props.state.busy)return
  reading.value=true;attachmentError.value=''
  try{for(const file of Array.from(files)){if(attachments.value.length>=4)throw new Error('每次最多添加 4 个附件。');attachments.value.push(await readAttachment(file))}}catch(e){attachmentError.value=e instanceof Error?e.message:'附件读取失败'}finally{reading.value=false;if(fileInput.value)fileInput.value.value=''}
}
function drop(event:DragEvent){dragging.value=false;void addFiles(event.dataTransfer?.files??null)}
const effort = computed({ get: () => props.sessions.current.value.effort, set: (value: ThinkingEffort) => props.sessions.setEffort(value) })
watch(() => props.sessions.data.value.activeId, () => { input.value = '';attachments.value=[];attachmentError.value='' })
const chatLog = ref<HTMLElement>(), chatContent=ref<HTMLElement>(),canChatUp=ref(false),canChatDown=ref(false)
let chatObserver:ResizeObserver|undefined
function syncChatScroll(){const el=chatLog.value;if(el){canChatUp.value=el.scrollTop>1;canChatDown.value=el.scrollTop+el.clientHeight<el.scrollHeight-1}}
function scrollChat(direction:number){chatLog.value?.scrollBy({top:direction*Math.max(100,chatLog.value.clientHeight*.7),behavior:'smooth'})}
onMounted(()=>{chatObserver=new ResizeObserver(syncChatScroll);if(chatLog.value)chatObserver.observe(chatLog.value);if(chatContent.value)chatObserver.observe(chatContent.value);if(chatLog.value)chatLog.value.scrollTop=chatLog.value.scrollHeight;syncChatScroll()})
onBeforeUnmount(()=>chatObserver?.disconnect())
const titles: Record<PanelView, string> = { fetch: '基础地理数据', files: '文件', filters: 'POI 筛选查询', range: '范围查询', results: '查询结果', chart: '类别统计' }
const title = computed(() => titles[props.activeView])
function search() {
  const text = input.value.trim() || (attachments.value.length ? '请分析所附文件。' : '')
  if(attachments.value.length&&!props.modelConnected){attachmentError.value='请先在右上角配置支持附件的模型 API。';return}
  if (!text || props.state.busy || props.agentBusy || reading.value) return
  emit('search', text, [...attachments.value])
  attachments.value=[];attachmentError.value=''
  input.value = ''
}
watch(() => [props.sessions.data.value.activeId, props.messages.length], async () => {
  await nextTick()
  if (chatLog.value) chatLog.value.scrollTop = chatLog.value.scrollHeight
  syncChatScroll()
})
</script>
<template>
  <aside class="workflow-panel normal-glass" aria-label="智能体空间分析面板">
    <nav class="workspace-tools" aria-label="空间分析工具">
      <button v-pan-field class="action-tile flow-glass" :class="{ selected: activeView === 'filters' }" title="按名称、类别或数据集筛选设施" @click="emit('view','filters')"><AppIcon name="poi" :size="22"/><span>POI 筛选查询</span></button>
      <button v-pan-field class="action-tile flow-glass" :class="{ selected: activeView === 'results' }" title="查看匹配点位、翻页或在地图定位" @click="emit('view','results')"><AppIcon name="table" :size="21"/><span>查询结果</span></button>
      <button v-pan-field class="action-tile flow-glass" :class="{ selected: activeView === 'chart' }" title="查看当前结果页的设施类别分布" @click="emit('view','chart')"><AppIcon name="chart" :size="21"/><span>类别统计</span></button>
      <button v-pan-field class="action-tile flow-glass" :class="{ selected: activeView === 'fetch' }" title="按地图选择范围获取基础地理数据" @click="emit('view','fetch')"><AppIcon name="download" :size="21"/><span>数据获取</span></button>
    </nav>
    <section class="display-region" aria-label="工具详情">
      <header class="display-heading"><h2><AppIcon :name="activeView === 'fetch' ? 'download' : activeView === 'files' ? 'folder' : activeView === 'filters' ? 'poi' : activeView === 'range' ? 'polygon' : activeView === 'chart' ? 'chart' : 'table'" :size="17"/>{{ title }}</h2><button v-if="activeView !== 'files'" class="icon-button compact" aria-label="返回文件页面" title="返回文件页面" @click="emit('view','files')"><AppIcon name="close" :size="15"/></button></header>
      <div class="display-scroll">
        <FetchPanel v-show="activeView === 'fetch'" :selection="fetchRange" :layers="layers" :drawing="state.drawing" @draw="emit('fetchDraw')" @selection="emit('fetchRange',$event)" @acquired="emit('acquired')"/>
        <FilePage v-if="activeView === 'files'" :state="state" :layers="layers" :mode="mode" @fit="emit('fit',$event)" @attributes="emit('attributes',$event)" @import="emit('import')" @export="emit('export')"/>
        <form v-else-if="activeView === 'filters'" id="query-filters" class="filter-form" @submit.prevent="emit('query')">
          <p class="field-hint">查询当前地图可视范围内的设施。</p><label for="dataset-filter">数据集</label><select id="dataset-filter" v-model="state.filters.dataset_id"><option :value="undefined">全部数据集</option><option v-for="layer in layers.layers.value.filter(l=>l.kind==='poi')" :key="layer.id" :value="layer.id">{{ layer.name }}</option></select>
          <label for="name-filter">设施名称</label><input id="name-filter" v-model="state.filters.name" placeholder="输入名称关键词" maxlength="200"/>
          <label for="category-filter">设施类别</label><input id="category-filter" v-model="state.filters.category" placeholder="例如：医院、学校、公园" maxlength="80"/>
          <button class="primary-button" type="submit" :disabled="state.busy">{{ state.busy ? '查询中…' : '查询 POI' }}<AppIcon name="arrow" :size="15"/></button>
        </form>
        <div v-else-if="activeView === 'range'" class="range-details"><AppIcon name="polygon" :size="28"/><p>{{ state.drawing ? '在地图点击顶点，完成后执行范围查询。' : state.region ? '已设置多边形范围，可重新绘制。' : '绘制一个多边形，查询范围内的设施。' }}</p><div class="range-metrics"><span>已选顶点 <b>{{ vertices }}</b></span><span>匹配设施 <b>{{ state.result.total }}</b></span></div><button class="primary-button" :disabled="state.busy" @click="emit('draw')">{{ state.drawing ? '取消绘制' : '开始绘制' }}</button><small>包含范围边界 · 坐标系 WGS84</small></div>
        <ResultsPanel v-else-if="activeView === 'results' || activeView === 'chart'" :key="activeView" :result="state.result" :busy="state.busy" :page="page" :total-pages="totalPages" :initial-tab="activeView === 'chart' ? 'chart' : 'table'" @page="emit('page',$event)" @select="emit('select',$event)"/>
      </div>
      <div v-if="state.error" class="inline-error" role="alert">{{ state.error }}</div>
    </section>

    <section class="workflow-content" aria-label="空间助手对话">
      <SessionRail :manager="sessions" :disabled="state.busy || state.connecting || agentBusy"/>
      <div class="chat-scroll-region">
       <button v-if="canChatUp" v-pan-field class="chat-scroll-cue up flow-glass" aria-label="向上滚动对话" @click="scrollChat(-1)">▴</button>
       <div ref="chatLog" class="chat-log" role="log" aria-live="polite" aria-relevant="additions" tabindex="0" aria-label="对话记录" @scroll="syncChatScroll"><div ref="chatContent" class="chat-log-content">
        <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role"><AppIcon v-if="message.role === 'assistant'" name="agent" :size="17"/><p>{{ message.text }}<small v-if="message.attachments?.length" class="message-attachments">{{ message.attachments.join(' · ') }}</small></p></article>
        <span v-if="state.busy || agentBusy" class="query-pending" role="status">{{ agentBusy ? '模型正在处理…' : '正在查询空间数据…' }}</span>
       </div></div>
       <button v-if="canChatDown" v-pan-field class="chat-scroll-cue down flow-glass" aria-label="向下滚动对话" @click="scrollChat(1)">▾</button>
      </div>
      <form class="search-composer" :class="{ 'dragging-files':dragging }" @submit.prevent="search" @dragover.prevent="dragging=true" @dragleave.self="dragging=false" @drop.prevent="drop">
        <div v-if="attachments.length" class="chat-attachments"><span v-for="(file,index) in attachments" :key="index" :title="file.name"><img v-if="file.kind==='image'" :src="file.content" alt=""/><AppIcon v-else name="attachment" :size="14"/><b>{{ file.name }}</b><button type="button" :aria-label="`移除附件 ${file.name}`" @click="attachments.splice(index,1);attachmentError=''"><AppIcon name="close" :size="12"/></button></span></div>
        <label class="sr-only" for="quick-search">输入需求</label><div v-pan-field class="quick-search flow-glass"><textarea id="quick-search" ref="composerInput" v-model="input" rows="1" placeholder="请输入您的需求……" maxlength="2000" :disabled="state.busy || agentBusy" aria-describedby="composer-key-hint" @keydown="composerKeydown"></textarea><span id="composer-key-hint" class="sr-only">Enter 发送，Shift + Enter 换行</span></div>
        <input ref="fileInput" class="sr-only" type="file" multiple :accept="attachmentAccept" aria-label="添加聊天附件" @change="addFiles(($event.target as HTMLInputElement).files)"/>
        <div class="composer-footer"><button v-pan-field class="icon-button compact flow-glass attachment-button" type="button" aria-label="添加文件或图片" title="添加文件或图片，也可直接拖入（最多 4 个，每个 1 MiB）" :disabled="state.busy||agentBusy||reading" @click="fileInput?.click()"><AppIcon name="plus" :size="17"/></button><label class="sr-only" for="thinking-effort">大模型思考强度</label><div v-pan-field class="effort-control flow-glass"><select id="thinking-effort" v-model="effort" aria-label="大模型思考强度" :title="modelConnected ? '大模型思考强度（由模型配置决定是否发送）' : '配置模型 API 后生效'" :disabled="state.busy||agentBusy"><option value="low">低</option><option value="medium">中</option><option value="high">高</option></select></div><button v-pan-field class="send-button flow-glass" type="submit" aria-label="发送需求" :disabled="state.busy || agentBusy || reading || (!input.trim()&&!attachments.length)"><AppIcon name="arrow" :size="17"/></button></div>
        <p v-if="attachmentError" class="attachment-error" role="alert">{{ attachmentError }}</p>
      </form>
    </section>
  </aside>
</template>
