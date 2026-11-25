import { computed, ref, watch } from 'vue'
import type { ChatMessage } from '../types/workspace'

export type ThinkingEffort = 'low' | 'medium' | 'high'
export interface ChatSession { id: string; ordinal: number; title: string; pinned: boolean; groupId: string | null; effort: ThinkingEffort; messages: ChatMessage[] }
export interface SessionGroup { id: string; name: string; color: string }
interface SessionData { version: 1; sequence: number; activeId: string; sessions: ChatSession[]; groups: SessionGroup[] }
type Storage = Pick<globalThis.Storage, 'getItem' | 'setItem'>
export const SESSION_KEY = 'geoinfoagent.chat-sessions.v1'
const colors = ['#48BEFE', '#A8A1EC', '#F0B788', '#9ED8B5', '#EAA8C6', '#C9C581']
export function sessionGlyph(ordinal: number) { return ordinal <= 26 ? String.fromCharCode(64 + ordinal) : String(ordinal - 26) }
export function orderedSessions(sessions: ChatSession[]) {
  const buckets = new Map<string, ChatSession[]>()
  for (const session of sessions) {
    const key = session.groupId ?? session.id
    const bucket = buckets.get(key) ?? []
    bucket.push(session); buckets.set(key, bucket)
  }
  return [...buckets.values()].sort((a, b) => Number(b.some(s => s.pinned)) - Number(a.some(s => s.pinned)) || Math.min(...a.map(s => s.ordinal)) - Math.min(...b.map(s => s.ordinal)))
    .flatMap(bucket => bucket.sort((a, b) => Number(b.pinned) - Number(a.pinned) || a.ordinal - b.ordinal))
}
function initialData(): SessionData {
  return { version: 1, sequence: 1, activeId: 's-1', sessions: [{ id: 's-1', ordinal: 1, title: '新会话 A', pinned: false, groupId: null, effort: 'medium', messages: [] }], groups: [] }
}
function validData(value: unknown): value is SessionData {
  if (!value || typeof value !== 'object') return false
  const d = value as SessionData
  if (d.version !== 1 || !Number.isSafeInteger(d.sequence) || !Array.isArray(d.sessions) || !d.sessions.length || !Array.isArray(d.groups)) return false
  const validGroups = d.groups.every(g => g && typeof g.id === 'string' && typeof g.name === 'string' && /^#[0-9a-f]{6}$/i.test(g.color))
  const groupIds = new Set(d.groups.map(g => g?.id))
  return validGroups && new Set(d.sessions.map(s => s?.id)).size === d.sessions.length && d.sessions.every(s => s && typeof s.id === 'string' && Number.isSafeInteger(s.ordinal) && s.ordinal > 0 && s.ordinal <= d.sequence && typeof s.title === 'string' && typeof s.pinned === 'boolean' && (s.groupId === null || groupIds.has(s.groupId)) && ['low', 'medium', 'high'].includes(s.effort) && Array.isArray(s.messages) && s.messages.every(m => m && Number.isSafeInteger(m.id) && ['user', 'assistant'].includes(m.role) && typeof m.text === 'string')) && d.sessions.some(s => s.id === d.activeId)
}
export function useChatSessions(suppliedStorage?: Storage) {
  let storage: Storage | undefined = suppliedStorage
  const storageError = ref('')
  let loaded = initialData()
  try {
    storage ??= globalThis.localStorage
    const raw = storage?.getItem(SESSION_KEY)
    if (raw) {
      const parsed: unknown = JSON.parse(raw)
      if (validData(parsed)) loaded = parsed
      else storageError.value = '无法读取已保存的会话，请检查浏览器存储。'
    }
  } catch { storageError.value = '浏览器会话存储暂不可用。' }
  const data = ref<SessionData>(loaded)
  const current = computed(() => data.value.sessions.find(s => s.id === data.value.activeId)!)
  const sessions = computed(() => orderedSessions(data.value.sessions))
  watch(data, value => {
    try { storage?.setItem(SESSION_KEY, JSON.stringify(value)); storageError.value = '' }
    catch { storageError.value = '会话暂未保存，浏览器存储空间不足或不可用。' }
  }, { deep: true, flush: 'sync' })
  function create() {
    const ordinal = ++data.value.sequence
    const session: ChatSession = { id: `s-${ordinal}`, ordinal, title: `新会话 ${sessionGlyph(ordinal)}`, pinned: false, groupId: null, effort: 'medium', messages: [] }
    data.value.sessions.push(session); data.value.activeId = session.id
    return session.id
  }
  function select(id: string) { if (data.value.sessions.some(s => s.id === id)) data.value.activeId = id }
  function find(id: string) { return data.value.sessions.find(s => s.id === id) }
  function rename(id: string, name: string) { const s = find(id); if (s && name.trim()) s.title = name.trim().slice(0, 80) }
  function togglePin(id: string) { const s = find(id); if (s) s.pinned = !s.pinned }
  function group(id: string, groupId: string | null) { const s = find(id); if (s && (groupId === null || data.value.groups.some(g => g.id === groupId))) s.groupId = groupId }
  function createGroup(id: string, name: string) {
    if (!name.trim() || !find(id)) return
    const existing = data.value.groups.find(g => g.name === name.trim())
    if (existing) { group(id, existing.id); return }
    const newGroup = { id: `g-${crypto.randomUUID()}`, name: name.trim().slice(0, 40), color: colors[data.value.groups.length % colors.length]! }
    data.value.groups.push(newGroup); group(id, newGroup.id)
  }
  function renameGroup(id: string, name: string) { const g = data.value.groups.find(g => g.id === id); if (g && name.trim()) g.name = name.trim().slice(0, 40) }
  function remove(id: string) {
    const index = data.value.sessions.findIndex(s => s.id === id)
    if (index < 0) return
    const wasActive = data.value.activeId === id
    data.value.sessions.splice(index, 1)
    if (!data.value.sessions.length) create()
    else if (wasActive) data.value.activeId = data.value.sessions[Math.min(index, data.value.sessions.length - 1)]!.id
  }
  function setEffort(effort: ThinkingEffort) { if (['low', 'medium', 'high'].includes(effort)) current.value.effort = effort }
  function append(role: ChatMessage['role'], text: string, attachments?: string[]) {
    const s = current.value
    s.messages.push({ id: (s.messages.at(-1)?.id ?? 0) + 1, role, text, ...(attachments?.length?{attachments}:{}) })
    if (s.messages.length > 80) s.messages.splice(0, s.messages.length - 80)
    if (role === 'user' && s.title === `新会话 ${sessionGlyph(s.ordinal)}`) s.title = text.slice(0, 24)
  }
  return { data, current, sessions, storageError, create, select, rename, togglePin, group, createGroup, renameGroup, remove, setEffort, append }
}
export type SessionManager = ReturnType<typeof useChatSessions>
