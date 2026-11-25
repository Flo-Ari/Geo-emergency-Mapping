<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, errorMessage } from '../api/client'
import { panField as vPanField } from '../directives/panField'
import { directoryPicker, saveFetchProducts, browserDownload, type SaveDirectory } from '../fileSaving'
import { useTaskMessages } from '../composables/useTaskMessages'
import type { FetchCatalog, FetchJob, FetchRange } from '../types/fetch'
import type { MapLayers } from '../composables/useMapLayers'
import RangePicker from './RangePicker.vue'
import AppIcon from './AppIcon.vue'
const props = defineProps<{ selection?:FetchRange; drawing:boolean; layers:MapLayers }>()
const emit = defineEmits<{ draw: []; selection:[FetchRange]; acquired:[] }>()
const picker=ref<'custom'|'china'>()
let registered=''
const tasks=useTaskMessages()
const catalog = ref<FetchCatalog>(), selected = ref<string[]>([]), job = ref<FetchJob>()
const files = ref<{name:string;bytes:number}[]>([]), downloaded=ref<string[]>([])
const error = ref(''), loading = ref(false), submitting = ref(false), eventCodes = ref(''), eventLimit = ref(3), city = ref('')
const saveMode=ref<'directory'|'browser'>(directoryPicker()?'directory':'browser'),directoryName=ref(''),saving=ref(false),localSaved=ref(false)
let saveController:AbortController|undefined
let directory:SaveDirectory|undefined, timer: ReturnType<typeof setTimeout> | undefined, disposed = false, lastProgress=-1
const running = computed(() => submitting.value || !!job.value && ['queued','running','cancelling'].includes(job.value.status))
const blocked=computed(()=>running.value||saving.value||job.value?.archive?.status==='running')
const progress=computed(()=>{
  if(!job.value)return 0
  if(job.value.status==='completed')return 100
  const done=job.value.completed.length+job.value.failed.length
  return Math.min(99,Math.max(0,Math.round((done+(job.value.progress?.overall_percent??0)/100)/Math.max(1,job.value.datasets.length)*100)))
})
const needsRegion = computed(() => selected.value.some(id => catalog.value?.datasets.find(d => d.id === id)?.area))
async function chooseDirectory(){
  const picker=directoryPicker()
  if(!picker){error.value='当前浏览器不支持文件夹选择，请使用浏览器下载。';saveMode.value='browser';return}
  try{directory=await picker.call(window,{id:'geoinfo-mapping-products',mode:'readwrite'});directoryName.value=directory.name;error.value=''}catch(e){if(!(e instanceof DOMException&&e.name==='AbortError'))error.value='无法访问该文件夹，请重新选择或改用浏览器下载。'}
}
async function load() { loading.value = true; try { catalog.value = await api.fetchCatalog(); error.value = '' } catch(e) { error.value = errorMessage(e) } finally { loading.value = false } }
function schedule(){clearTimeout(timer);if(!disposed)timer=setTimeout(poll,2000)}
async function archive(){
  if(!job.value||!localSaved.value)return
  try{job.value.archive=await api.archiveFetch(job.value.id);tasks.publish('后台任务：成果已在本地保存，正在留存至数据库','archive');schedule()}catch(e){error.value=errorMessage(e)}
}
async function saveAll(){
  if(!job.value||!files.value.length||!directory||localSaved.value)return
  saving.value=true;saveController=new AbortController();const timeout=setTimeout(()=>saveController?.abort(new Error('本地保存超时，请检查下载连接与文件夹权限后重试。')),300000);tasks.publish('后台任务：正在将采集成果保存到指定文件夹…','archive')
  try{
    await saveFetchProducts(directory,files.value.map(file=>file.name),name=>fetch(downloadUrl(name),{signal:saveController!.signal}),saveController.signal)
    localSaved.value=true;await archive()
  }catch(e){error.value=e instanceof DOMException&&e.name==='AbortError'?'已取消本地保存，可重试。':errorMessage(e);tasks.publish('后台任务：本地保存未完成，请重试','archive')}
  finally{clearTimeout(timeout);saveController=undefined;saving.value=false}
}
async function downloadFile(name:string){
  saving.value=true;error.value=''
  try{const response=await fetch(downloadUrl(name));if(!response.ok)throw new Error('成果下载失败');browserDownload(await response.blob(),name);downloaded.value=[...new Set([...downloaded.value,name])]}catch(e){error.value=errorMessage(e)}finally{saving.value=false}
}
async function confirmSaved(){localSaved.value=true;await archive()}
async function poll() {
  if (!job.value || disposed) return
  try {
    job.value = await api.fetchStatus(job.value.id)
    if(Math.floor(progress.value/10)!==lastProgress){lastProgress=Math.floor(progress.value/10);tasks.publish(`数据获取：${progress.value}%`,'fetch')}
    if (['completed','failed','cancelled','interrupted'].includes(job.value.status)) {
      if(!files.value.length)files.value = await api.fetchFiles(job.value.id)
      if (job.value.status !== 'completed') error.value = (job.value.error?job.value.error+'。':'')+'部分数据未能获取，请检查数据源与网络后重试。已完成的成果仍可保存。'
      if(files.value.length&&saveMode.value==='directory'&&!localSaved.value&&!saving.value)await saveAll()
      if(localSaved.value&&files.value.length&&registered!==job.value.id){await api.registerFetch(job.value.id);registered=job.value.id;emit('acquired')}
      if(job.value.archive?.status==='completed'){tasks.publish('后台任务完成：采集成果已保存至本地和数据库','archive');return}
      if(job.value.archive?.status==='running'){schedule();return}
      if(job.value.archive?.status==='failed')tasks.publish('后台任务：数据库留存失败，可重试','archive')
      return
    }
  } catch(e) { error.value = errorMessage(e) }
  schedule()
}
async function start() {
  if (!selected.value.length || blocked.value || props.drawing) return
  if (needsRegion.value && !props.selection) { error.value = '请先选择自定义范围或中国区县。'; return }
  if(saveMode.value==='directory'&&!directory){await chooseDirectory();if(!directory)return}
  submitting.value = true; error.value = ''; files.value = [];downloaded.value=[];localSaved.value=false;lastProgress=-1;clearTimeout(timer)
  try {job.value = await api.fetchData({datasets:selected.value, geometry:needsRegion.value?props.selection?.geometry??null:null,admin_codes:needsRegion.value?props.selection?.codes??[]:[],layer_id:needsRegion.value?props.selection?.layer_id??null:null,event_codes:eventCodes.value.split(/[\s,，]+/).filter(Boolean),event_limit:eventLimit.value,euluc_member:city.value});tasks.publish('数据获取任务已开始','fetch');void poll()}
  catch(e) { error.value = errorMessage(e) }
  finally { submitting.value = false }
}
function downloadUrl(name: string) { return `/api/fetch/jobs/${job.value!.id}/download/${name.split('/').map(encodeURIComponent).join('/')}` }
onMounted(load)
onBeforeUnmount(() => { disposed = true; clearTimeout(timer);saveController?.abort() })
</script>
<template>
  <div class="fetch-panel">
    <p class="fetch-intro">数据类型</p>
    <div v-if="catalog" class="fetch-datasets"><label v-for="dataset in catalog.datasets" :key="dataset.id" :title="`${dataset.description} · ${dataset.size}`" :class="{ checked:selected.includes(dataset.id) }"><input v-model="selected" type="checkbox" :value="dataset.id" :disabled="blocked"/><span>{{ dataset.name }}<small>{{ dataset.format }}</small></span></label></div>
    <p v-if="loading" class="empty-hint">正在读取数据类型…</p><button v-if="!catalog && !loading" class="secondary-button" @click="load">重新读取</button>

    <div class="fetch-range-controls">    <div class="fetch-range"><AppIcon name="polygon" :size="18"/><span :title="selection?.label">{{ drawing ? '正在地图中绘制范围' : selection?.label || '请选择获取范围' }}</span></div>
    <div class="fetch-range-actions"><button v-pan-field class="secondary-button accent-button" :disabled="blocked" @click="picker='custom'">自定义范围</button><button v-pan-field class="secondary-button accent-button" :disabled="blocked" @click="picker='china'">中国区县</button></div>
    </div>

    <p v-if="selected.length === 1 && selected[0] === 'events'" class="field-hint">灾害地图按事件获取，不进行空间裁剪。</p>
    <p v-if="selected.includes('population') || selected.includes('roads') || selected.includes('hydro')" class="field-hint">首次获取可能下载较大的源数据，后续自动复用缓存。</p>
    <p v-if="selected.includes('landcover') && !catalog?.local_sources.landcover" class="field-hint">土地覆盖需要在后端 data/geofetch_download/landcover 配置源 ZIP。</p>
    <label v-if="selected.includes('euluc')" class="fetch-field">城市用地成员路径<input v-model="city" placeholder="按城市划分.zip/按城市划分/城市名.shp" :disabled="blocked"/></label>
    <div v-if="selected.includes('events')" class="fetch-event-fields"><label class="fetch-field">事件编号<input v-model="eventCodes" placeholder="例如 EMSR927，留空获取最新事件" :disabled="blocked"/></label><label class="fetch-field">事件数量<input v-model.number="eventLimit" type="number" min="1" max="100" :disabled="blocked"/></label></div>
    <div class="fetch-field save-location-field"><span>保存位置</span><button v-pan-field class="secondary-button accent-button" :title="directoryName||'选择本地成果保存文件夹'" :disabled="blocked||!directoryPicker()" @click="chooseDirectory">选择文件夹</button></div>
    <p v-if="directoryName" class="field-hint" :title="directoryName">已选文件夹：{{ directoryName }}</p>
    <p class="field-hint">{{ saveMode==='directory'?'成果写入所选文件夹后，自动在后台保存至数据库。':'逐个下载并确认本地保存后，再在后台留存至数据库。保存位置由浏览器下载设置或另存为对话框决定。' }}</p>
    <button v-pan-field class="primary-button fetch-start accent-button" :disabled="!selected.length || blocked || drawing" title="进度按数据源阶段估算" @click="start"><AppIcon name="download" :size="16"/>{{ running ? `正在获取数据…… ${progress}%` : saving ? '正在保存到本地……' : '获取数据' }}</button>
    <p v-if="running" class="field-hint" role="status">{{ job?.progress?.stage||'等待任务启动' }}<small v-if="job?.progress?.detail"> · {{ job.progress.detail }}</small><span v-if="job?.progress?.idle_seconds"> · {{ job.progress.idle_seconds }} 秒无新进度，仍在等待；连续无响应将自动停止。</span></p><button v-if="running" class="secondary-button" @click="job&&api.cancelFetch(job.id).then(value=>{job=value;void poll()}).catch(value=>error=errorMessage(value))">取消获取</button>
    <p v-if="error" class="inline-error" role="alert">{{ error }}</p>
    <button v-if="saving&&saveController" class="secondary-button" @click="saveController.abort()">取消本地保存</button><div v-if="files.length" class="fetch-products"><button v-for="file in files" :key="file.name" :disabled="saving" @click="downloadFile(file.name)"><AppIcon name="download" :size="14"/><span>{{ file.name }}</span><AppIcon v-if="downloaded.includes(file.name)||localSaved" name="check" :size="14"/></button></div>
    <button v-if="files.length&&saveMode==='directory'&&!localSaved&&!running" class="secondary-button" :disabled="saving" @click="saveAll">重试本地保存</button>
    <button v-if="files.length&&saveMode==='browser'&&!localSaved" class="secondary-button" :disabled="downloaded.length!==files.length||saving" @click="confirmSaved">已完成本地保存，后台入库</button>
    <p v-if="job?.archive" class="fetch-archive-status" role="status">{{ job.archive.message }}<button v-if="job.archive.status==='failed'" class="secondary-button" @click="archive">重试入库</button></p>
  <Teleport v-if="picker" to="#agent-panel-overlays"><RangePicker :kind="picker" :layers="layers" :selection="selection" @close="picker=undefined" @draw="emit('draw')" @choose="emit('selection',$event)"/></Teleport>
  </div>
</template>
