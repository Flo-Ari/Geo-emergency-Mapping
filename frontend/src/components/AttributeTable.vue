<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElDialog } from 'element-plus'
import { compileExpression, featureAttributes } from '../expression'
import type { MapFeature } from '../types/spatial'
const props = defineProps<{ open: boolean; name: string; features: MapFeature[]; selected: number[]; loading: boolean; error?: string }>()
const emit = defineEmits<{ close: []; selection: [number[]]; retry: [] }>()
const expression = ref(''), error = ref(''), applied = ref('')
const page = ref(1), size = 100
const columns = computed(() => [...new Set(['id', ...props.features.flatMap(f => Object.keys(featureAttributes(f)))])])
const rows = computed(() => {
  const predicate = compileExpression(applied.value, columns.value)
  return props.features.filter(feature => predicate(featureAttributes(feature)))
})
const pages = computed(() => Math.max(1, Math.ceil(rows.value.length / size)))
const visibleRows = computed(() => rows.value.slice((page.value - 1) * size, page.value * size))
const selectedSet = computed(() => new Set(props.selected))
function apply() {
  try { compileExpression(expression.value, columns.value); applied.value = expression.value; page.value = 1; error.value = '' }
  catch (e) { error.value = e instanceof Error ? e.message : '表达式无效。' }
}
function selection(kind: 'all' | 'invert' | 'clear') {
  const visible = new Set(rows.value.map(f => f.id))
  if (kind === 'clear') emit('selection', [])
  else emit('selection', [...new Set([...props.selected.filter(id => !visible.has(id)), ...rows.value.filter(f => kind === 'all' || !selectedSet.value.has(f.id)).map(f => f.id)])])
}
function toggle(id: number) { emit('selection', selectedSet.value.has(id) ? props.selected.filter(n => n !== id) : [...props.selected, id]) }
function value(feature: MapFeature, column: string) { const value = featureAttributes(feature)[column]; return value == null ? 'NULL' : typeof value === 'object' ? JSON.stringify(value) : String(value) }
watch(() => props.name, () => { expression.value = ''; applied.value = ''; error.value = ''; page.value = 1 })
watch(pages, max => { page.value = Math.min(page.value, max) })
</script>
<template>
  <ElDialog :model-value="open" :title="`${name} · 属性表`" width="min(1060px, calc(100vw - 80px))" top="calc(100dvh - 440px)" class="attribute-dialog" :modal="false" :close-on-click-modal="false" draggable @update:model-value="!$event && emit('close')">
    <form class="expression-form" @submit.prevent="apply"><label class="sr-only" for="feature-expression">要素筛选表达式</label><input id="feature-expression" v-model="expression" placeholder="例如：&quot;category&quot; = '医院' AND &quot;id&quot; > 1" maxlength="1000"/><button class="primary-button" :disabled="loading" type="submit">使用表达式筛选要素</button><button class="secondary-button" type="button" @click="expression = ''; apply()">清除筛选</button></form>
    <div class="attribute-actions"><button @click="selection('all')" :disabled="loading">全选</button><button @click="selection('invert')" :disabled="loading">反选</button><button @click="selection('clear')">取消选择</button><span>匹配 {{ rows.length }} 条 · 已选 {{ selected.length }} 条</span></div>
    <p v-if="loading" class="empty-hint" role="status">正在读取可视范围内的图层属性…</p><p v-if="error || props.error" class="expression-error" role="alert">{{ error || props.error }}<button v-if="props.error" @click="emit('retry')">重试读取</button></p>
    <div class="attribute-scroll"><table aria-label="图层属性表"><thead><tr><th><span class="sr-only">选择要素</span></th><th v-for="column in columns" :key="column">{{ column }}</th></tr></thead><tbody><tr v-for="feature in visibleRows" :key="feature.id" :class="{ 'feature-selected': selectedSet.has(feature.id) }" :aria-selected="selectedSet.has(feature.id)" tabindex="0" @click="emit('selection',[feature.id])" @keydown.enter="emit('selection',[feature.id])" @keydown.space.prevent="toggle(feature.id)"><td @click.stop><input type="checkbox" :checked="selectedSet.has(feature.id)" :aria-label="`选择要素 ${feature.id}`" @change="toggle(feature.id)"/></td><td v-for="column in columns" :key="column" :title="value(feature,column)">{{ value(feature,column) }}</td></tr></tbody></table><p v-if="!loading && !rows.length" class="empty-hint">没有符合表达式的要素。</p></div>
    <footer class="attribute-footer"><small>仅显示当前地图可视范围内的要素。双引号表示字段，单引号表示文本；支持 AND / OR / NOT、LIKE / ILIKE、IN 和 IS NULL。</small><nav aria-label="属性表分页"><button :disabled="page <= 1" @click="page--">上一页</button><span>{{ page }} / {{ pages }}</span><button :disabled="page >= pages" @click="page++">下一页</button></nav></footer>
  </ElDialog>
</template>
