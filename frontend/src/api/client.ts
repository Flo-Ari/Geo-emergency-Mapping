import axios from 'axios'
import type { Bounds } from '../thematic'
import type { FetchCatalog, FetchJob, ModelStatus } from '../types/fetch'
import type { Filters, Layer, Region, Result, StoredLayer, ViewportCollection } from '../types/spatial'
const http = axios.create({ baseURL: '/api', timeout: 15000 })
export const api = {
  administrativeTree: async () => (await http.get('/administrative/tree')).data,
  administrativeFeatures: async (params:{bbox:string;zoom:number;limit:number},signal?:AbortSignal) => (await http.get<ViewportCollection>('/administrative/features',{params,signal,timeout:60000})).data,
  administrativeResolve: async (codes:string[]) => (await http.post<ViewportCollection>('/administrative/resolve',{codes},{timeout:60000})).data,
  workspaceLayers: async () => (await http.get<StoredLayer[]>('/workspace/layers')).data,
  workspaceFeatures: async (id:number,params:{bbox:string;zoom:number;limit:number},signal?:AbortSignal) => (await http.get<ViewportCollection>(`/workspace/layers/${id}/features`,{params,signal,timeout:60000})).data,
  layerBounds: async (id:number) => (await http.get<{bounds:Bounds|null}>(id>0?`/layers/${id}/bounds`:id===-4?'/administrative/bounds':`/workspace/layers/${-id-10000}/bounds`,{timeout:60000})).data.bounds,
  saveRange: async (geometry:Region) => (await http.post<StoredLayer>('/workspace/ranges',geometry)).data,
  registerFetch: async (key:string) => (await http.post(`/workspace/fetch/${key}`)).data,
  uploadVectors: async (form:FormData,token:string) => (await http.post<{duplicate:boolean;dataset:StoredLayer}>('/workspace/imports',form,{headers:{Authorization:`Bearer ${token}`}})).data,

  fetchCatalog: async () => (await http.get<FetchCatalog>('/fetch/catalog')).data,
  fetchData: async (body: object) => (await http.post<FetchJob>('/fetch/jobs',body)).data,
  fetchStatus: async (id: string) => (await http.get<FetchJob>(`/fetch/jobs/${id}`)).data,
  fetchFiles: async (id: string) => (await http.get<{name:string;bytes:number}[]>(`/fetch/jobs/${id}/files`)).data,
  archiveFetch: async (id:string) => (await http.post<{status:'running'|'completed'|'failed';message:string}>(`/fetch/jobs/${id}/archive`,{local_saved:true})).data,
  modelConfig: async () => (await http.get<ModelStatus>('/agent/config')).data,
  saveModel: async (body: object) => (await http.put<ModelStatus>('/agent/config',body)).data,
  testModel: async () => (await http.post('/agent/test',{}, {timeout:35000})).data,
  logout: async () => { await http.post('/agent/logout') },
  chat: async (body: object) => (await http.post<{text:string;result?:Result;query?:{filters:Filters;geometry?:Region|null}}>('/agent/chat',body,{timeout:90000})).data,
  health: () => http.get<{ status: string }>('/health'),
  layers: async () => (await http.get<Layer[]>('/layers')).data,
  query: async (filters: Filters, geometry?: Region,signal?:AbortSignal) => geometry
    ? (await http.post<Result>('/analysis/within', { ...filters, geometry, srid: 4326 },{signal})).data
    : (await http.get<Result>('/pois', { params: filters,signal })).data,
  upload: async (form: FormData, token: string) => (await http.post<{ duplicate: boolean; dataset: Layer }>('/admin/imports', form, { headers: { Authorization: `Bearer ${token}` } })).data,
}
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.error
    return detail ? `${detail.message}（追踪号 ${detail.request_id}）` : '连接失败或超时，请检查后端服务。'
  }
  return error instanceof Error ? error.message : '发生未知错误'
}
