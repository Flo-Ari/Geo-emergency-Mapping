<script setup lang="ts">
import { reactive,watch } from 'vue'
import { ElDialog } from 'element-plus'
import { api, errorMessage } from '../api/client'
import AppIcon from './AppIcon.vue'
const props=defineProps<{incoming?:File}>()
watch(()=>props.incoming,file=>{if(file){form.file=file;form.name=file.name.replace(/\.[^.]+$/,'');form.source='用户拖入'}},{flush:'post'})
const open = defineModel<boolean>({ default: false })
const emit = defineEmits<{ imported: [message: string] }>()
const form = reactive({ token: '', name: '', source: '', file: undefined as File | undefined, busy: false, error: '' })
function chooseFile(event: Event) { form.file = (event.target as HTMLInputElement).files?.[0] }
function clearSecrets() { form.token = ''; form.error = ''; form.file = undefined }
async function submit() {
  if (!form.file || !form.token.trim() || !form.name.trim() || !form.source.trim()) {
    form.error = '请填写文件、数据集名称、来源和管理员令牌。'
    return
  }
  if (form.file.size > 2 * 1024 * 1024) { form.error = '文件不能超过 2 MiB。'; return }
  form.busy = true; form.error = ''
  const data = new FormData()
  data.append('file', form.file); data.append('name', form.name.trim()); data.append('source', form.source.trim()); data.append('srid', '4326')
  try {
    let vector=false
    if(/\.(geojson|json)$/i.test(form.file.name)){
      const parsed=JSON.parse(await form.file.text())
      vector=parsed.features?.some((f:{geometry?:{type:string};properties?:{name?:string;category?:string}})=>f.geometry?.type!=='Point'||!f.properties?.name||!f.properties?.category)??false
    }
    if(vector)data.delete('srid')
    const result = vector?await api.uploadVectors(data,form.token.trim()):await api.upload(data, form.token.trim())
    open.value = false
    emit('imported', result.duplicate ? '该文件已导入，未重复写入。' : `已导入 ${result.dataset.feature_count} 个要素。`)
  } catch (error) { form.error = errorMessage(error) }
  finally { form.busy = false }
}
</script>
<template>
  <ElDialog append-to-body v-model="open" title="导入空间数据" width="min(480px, calc(100vw - 32px))" align-center destroy-on-close :close-on-click-modal="!form.busy" :close-on-press-escape="!form.busy" :show-close="!form.busy" @closed="clearSecrets">
    <form class="import-form" @submit.prevent="submit"><p class="dialog-description">导入 WGS84 坐标系的点、线、面数据。支持 GeoJSON 或 UTF-8 CSV，最多 2 MiB、5000 条。</p>
      <label class="file-picker"><AppIcon name="upload" :size="25"/><strong>{{ form.file?.name ?? '选择数据文件' }}</strong><span>.geojson / .json / .csv</span><input :disabled="form.busy" type="file" accept=".geojson,.json,.csv" aria-label="数据文件" @change="chooseFile"/></label>
      <label for="import-name">数据集名称</label><input id="import-name" v-model="form.name" maxlength="120" required placeholder="例如：武汉公共服务设施"/>
      <label for="import-source">数据来源与许可</label><input id="import-source" v-model="form.source" maxlength="500" required placeholder="说明来源及使用许可"/>
      <label for="import-token">管理员令牌</label><input id="import-token" v-model="form.token" type="password" required autocomplete="off" placeholder="仅保存在当前弹窗内存中"/>
      <p class="field-hint">经度在前、纬度在后；不自动转换 GCJ-02 / BD-09。</p><p v-if="form.error" class="inline-error" role="alert">{{ form.error }}</p>
      <div class="dialog-actions"><button class="secondary-button" type="button" :disabled="form.busy" @click="open = false">取消</button><button class="primary-button" type="submit" :disabled="form.busy">{{ form.busy ? '正在校验与导入…' : '校验并导入' }}</button></div>
    </form>
  </ElDialog>
</template>
