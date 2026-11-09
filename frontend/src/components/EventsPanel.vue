<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import {mergeResources} from '../resourceFeed'
import {api,errorMessage} from '../api/client'
import ResourceThumbnail from './ResourceThumbnail.vue'
import type {ExternalResource} from '../types/external'
const emit=defineEmits<{resource:[ExternalResource];acquired:[]}>()
const items=ref<ExternalResource[]>([]),next=ref<number|null>(),busy=ref(false),error=ref('')
const names={satellite:'卫星影像',model:'三维模型',line:'线要素',polygon:'面要素',point:'点要素',text:'文字信息'}
let timer:ReturnType<typeof setInterval>|undefined,disposed=false
async function load(more=false){if(busy.value)return;busy.value=true;try{const updateCursor=more||items.value.length<=20;const result=await api.externalResources(more?next.value??undefined:undefined);if(disposed)return;const fresh=result.items.filter(r=>!items.value.some(old=>old.id===r.id));items.value=mergeResources(items.value,result.items,'imported_at');if(updateCursor)next.value=result.next;error.value='';if(fresh.some(r=>r.layer_id))emit('acquired')}catch(e){error.value=errorMessage(e)}finally{busy.value=false}}
function date(value:string){return new Date(value).toLocaleString('zh-CN',{hour12:false})}
onMounted(()=>{void load();timer=setInterval(()=>void load(),20000)});onBeforeUnmount(()=>{disposed=true;clearInterval(timer)})
</script>
<template><section class="events-panel"><p class="field-hint">第三方单位经 API 接入的资源动态。类型示意图不代表资源真实影像。</p><article v-for="item in items" :key="item.id" class="resource-event" @click="emit('resource',item)"><ResourceThumbnail :type="item.resource_type"/><div><strong>{{ item.name }}</strong><small>{{ names[item.resource_type] }} · {{ item.importer }}</small><time>发现 {{ date(item.discovered_at) }}</time><time>导入成功 {{ date(item.imported_at) }}</time><b v-if="item.meta.synthetic" class="demo-badge">模拟</b></div><button class="text-button" :aria-label="`查看资源 ${item.name}`" @click.stop="emit('resource',item)">查看</button></article><p v-if="error" class="inline-error" role="alert">{{ error }}</p><button v-if="next||error" class="secondary-button" :disabled="busy" @click="load(!!next)">{{ busy?'正在读取…':error?'重试':'更多动态' }}</button></section></template>
