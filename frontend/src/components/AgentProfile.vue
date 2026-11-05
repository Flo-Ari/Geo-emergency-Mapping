<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElDialog } from 'element-plus'
import AppIcon from './AppIcon.vue'
import { panField as vPanField } from '../directives/panField'
import { api, errorMessage } from '../api/client'
import type { ModelStatus } from '../types/fetch'
defineProps<{ busy: boolean }>()
const emit = defineEmits<{ configured: [ModelStatus]; logout: [] }>()
const menu = ref(false), open = ref(false), pending = ref(false), error = ref(''), notice = ref('')
const status = ref<ModelStatus>({configured:false,base_url:'',model:'',protocol:'chat',send_reasoning:false})
const form = reactive({base_url:'',model:'',api_key:'',protocol:'chat' as 'chat'|'responses',send_reasoning:false})
async function load() { try { status.value = await api.modelConfig(); emit('configured',status.value) } catch(e) { error.value = errorMessage(e) } }
function settings() { Object.assign(form,{base_url:status.value.base_url,model:status.value.model,protocol:status.value.protocol,send_reasoning:status.value.send_reasoning,api_key:''}); error.value='';notice.value=''; menu.value=false;open.value=true }
async function save(test = false) {
  if (!form.base_url.trim() || !form.model.trim()) { error.value='请填写 API 基础地址与模型名称。';return }
  pending.value=true;error.value='';notice.value=''
  try { status.value=await api.saveModel({base_url:form.base_url,model:form.model,protocol:form.protocol,send_reasoning:form.send_reasoning,api_key:form.api_key||null});form.api_key='';emit('configured',status.value);if(test)await api.testModel();notice.value=test?'连接成功。':'模型配置已保存至本次会话。' }
  catch(e) { error.value=errorMessage(e) }
  finally { pending.value=false }
}
async function logout() { pending.value=true;error.value='';try {await api.logout();status.value={configured:false,base_url:'',model:'',protocol:'chat',send_reasoning:false};Object.assign(form,{...status.value,api_key:''});emit('configured',status.value);menu.value=false;emit('logout')}catch(e){error.value=errorMessage(e)}finally{pending.value=false} }
function outside(e:PointerEvent) { if(!(e.target as HTMLElement).closest('.agent-profile'))menu.value=false }
function escape(e:KeyboardEvent) {if(e.key==='Escape')menu.value=false}
onMounted(()=>{void load();document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape)})
onBeforeUnmount(()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)})
</script>
<template>
  <div class="agent-profile"><button v-pan-field class="workspace-avatar flow-glass" aria-label="智能体账户与模型设置" :aria-expanded="menu" aria-haspopup="menu" @click="menu=!menu"><AppIcon name="user" :size="23"/></button><section v-if="menu" class="profile-menu normal-glass" role="menu" aria-label="智能体设置"><p>{{ status.configured?status.model:'本地工作会话' }}</p><button v-pan-field class="flow-glass" role="menuitem" @click="settings"><AppIcon name="settings" :size="16"/>模型 API 配置</button><button v-pan-field class="flow-glass" role="menuitem" :disabled="busy||pending" @click="logout"><AppIcon name="logout" :size="16"/>登出</button><p v-if="error" role="alert">{{ error }}</p></section></div>
  <ElDialog v-model="open" title="智能体模型 API" width="460px" :close-on-click-modal="!pending" :close-on-press-escape="!pending" :show-close="!pending" @closed="form.api_key=''">
    <form class="model-settings" @submit.prevent="save()"><label for="model-endpoint">API 基础地址</label><input id="model-endpoint" v-model="form.base_url" placeholder="https://api.example.com/v1" required :disabled="pending"/><label for="model-protocol">接口协议</label><select id="model-protocol" v-model="form.protocol" :disabled="pending"><option value="chat">Chat Completions 兼容接口</option><option value="responses">Responses 接口</option></select><label for="model-name">模型名称</label><input id="model-name" v-model="form.model" placeholder="填写服务提供方的模型 ID" required :disabled="pending"/><label for="model-key">API Key</label><input id="model-key" v-model="form.api_key" type="password" autocomplete="off" placeholder="已配置时留空保留；本地服务可留空" :disabled="pending"/><label class="model-reasoning"><input v-model="form.send_reasoning" type="checkbox" :disabled="pending"/>发送思考强度参数（需模型支持）</label><p class="field-hint">密钥仅保留在后端当前会话，8 小时或服务重启后失效；登出时清除。保存后对话将使用此模型，GIS 查询通过受限工具执行。</p><p v-if="error" class="inline-error" role="alert">{{ error }}</p><p v-if="notice" class="model-notice" role="status">{{ notice }}</p><div class="dialog-actions"><button class="secondary-button" type="button" :disabled="pending" @click="save(true)">保存并测试</button><button class="primary-button" type="submit" :disabled="pending">{{ pending?'处理中…':'保存配置' }}</button></div></form>
  </ElDialog>
</template>
