import { computed, reactive } from 'vue'
import { api, errorMessage } from '../api/client'
import type { Bounds } from '../thematic'
import { bboxText } from '../viewport'
import type { Filters, Layer, Region, Result } from '../types/spatial'

export interface QuerySummary {
  notificationId:number
  kind: 'POI 筛选查询' | '多边形范围查询'
  completedAt: string
  elapsed: number
  name: string
  category: string
}
export interface WorkbenchState {
  viewport?:Bounds
  applied?:{filters:Pick<Filters,'name'|'category'|'dataset_id'>;region?:Region}
  layers: Layer[]
  result: Result
  filters: Pick<Filters, 'name' | 'category' | 'dataset_id'>
  region?: Region
  busy: boolean
  connected: boolean
  connecting: boolean
  error: string
  visible: boolean
  drawing: boolean
  summary?: QuerySummary
}

export function useWorkbench() {
  const state = reactive<WorkbenchState>({
    layers: [],
    result: { type: 'FeatureCollection', features: [], total: 0, limit: 100, offset: 0, truncated: false },
    filters: {},
    busy: false, connected: false, connecting: true, error: '', visible: true, drawing: false,
  })
  const page = computed(() => Math.floor(state.result.offset / state.result.limit) + 1)
  const totalPages = computed(() => Math.max(1, Math.ceil(state.result.total / state.result.limit)))
  const featureCount = computed(() => state.layers.reduce((sum, layer) => sum + layer.feature_count, 0))

  let notificationSequence=0
  async function query(nextPage = 1, notify=true) {
    if (state.busy) return
    if(!state.viewport){if(notify)state.error='请先将地图移动到可查看的区域。';return}
    state.busy = true
    state.error = ''
    const started = performance.now()
    // Snapshot the submitted filters; edits during a request belong to the next query.
    const filters = { ...state.filters, ...(state.viewport?{bbox:bboxText(state.viewport)}:{}), limit: 100, offset: (nextPage - 1) * 100 }
    const region = state.region
    try {
      state.result = await api.query(filters, region)
      state.connected = true
      state.applied={filters:{name:filters.name,category:filters.category,dataset_id:filters.dataset_id},region}
      state.summary = {
        notificationId:notify?++notificationSequence:0,
        kind: region ? '多边形范围查询' : 'POI 筛选查询',
        completedAt: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
        elapsed: Math.round(performance.now() - started),
        name: filters.name ?? '', category: filters.category ?? '',
      }
    } catch (error) {
      state.error = errorMessage(error)
    } finally {
      state.busy = false
    }
  }

  async function refresh() {
    state.connecting = true
    state.error = ''
    try {
      await api.health()
      state.connected = true
      state.layers = await api.layers()
      await query(1,false)
    } catch (error) {
      state.connected = false
      state.error = errorMessage(error)
    } finally {
      state.connecting = false
    }
  }

  async function reset() {
    if (state.busy) return
    state.filters = {}
    state.region = undefined
    state.drawing = false
    state.visible = true
    await query()
  }

  async function selectRegion(region: Region) {
    state.region = region
    state.drawing = false
    await query()
  }

  return { state, page, totalPages, featureCount, query, refresh, reset, selectRegion }
}
