import { ref, type Ref } from 'vue'
import { api, errorMessage } from '../api/client'
import { resourcePoint, isNewsResource } from '../resourceFeed'
import { bboxText } from '../viewport'
import { requestBrowserCommand } from './platformBridge'
import type { ChatAttachment } from './attachments'
import type { SessionManager } from './useChatSessions'
import type { WorkbenchState } from '../composables/useWorkbench'
import type { MapLayers } from '../composables/useMapLayers'
import type { useTaskMessages } from '../composables/useTaskMessages'
import type { ModelStatus } from '../types/fetch'
import type { ExternalResource } from '../types/external'
import type { PanelView, ChatMessage } from '../types/workspace'

interface ConversationHost {
  state: WorkbenchState
  sessions: SessionManager
  layers: MapLayers
  modelStatus: Ref<ModelStatus>
  pins: Ref<ExternalResource[]>
  feedTab: Ref<'live'|'news'>
  resourceRevision: Ref<number>
  taskMessages: ReturnType<typeof useTaskMessages>
  showView(view: PanelView): void
  openResource(item: ExternalResource): void
  message(role: ChatMessage['role'], text: string, attachments?: string[]): void
  query(): Promise<void>
}

/** The host supplies map/workspace adapters; conversation orchestration lives here. */
export function useAgentConversation(host: ConversationHost) {
const {state,sessions,layers,modelStatus,pins,feedTab,resourceRevision,taskMessages,showView,openResource,message,query}=host
const agentBusy=ref(false)
async function searchName(text: string, attachments: ChatAttachment[]=[]) {
  if (state.busy || agentBusy.value) return
  if(!state.viewport){message('assistant','请先将地图移动到可查看的区域。');return}
  if(!modelStatus.value.configured&&/火灾|森林/.test(text)&&/模板|专题图|制图/.test(text)){message('user',text);agentBusy.value=true;try{const result=await requestBrowserCommand('thematic.template',{template:/机位/.test(text)?'fire-positions':'fire-isolation'});message('assistant','已重新绘制临时图层并生成模板示意专题图，图层未保存，刷新后清除；未分析实际灾情。');sessions.current.value.messages.at(-1)!.artifacts=[result.artifact]}catch(e){message('assistant',errorMessage(e))}finally{agentBusy.value=false}return}
  if(!attachments.length){
    agentBusy.value=true
    try{const interpreted=await api.interpretInput(text,bboxText(state.viewport));if(interpreted.intent==='news'&&!modelStatus.value.configured){message('user',text);const news=await api.news(bboxText(state.viewport));pins.value=news.items.filter(resourcePoint).slice().reverse();feedTab.value='news';showView('live');message('assistant',news.warning||`已获取${news.place.name}的新闻。新闻坐标按来源或原文地名定位，无法确认位置的条目不在地图标注。`);return}const item=interpreted.record;if(item){message('user',text);message('assistant','已识别并记录为'+({damage:'灾损',rescue:'救援',command:'行动指令'}[item.category])+'实况，位置：'+item.location.name+'（'+item.location.precision+'）。');resourceRevision.value++;feedTab.value='live';showView('live');openResource(item);return}}
    catch(e){message('assistant','需求识别或信息获取未完成：'+errorMessage(e));return}finally{agentBusy.value=false}
  }
  if(!modelStatus.value.configured&&/新闻|资讯/.test(text)&&/查询|查看|最新|有哪些|周边|附近/.test(text)){
    message('user',text);feedTab.value='news';showView('live');message('assistant','已打开当前视图位置的地理新闻，内容从新闻源获取并每分钟更新。');return
  }
  if(modelStatus.value.configured){
    const history=sessions.current.value.messages.slice(-16).map(m=>({role:m.role,content:m.text.slice(0,6000)}))
    message('user',text,attachments.map(a=>a.name));agentBusy.value=true;taskMessages.publish('智能体任务：正在分析需求…','agent')
    try{const reply=await api.chat({text,history,bbox:bboxText(state.viewport),geometry:state.region??null,effort:sessions.current.value.effort,attachments});if(reply.result){layers.layerMode.value=false;state.result=reply.result;if(reply.query){const f=reply.query.filters;state.filters={name:f.name,category:f.category,dataset_id:f.dataset_id};state.region=reply.query.geometry??undefined;state.applied={filters:{...state.filters},region:state.region}}showView('results')}if(reply.news){pins.value=reply.news.items.filter(resourcePoint).slice().reverse();feedTab.value='news';showView('live')}if(reply.resource){resourceRevision.value++;feedTab.value=isNewsResource(reply.resource)?'news':'live';showView('live');openResource(reply.resource)}message('assistant',reply.text);if(reply.artifacts?.length)sessions.current.value.messages.at(-1)!.artifacts=reply.artifacts;taskMessages.publish('智能体任务：本轮分析已完成','agent')}catch(e){message('assistant',errorMessage(e));taskMessages.publish('智能体任务：处理失败，请查看对话','agent')}finally{agentBusy.value=false}
    return
  }
  layers.layerMode.value = false
  message('user', text)
  state.filters.name = text
  showView('results')
  await query()
}
return { agentBusy, searchName }
}
