<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import type { Result, POI } from '../types/spatial'
const props = defineProps<{ result: Result; busy: boolean; page: number; totalPages: number; initialTab?: 'table' | 'chart' }>()
const emit = defineEmits<{ page: [number]; select: [POI] }>()
</script>
<template>
  <section class="results-panel" aria-label="查询结果与统计">
    <div id="result-table" class="result-table-scroll" role="tabpanel"><table><thead><tr><th>设施名称</th><th>类别</th><th><span class="sr-only">地图操作</span></th></tr></thead><tbody><tr v-for="feature in result.features" :key="feature.id"><td>{{ feature.properties.name }}</td><td><span class="category-label">{{ feature.properties.category }}</span></td><td><button class="icon-button compact" :aria-label="`定位 ${feature.properties.name}`" title="在地图定位" @click="emit('select',feature)"><AppIcon name="pin" :size="15"/></button></td></tr></tbody></table><p v-if="!result.features.length" class="empty-state">没有符合条件的点位</p></div>
    <footer class="results-footer"><span>本页 {{ result.features.length }} 条 / 共 {{ result.total }} 条<span v-if="result.truncated"> · 还有后续结果</span></span><nav aria-label="结果分页"><button class="icon-button compact previous" aria-label="上一页" :disabled="busy || page <= 1" @click="emit('page',page - 1)"><AppIcon name="chevron" :size="14"/></button><span>{{ page }} / {{ totalPages }}</span><button class="icon-button compact" aria-label="下一页" :disabled="busy || page >= totalPages" @click="emit('page',page + 1)"><AppIcon name="chevron" :size="14"/></button></nav></footer>
  </section>
</template>
