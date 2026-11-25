import axios from 'axios'
import type {ExternalResource,ResourcePage,NewsPage,DisasterResult} from '../types/external'
import type { Bounds } from '../thematic'
import type { FetchCatalog, FetchJob, ModelStatus } from '../types/fetch'
import type { Filters, Layer, Region, Result, StoredLayer, ViewportCollection } from '../types/spatial'
const http = axios.create({ baseURL: '/api', timeout: 15000 })
export const api = {
  platformRun:async(action:string,arguments_:object)=>(await http.post<Record<string,any>>('/agent/platform/run',{action,arguments:arguments_},{timeout:180000})).data,
  platformPending:async()=>(await http.get<import('../agent/platformBridge').BrowserCommand[]>('/agent/platform/commands')).data,
  platformClaim:async(id:number)=>(await http.post(`/agent/platform/commands/${id}/claim`)).data,
  platformComplete:async(id:number,body:object)=>(await http.post(`/agent/platform/commands/${id}/complete`,body,{timeout:60000})).data,
  platformCreate:async(action:string,arguments_:object)=>(await http.post<{id:number}>('/agent/platform/commands',{action,arguments:arguments_})).data,
  platformTask:async(id:number)=>(await http.get<{status:string;result:Record<string,any>}>(`/agent/platform/commands/${id}`)).data,
  externalResources:async(before?:number)=>(await http.get<ResourcePage>('/external/resources',{params:{before}})).data,
  liveReports:async(bbox:string,before?:number,signal?:AbortSignal)=>(await http.get<ResourcePage>('/external/live',{params:{bbox,before},signal})).data,
  addLive:async(body:object)=>(await http.post<ExternalResource>('/external/live',body)).data,
  interpretInput:async(content:string,bbox:string)=>(await http.post<{record:ExternalResource|null;intent?:'news'|'other'}>('/external/interpret',{content,bbox})).data,
  interpretLive:async(content:string,bbox:string)=>(await http.post<{record:ExternalResource|null}>('/external/interpret',{content,bbox})).data.record,
  news:async(bbox:string,cursor?:string,signal?:AbortSignal)=>(await http.get<NewsPage>('/external/news',{params:{bbox,cursor},signal,timeout:60000})).data,
  disaster:async(body:object)=>(await http.post<DisasterResult>('/tools/disaster',body,{timeout:180000})).data,
  rangeAnalysis:async(body:object,signal?:AbortSignal)=>(await http.post<import('../types/spatial').RangeAnalysisResult>('/tools/range-analysis',body,{signal,timeout:180000})).data,
  measure:async(kind:'distance'|'area',coordinates:number[][])=>(await http.post<{meters?:number;square_meters?:number;method:string}>('/tools/measure',{kind,coordinates})).data,
  cancelFetch:async(id:string)=>(await http.post<FetchJob>(`/fetch/jobs/${id}/cancel`)).data,
  administrativeTree: async () => (await http.get('/administrative/tree')).data,
  administrativeFeatures: async (params:{bbox:string;zoom:number;limit:number},signal?:AbortSignal) => (await http.get<ViewportCollection>('/administrative/features',{params,signal,timeout:60000})).data,
  administrativeResolve: async (codes:string[]) => (await http.post<ViewportCollection>('/administrative/resolve',{codes},{timeout:60000})).data,
  workspaceLayers: async () => (await http.get<StoredLayer[]>('/workspace/layers')).data,
  workspaceFeatures: async (id:number,params:{bbox:string;zoom:number;limit:number},signal?:AbortSignal) => (await http.get<ViewportCollection>(`/workspace/layers/${id}/features`,{params,signal,timeout:60000})).data,
  layerBounds: async (id:number) => (await http.get<{bounds:Bounds|null}>(id>0?`/layers/${id}/bounds`:id===-4?'/administrative/bounds':`/workspace/layers/${-id-10000}/bounds`,{timeout:60000})).data.bounds,
  saveRange: async (geometry:Region,usedNames?:string[],shapeType?:import('../mapInteractions').DrawingShape) => (await http.post<StoredLayer>('/workspace/ranges',geometry,{params:{shape_type:shapeType,...(usedNames?{used_names:usedNames.length?usedNames:['']}:{} )},paramsSerializer:{indexes:null}})).data,
  saveDrawing: async (kind:string,collection:import('geojson').FeatureCollection,used_names:string[]) => (await http.post<StoredLayer>('/workspace/drawings',{kind,collection,used_names})).data,
  createLabels: async (source:number,name:string,fallback?:import('geojson').FeatureCollection) => (await http.post<StoredLayer>('/workspace/labels',{source,name,fallback})).data,
  registerFetch: async (key:string) => (await http.post(`/workspace/fetch/${key}`)).data,
  uploadVectors: async (form:FormData,token:string) => (await http.post<{duplicate:boolean;dataset:StoredLayer}>('/workspace/imports',form,{headers:{Authorization:`Bearer ${token}`}})).data,

  fetchCatalog: async () => (await http.get<FetchCatalog>('/fetch/catalog')).data,
  fetchData: async (body: object) => (await http.post<FetchJob>('/fetch/jobs',body)).data,
  fetchStatus: async (id: string) => (await http.get<FetchJob>(`/fetch/jobs/${id}`)).data,
  fetchFiles: async (id: string) => (await http.get<{name:string;bytes:number}[]>(`/fetch/jobs/${id}/files`)).data,
  archiveFetch: async (id:string) => (await http.post<{status:'running'|'completed'|'failed';message:string}>(`/fetch/jobs/${id}/archive`,{local_saved:true})).data,
  modelList:async()=>(await http.get<{account:{id:number;username:string|null};active_id:number|null;items:ModelStatus[]}>('/agent/models')).data,
  activateModel:async(id:number)=>(await http.post<ModelStatus>(`/agent/models/${id}/activate`)).data,
  deleteModel:async(id:number)=>(await http.delete<ModelStatus>(`/agent/models/${id}`)).data,
  account:async(action:'login'|'register',body:{username:string;password:string})=>(await http.post(`/agent/account/${action}`,body)).data,
  modelConfig: async () => (await http.get<ModelStatus>('/agent/config')).data,
  saveModel: async (body: object) => (await http.put<ModelStatus>('/agent/config',body)).data,
  testModel: async () => (await http.post('/agent/test',{}, {timeout:35000})).data,
  logout: async () => { await http.post('/agent/logout') },
  chat: async (body: object) => (await http.post<{text:string;artifacts?:import('../types/workspace').ThematicArtifact[];steps?:{operation:string;ok:boolean}[];resource?:ExternalResource;news?:import('../types/external').NewsPage;result?:Result;query?:{filters:Filters;geometry?:Region|null}}>('/agent/chat',body,{timeout:600000})).data,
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
