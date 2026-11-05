<script setup lang="ts">
import { defineAsyncComponent, h, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import type { Result, POI } from '../types/spatial'
const ResultChart = defineAsyncComponent({
  loader: () => import('./ResultChart.vue'),
  timeout: 15000,
  loadingComponent: { render: () => h('p', { class: 'chart-loading', role: 'status' }, '正在加载统计图…') },
  errorComponent: { render: () => h('p', { class: 'inline-error', role: 'alert' }, '统计图加载失败，请刷新页面后重试。') },
})
const props = defineProps<{ result: Result; busy: boolean; page: number; totalPages: number; initialTab?: 'table' | 'chart' }>()
const emit = defineEmits<{ page: [number]; select: [POI] }>()
const tab = ref<'table' | 'chart'>(props.initialTab ?? 'table')
</script>
<template>
  <section class="results-panel" aria-label="查询结果与统计">
    <header class="results-heading"><div class="result-tabs" role="tablist" aria-label="结果视图"><button role="tab" :aria-selected="tab === 'table'" :class="{ active: tab === 'table' }" aria-controls="result-table" @click="tab = 'table'"><AppIcon name="table" :size="15"/>查询结果 <span class="count-badge">{{ result.total }}</span></button><button role="tab" :aria-selected="tab === 'chart'" :class="{ active: tab === 'chart' }" aria-controls="result-chart" @click="tab = 'chart'"><AppIcon name="chart" :size="15"/>类别分布</button></div></header>
    <div v-if="tab === 'table'" id="result-table" class="result-table-scroll" role="tabpanel"><table><thead><tr><th>设施名称</th><th>类别</th><th><span class="sr-only">地图操作</span></th></tr></thead><tbody><tr v-for="feature in result.features" :key="feature.id"><td>{{ feature.properties.name }}</td><td><span class="category-label">{{ feature.properties.category }}</span></td><td><button class="icon-button compact" :aria-label="`定位 ${feature.properties.name}`" title="在地图定位" @click="emit('select',feature)"><AppIcon name="pin" :size="15"/></button></td></tr></tbody></table><p v-if="!result.features.length" class="empty-state">没有符合条件的点位</p></div>
    <div v-else id="result-chart" class="chart-content" role="tabpanel"><ResultChart :features="result.features"/><p>仅统计本页 {{ result.features.length }} 个返回点位。</p></div>
    <footer class="results-footer"><span>本页 {{ result.features.length }} 条 / 共 {{ result.total }} 条<span v-if="result.truncated"> · 还有后续结果</span></span><nav aria-label="结果分页"><button class="icon-button compact previous" aria-label="上一页" :disabled="busy || page <= 1" @click="emit('page',page - 1)"><AppIcon name="chevron" :size="14"/></button><span>{{ page }} / {{ totalPages }}</span><button class="icon-button compact" aria-label="下一页" :disabled="busy || page >= totalPages" @click="emit('page',page + 1)"><AppIcon name="chevron" :size="14"/></button></nav></footer>
  </section>
</template>
