<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from 'vue'
import { panField as vPanField } from '../directives/panField'
import type { ChatAttachment } from '../agent/attachments'
import AppIcon from './AppIcon.vue'
import FetchPanel from './FetchPanel.vue'
import EventsPanel from './EventsPanel.vue'
import LiveNewsPanel from './LiveNewsPanel.vue'
import DisasterPanel from './DisasterPanel.vue'
import ChatPanel from '../agent/components/ChatPanel.vue'
import type {ExternalResource} from '../types/external'
import {bboxText} from '../viewport'
import FilePage from './FilePage.vue'
import type { MapLayers } from '../composables/useMapLayers'
import type { SessionManager } from '../agent/useChatSessions'
import ResultsPanel from './ResultsPanel.vue'
import RangeAnalysisPanel from './RangeAnalysisPanel.vue'
const ResultChart=defineAsyncComponent(()=>import('./ResultChart.vue'))
const resultTab=ref<'analysis'|'poi'>('analysis')
import type { WorkbenchState } from '../composables/useWorkbench'
import type { ChatMessage, PanelView } from '../types/workspace'
import type { FetchRange } from '../types/fetch'
import type { POI } from '../types/spatial'
const props = defineProps<{ feedTab:'live'|'news'; resourceRevision:number; fetchRange?:FetchRange; state: WorkbenchState; vertices: number; activeView: PanelView; page: number; totalPages: number; messages: ChatMessage[]; sessions: SessionManager; agentBusy: boolean; modelConnected: boolean; layers: MapLayers; mode: '2d'|'3d' }>()
const emit = defineEmits<{artifact:[import('../types/workspace').ThematicArtifact];
  'update:feedTab':['live'|'news']; resource:[ExternalResource]; query: []; search: [string, ChatAttachment[]]; draw: []; view: [PanelView]; import: []; export: []; page: [number]; select: [POI]; fit: [number]; attributes: [number]; fetchDraw: []; fetchRange:[FetchRange]; acquired:[];
}>()
const feedTab=computed({get:()=>props.feedTab,set:(value:'live'|'news')=>emit('update:feedTab',value)})
const bbox=computed(()=>props.state.viewport?bboxText(props.state.viewport):undefined)
const titles: Record<PanelView, string> = { events:'事件动态',live:'实况与新闻',disaster:'受灾区域分析', fetch: '基础地理数据', files: '文件', filters: 'POI分析', range: '范围查询', results: '查询结果', chart: '类别统计' }
const title = computed(() => titles[props.activeView])
</script>
<template>
  <aside class="workflow-panel normal-glass" aria-label="智能体空间分析面板"><div id="agent-panel-overlays" class="agent-panel-overlays"></div>
    <nav class="workspace-tools" aria-label="空间分析工具">
      <button v-pan-field class="action-tile accent-button" :class="{ selected: activeView === 'filters' }" title="按名称、类别或数据集筛选设施" @click="emit('view','filters')"><AppIcon name="poi" :size="22"/><span>POI分析</span></button>
      <button v-pan-field class="action-tile accent-button" :class="{ selected: activeView === 'results' }" title="查看匹配点位、翻页或在地图定位" @click="emit('view','results')"><AppIcon name="table" :size="21"/><span>查询结果</span></button>
      <button v-pan-field class="action-tile accent-button" :class="{ selected: activeView === 'fetch' }" title="按地图选择范围获取基础地理数据" @click="emit('view','fetch')"><AppIcon name="download" :size="21"/><span>数据获取</span></button>
      <button v-pan-field class="action-tile accent-button" :class="{selected:activeView==='events'}" title="第三方机构经 API 导入的资源动态" @click="emit('view','events')"><AppIcon name="event" :size="22"/><span>事件动态</span></button>
      <button v-pan-field class="action-tile accent-button" :class="{selected:activeView==='live'}" title="查看、记录实况和当前视图的最新地理新闻" @click="emit('view','live')"><AppIcon name="news" :size="22"/><span>实况与新闻</span></button>
      <button v-pan-field class="action-tile accent-button" :class="{selected:activeView==='disaster'}" title="影像候选受灾区筛查、面积与人口估算" @click="emit('view','disaster')"><AppIcon name="damage" :size="22"/><span>受灾区域分析</span></button>
    </nav>
    <section class="display-region" aria-label="工具详情">
      <header class="display-heading"><h2><AppIcon :name="activeView === 'events'?'event':activeView==='live'?'news':activeView==='disaster'?'damage':activeView === 'fetch' ? 'download' : activeView === 'files' ? 'folder' : activeView === 'filters' ? 'poi' : activeView === 'range' ? 'polygon' : activeView === 'chart' ? 'chart' : 'table'" :size="17"/>{{ title }}</h2><div v-if="activeView==='files'" class="display-file-actions"><button v-pan-field class="accent-button" @click="emit('import')"><AppIcon name="upload" :size="14"/>导入数据</button><button v-pan-field class="accent-button" @click="emit('export')"><AppIcon name="download" :size="14"/>专题图导出</button></div><div v-if="activeView==='live'" class="feed-tabs" role="tablist" aria-label="实况新闻标签"><button v-for="tab in (['live','news'] as const)" :key="tab" role="tab" :aria-selected="feedTab===tab" @click="feedTab=tab">{{ tab==='live'?'实况':'新闻' }}</button></div><button v-if="activeView !== 'files'" class="icon-button compact" aria-label="返回文件页面" title="返回文件页面" @click="emit('view','files')"><AppIcon name="close" :size="15"/></button></header>
      <div class="display-scroll">
        <EventsPanel v-if="activeView==='events'" @resource="emit('resource',$event)" @acquired="emit('acquired')"/>
        <LiveNewsPanel v-if="activeView==='live'" :tab="feedTab" :bbox="bbox" :revision="resourceRevision" @resource="emit('resource',$event)"/>
        <DisasterPanel v-if="activeView==='disaster'" :layers="layers" :bbox="bbox" @acquired="emit('acquired')" @fit="emit('fit',$event)"/>
        <FetchPanel v-show="activeView === 'fetch'" :selection="fetchRange" :layers="layers" :drawing="state.drawing" @draw="emit('fetchDraw')" @selection="emit('fetchRange',$event)" @acquired="emit('acquired')"/>
        <FilePage v-if="activeView === 'files'" :state="state" :layers="layers" :mode="mode" @fit="emit('fit',$event)" @attributes="emit('attributes',$event)"/>
        <section v-else-if="activeView==='filters'"><form id="query-filters" class="filter-form" @submit.prevent="emit('query')">
          <p class="field-hint">查询当前地图可视范围内的设施。</p><label for="dataset-filter">数据集</label><AppSelect id="dataset-filter" v-model="state.filters.dataset_id"><option :value="undefined">全部数据集</option><option v-for="layer in layers.layers.value.filter(l=>l.kind==='poi')" :key="layer.id" :value="layer.id">{{ layer.name }}</option></AppSelect>
          <label for="name-filter">设施名称</label><input id="name-filter" v-model="state.filters.name" placeholder="输入名称关键词" maxlength="200"/>
          <label for="category-filter">设施类别</label><input id="category-filter" v-model="state.filters.category" placeholder="例如：医院、学校、公园" maxlength="80"/>
          <button class="primary-button" type="submit" :disabled="state.busy">{{ state.busy ? '查询中…' : '查询 POI' }}<AppIcon name="arrow" :size="15"/></button>
        </form><details open class="poi-category-section"><summary>类别分类</summary><ResultChart :features="state.result.features"/><p class="field-hint">统计当前 POI 查询返回的 {{ state.result.features.length }} 个点位。</p></details></section>
        <div v-else-if="activeView === 'range'" class="range-details"><AppIcon name="polygon" :size="28"/><p>{{ state.drawing ? '在地图点击顶点，完成后执行范围查询。' : state.region ? '已设置多边形范围，可重新绘制。' : '绘制一个多边形，查询范围内的设施。' }}</p><div class="range-metrics"><span>已选顶点 <b>{{ vertices }}</b></span><span>匹配设施 <b>{{ state.result.total }}</b></span></div><button class="primary-button" :disabled="state.busy" @click="emit('draw')">{{ state.drawing ? '取消绘制' : '开始绘制' }}</button><small>包含范围边界 · 坐标系 WGS84</small></div>
        <section v-else-if="activeView === 'results' || activeView === 'chart'"><div class="result-tabs" role="tablist" aria-label="查询结果视图"><button role="tab" :aria-selected="resultTab==='analysis'" @click="resultTab='analysis'">范围统计</button><button role="tab" :aria-selected="resultTab==='poi'" @click="resultTab='poi'">POI查询记录</button></div><RangeAnalysisPanel v-if="resultTab==='analysis'" :layers="layers"/><ResultsPanel v-else :result="state.result" :busy="state.busy" :page="page" :total-pages="totalPages" @page="emit('page',$event)" @select="emit('select',$event)"/></section>
      </div>
      <div v-if="state.error" class="inline-error" role="alert">{{ state.error }}</div>
    </section>

    <ChatPanel :messages="messages" :sessions="sessions" :busy="state.busy" :connecting="state.connecting" :agent-busy="agentBusy" :model-connected="modelConnected" @search="(text,files)=>emit('search',text,files)" @artifact="emit('artifact',$event)"/>
  </aside>
</template>
