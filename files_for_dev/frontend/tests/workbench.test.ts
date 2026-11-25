import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../frontend/src/api/client'
import { useWorkbench } from '../../../frontend/src/composables/useWorkbench'
import type { Region, Result } from '../../../frontend/src/types/spatial'
vi.mock('../../../frontend/src/api/client', () => ({
  api: { health: vi.fn(), layers: vi.fn(), query: vi.fn() },
  errorMessage: (error: unknown) => error instanceof Error ? error.message : 'unknown',
}))
const bbox='114.2000000,30.5000000,114.4000000,30.7000000'
function ready(){const w=useWorkbench();w.state.viewport=[114.2,30.5,114.4,30.7];return w}
const result: Result = {
  type: 'FeatureCollection', total: 251, features: [], limit: 100, offset: 100, truncated: true,
}
const region: Region = { type: 'Polygon', coordinates: [[[114.2,30.5],[114.4,30.5],[114.4,30.7],[114.2,30.5]]] }

describe('workbench query state', () => {
  beforeEach(() => { vi.resetAllMocks() })
  it('initializes from live health, layer and query endpoints', async () => {
    vi.mocked(api.health).mockResolvedValue({ data: { status: 'ok' } } as Awaited<ReturnType<typeof api.health>>)
    vi.mocked(api.layers).mockResolvedValue([{id:1,name:'test',source:'synthetic',srid:4326,feature_count:12,imported_at:'2026-11-03T00:00:00Z'}])
    vi.mocked(api.query).mockResolvedValue({ ...result, total:12, offset:0 })
    const workbench = ready()
    await workbench.refresh()
    expect(workbench.state.connected).toBe(true)
    expect(workbench.featureCount.value).toBe(12)
    expect(workbench.state.result.total).toBe(12)
    expect(workbench.state.connecting).toBe(false)
  })
  it('passes filters, region and pagination and snapshots submitted filters', async () => {
    let resolve!: (result: Result) => void
    vi.mocked(api.query).mockReturnValue(new Promise(done => { resolve = done }))
    const workspace = ready()
    workspace.state.filters = { category: '医院', name: 'A', dataset_id: 3 }
    workspace.state.region = region
    const pending = workspace.query(2)
    workspace.state.filters.category = '学校'
    resolve(result); await pending
    expect(api.query).toHaveBeenCalledWith({bbox,category:'医院',name:'A',dataset_id:3,limit:100,offset:100}, region)
    expect(workspace.state.summary?.category).toBe('医院')
    expect(workspace.state.summary?.kind).toBe('多边形范围查询')
    expect(workspace.page.value).toBe(2)
    expect(workspace.totalPages.value).toBe(3)
  })
  it('keeps the previous successful result and reports an error on failure', async () => {
    const workspace = ready()
    workspace.state.result = result
    vi.mocked(api.query).mockRejectedValue(new Error('查询超时'))
    await workspace.query(3)
    expect(workspace.state.result.offset).toBe(100)
    expect(workspace.state.error).toBe('查询超时')
    expect(workspace.state.busy).toBe(false)
  })
  it('prevents overlapping requests', async () => {
    const workspace = ready()
    workspace.state.busy = true
    await workspace.query()
    expect(api.query).not.toHaveBeenCalled()
  })
  it('resets filter, geometry and layer visibility before querying', async () => {
    vi.mocked(api.query).mockResolvedValue({...result,offset:0})
    const workspace = ready()
    workspace.state.filters = { category: '医院' }
    workspace.state.region = region; workspace.state.visible = false; workspace.state.drawing = true
    await workspace.reset()
    expect(workspace.state.filters).toEqual({})
    expect(workspace.state.region).toBeUndefined()
    expect(workspace.state.visible).toBe(true)
    expect(workspace.state.drawing).toBe(false)
    expect(api.query).toHaveBeenCalledWith({bbox,limit:100,offset:0}, undefined)
  })
  it('reports connection failures and always ends the initial loading state', async () => {
    vi.mocked(api.health).mockRejectedValue(new Error('服务不可用'))
    const workspace = ready()
    await workspace.refresh()
    expect(workspace.state.connected).toBe(false)
    expect(workspace.state.connecting).toBe(false)
    expect(workspace.state.error).toBe('服务不可用')
    expect(api.query).not.toHaveBeenCalled()
  })
})

it('does not notify chat on background refresh or view changes, and notifies once per submitted query',async()=>{
  vi.mocked(api.health).mockResolvedValue({data:{status:'ok'}} as Awaited<ReturnType<typeof api.health>>)
  vi.mocked(api.layers).mockResolvedValue([]);vi.mocked(api.query).mockResolvedValue(result)
  const workspace=ready();await workspace.refresh()
  expect(workspace.state.summary?.notificationId).toBe(0)
  await workspace.query();expect(workspace.state.summary?.notificationId).toBe(1)
  workspace.state.drawing=false;workspace.state.visible=false;workspace.state.visible=true
  expect(workspace.state.summary?.notificationId).toBe(1)
  await workspace.query();expect(workspace.state.summary?.notificationId).toBe(2)
})

it('never loads query results before a map viewport exists',async()=>{
  const w=useWorkbench();await w.query();expect(api.query).not.toHaveBeenCalled();expect(w.state.error).toContain('地图')
})
