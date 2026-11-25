import {beforeEach, expect, it, vi} from 'vitest'
import {nextTick, ref} from 'vue'
import {useAgentConversation} from '../../../frontend/src/agent/useAgentConversation'
import {useChatSessions} from '../../../frontend/src/agent/useChatSessions'
import {useWorkbench} from '../../../frontend/src/composables/useWorkbench'
import {api} from '../../../frontend/src/api/client'
import {requestBrowserCommand} from '../../../frontend/src/agent/platformBridge'

vi.mock('../../../frontend/src/api/client',()=>({
  api:{interpretInput:vi.fn(),chat:vi.fn(),news:vi.fn()},
  errorMessage:(error:Error)=>error.message,
}))
vi.mock('../../../frontend/src/agent/platformBridge',()=>({requestBrowserCommand:vi.fn()}))

function setup(configured=true){
  const sessions=useChatSessions({getItem:()=>null,setItem:vi.fn()})
  const {state}=useWorkbench()
  state.viewport=[114,30,115,31]
  const host={
    state,sessions,layers:{layerMode:ref(false)},
    modelStatus:ref({configured,base_url:'https://model.example',model:'fixture',protocol:'chat',send_reasoning:false}),
    pins:ref([]),feedTab:ref('live'),resourceRevision:ref(0),
    taskMessages:{publish:vi.fn()},showView:vi.fn(),openResource:vi.fn(),
    message:sessions.append,query:vi.fn().mockResolvedValue(undefined),
  } as unknown as Parameters<typeof useAgentConversation>[0]
  return {host,...useAgentConversation(host)}
}

beforeEach(()=>{
  vi.resetAllMocks()
  vi.mocked(api.interpretInput).mockResolvedValue({record:null,intent:'other'})
})

it('sends history and attachments, preserves artifacts and does not resend on viewport changes',async()=>{
  const {host,searchName,agentBusy}=setup()
  host.sessions.append('user','之前的需求')
  host.sessions.setEffort('high')
  const artifact={id:42,title:'成果',url:'/api/agent/platform/artifacts/42',thumbnail:'/api/agent/platform/artifacts/42'}
  vi.mocked(api.chat).mockResolvedValue({text:'已完成',artifacts:[artifact]})
  const attachments=[{name:'说明.txt',kind:'text' as const,content:'只作为数据'}]
  await searchName('按附件制图',attachments)
  expect(api.chat).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    text:'按附件制图',attachments,effort:'high',bbox:'114.0000000,30.0000000,115.0000000,31.0000000',
    history:[{role:'user',content:'之前的需求'}],
  }))
  expect(host.sessions.current.value.messages.at(-1)).toMatchObject({role:'assistant',text:'已完成',artifacts:[artifact]})
  host.state.viewport=[115,31,116,32]
  await nextTick()
  expect(api.chat).toHaveBeenCalledTimes(1)
  expect(agentBusy.value).toBe(false)
})

it('keeps the unconfigured model template shortcut on the browser command bridge',async()=>{
  const {host,searchName,agentBusy}=setup(false)
  const artifact={id:8,title:'火灾模板',url:'/result/8',thumbnail:'/result/8'}
  vi.mocked(requestBrowserCommand).mockResolvedValue({artifact})
  await searchName('给我火灾专题图模板')
  expect(requestBrowserCommand).toHaveBeenCalledExactlyOnceWith('thematic.template',{template:'fire-isolation'})
  expect(api.chat).not.toHaveBeenCalled()
  expect(host.sessions.current.value.messages.at(-1)?.artifacts).toEqual([artifact])
  expect(agentBusy.value).toBe(false)
})

it('releases the conversation lock and reports a model failure',async()=>{
  const {host,searchName,agentBusy}=setup()
  vi.mocked(api.chat).mockRejectedValue(new Error('测试连接中断'))
  await searchName('请查询医院')
  expect(agentBusy.value).toBe(false)
  expect(host.sessions.current.value.messages.at(-1)).toMatchObject({role:'assistant',text:'测试连接中断'})
})
