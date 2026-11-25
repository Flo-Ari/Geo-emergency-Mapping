<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { panField as vPanField } from '../../directives/panField'
import AppIcon from '../../components/AppIcon.vue'
import { isSendKey } from '../chatInput'
import { attachmentAccept, readAttachment, type ChatAttachment } from '../attachments'
import type { SessionManager, ThinkingEffort as EffortLevel } from '../useChatSessions'
import type { ChatMessage, ThematicArtifact } from '../../types/workspace'
import SessionRail from './SessionRail.vue'
import ThinkingEffort from './ThinkingEffort.vue'
const props = defineProps<{ messages: ChatMessage[]; sessions: SessionManager; busy: boolean; connecting: boolean; agentBusy: boolean; modelConnected: boolean }>()
const emit = defineEmits<{ search: [string, ChatAttachment[]]; artifact: [ThematicArtifact] }>()
const composerInput=ref<HTMLTextAreaElement>()
function resizeComposer(){const el=composerInput.value;if(el){el.style.height='auto';el.style.height=`${Math.max(40,Math.min(150,el.scrollHeight))}px`}}
function composerKeydown(event:KeyboardEvent){if(isSendKey(event)){event.preventDefault();if(!event.repeat)search()}}
const input = ref(''), attachments=ref<ChatAttachment[]>([]), attachmentError=ref(''), fileInput=ref<HTMLInputElement>(), dragging=ref(false), reading=ref(false)
watch(input,async()=>{await nextTick();resizeComposer()})
async function addFiles(files:FileList|null) {
  if(!files||props.agentBusy||props.busy)return
  reading.value=true;attachmentError.value=''
  try{for(const file of Array.from(files)){if(attachments.value.length>=4)throw new Error('每次最多添加 4 个附件。');attachments.value.push(await readAttachment(file))}}catch(e){attachmentError.value=e instanceof Error?e.message:'附件读取失败'}finally{reading.value=false;if(fileInput.value)fileInput.value.value=''}
}
function drop(event:DragEvent){dragging.value=false;void addFiles(event.dataTransfer?.files??null)}
const effort = computed({ get: () => props.sessions.current.value.effort, set: (value: EffortLevel) => props.sessions.setEffort(value) })
watch(() => props.sessions.data.value.activeId, () => { input.value = '';attachments.value=[];attachmentError.value='' })
const chatLog = ref<HTMLElement>(), chatContent=ref<HTMLElement>(),canChatUp=ref(false),canChatDown=ref(false)
let chatObserver:ResizeObserver|undefined
function syncChatScroll(){const el=chatLog.value;if(el){canChatUp.value=el.scrollTop>1;canChatDown.value=el.scrollTop+el.clientHeight<el.scrollHeight-1}}
function scrollChat(direction:number){chatLog.value?.scrollBy({top:direction*Math.max(100,chatLog.value.clientHeight*.7),behavior:'smooth'})}
onMounted(()=>{chatObserver=new ResizeObserver(syncChatScroll);if(chatLog.value)chatObserver.observe(chatLog.value);if(chatContent.value)chatObserver.observe(chatContent.value);if(chatLog.value)chatLog.value.scrollTop=chatLog.value.scrollHeight;syncChatScroll()})
onBeforeUnmount(()=>chatObserver?.disconnect())
function search() {
  const text = input.value.trim() || (attachments.value.length ? '请分析所附文件。' : '')
  if(attachments.value.length&&!props.modelConnected){attachmentError.value='请先在右上角配置支持附件的模型 API。';return}
  if (!text || props.busy || props.agentBusy || reading.value) return
  emit('search', text, [...attachments.value])
  attachments.value=[];attachmentError.value=''
  input.value = ''
}
watch(() => [props.sessions.data.value.activeId, props.messages.length], async () => {
  await nextTick()
  if (chatLog.value) chatLog.value.scrollTop = chatLog.value.scrollHeight
  syncChatScroll()
})
</script>
<template>
<section class="workflow-content" aria-label="空间助手对话">
      <SessionRail :manager="sessions" :disabled="busy || connecting || agentBusy"/>
      <div class="chat-scroll-region">
       <button v-if="canChatUp" v-pan-field class="chat-scroll-cue up secondary-button" aria-label="向上滚动对话" @click="scrollChat(-1)">▴</button>
       <div ref="chatLog" class="chat-log" role="log" aria-live="polite" aria-relevant="additions" tabindex="0" aria-label="对话记录" @scroll="syncChatScroll"><div ref="chatContent" class="chat-log-content">
        <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role"><AppIcon v-if="message.role === 'assistant'" name="agent" :size="17"/><p>{{ message.text }}<a v-for="artifact in message.artifacts" :key="artifact.id" :href="artifact.url" class="chat-artifact" @click.prevent="emit('artifact',artifact)"><img :src="artifact.thumbnail" :alt="artifact.title"/><span>{{ artifact.title }} · 查看专题图</span></a><small v-if="message.attachments?.length" class="message-attachments">{{ message.attachments.join(' · ') }}</small></p></article>
        <span v-if="busy || agentBusy" class="query-pending" role="status">{{ agentBusy ? '正在处理需求…' : '正在查询空间数据…' }}</span>
       </div></div>
       <button v-if="canChatDown" v-pan-field class="chat-scroll-cue down secondary-button" aria-label="向下滚动对话" @click="scrollChat(1)">▾</button>
      </div>
      <form class="search-composer" :class="{ 'dragging-files':dragging }" @submit.prevent="search" @dragover.prevent="dragging=true" @dragleave.self="dragging=false" @drop.prevent="drop">
        <div v-if="attachments.length" class="chat-attachments"><span v-for="(file,index) in attachments" :key="index" :title="file.name"><img v-if="file.kind==='image'" :src="file.content" alt=""/><AppIcon v-else name="attachment" :size="14"/><b>{{ file.name }}</b><button type="button" :aria-label="`移除附件 ${file.name}`" @click="attachments.splice(index,1);attachmentError=''"><AppIcon name="close" :size="12"/></button></span></div>
        <label class="sr-only" for="quick-search">输入需求</label><div v-pan-field class="quick-search accent-button"><textarea id="quick-search" ref="composerInput" v-model="input" rows="1" placeholder="请输入您的需求……" maxlength="2000" :disabled="busy || agentBusy" aria-describedby="composer-key-hint" @keydown="composerKeydown"></textarea><span id="composer-key-hint" class="sr-only">Enter 发送，Shift + Enter 换行</span></div>
        <input ref="fileInput" class="sr-only" type="file" multiple :accept="attachmentAccept" aria-label="添加聊天附件" @change="addFiles(($event.target as HTMLInputElement).files)"/>
        <div class="composer-footer"><button v-pan-field class="icon-button compact accent-button attachment-button" type="button" aria-label="添加文件或图片" title="添加文件或图片，也可直接拖入（最多 4 个，每个 1 MiB）" :disabled="busy||agentBusy||reading" @click="fileInput?.click()"><AppIcon name="plus" :size="17"/></button><label class="sr-only" for="thinking-effort">大模型思考强度</label><ThinkingEffort v-model="effort" :disabled="busy||agentBusy" :connected="modelConnected"/><button v-pan-field class="send-button accent-button" type="submit" aria-label="发送需求" :disabled="busy || agentBusy || reading || (!input.trim()&&!attachments.length)"><AppIcon name="arrow" :size="17"/></button></div>
        <p v-if="attachmentError" class="attachment-error" role="alert">{{ attachmentError }}</p>
      </form>
    </section>
</template>
