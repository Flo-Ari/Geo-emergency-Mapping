<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { POI } from '../types/spatial'
import { categoryCounts } from '../geometry'
import { mapPalette } from '../theme'
const props = defineProps<{ features: POI[] }>()
use([BarChart, GridComponent, CanvasRenderer])
const host = ref<HTMLElement>()
let chart: ECharts
let observer: ResizeObserver
function update() {
  const data = categoryCounts(props.features)
  chart?.setOption({
    grid: { left: 36, right: 25, top: 15, bottom: 26 },
    xAxis: { type: 'category', data: data.map(d => d.name), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e0e4ed' } }, axisLabel: { color: '#000000', fontSize: 11 } },
    yAxis: { type: 'value', minInterval: 1, axisLabel: { color: '#000000', fontSize: 10 }, splitLine: { lineStyle: { color: '#eef0f5' } } },
    series: [{ type: 'bar', data: data.map(d => d.value), itemStyle: { color: mapPalette.hospital, borderRadius: [5, 5, 0, 0] }, barMaxWidth: 32 }],
  })
}
onMounted(() => { chart = init(host.value!); observer = new ResizeObserver(() => chart.resize()); observer.observe(host.value!); update() })
watch(() => props.features, update)
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
</script>
<template><div ref="host" class="result-chart" aria-label="当前页类别分布图"></div></template>
