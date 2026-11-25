import { describe, expect, it } from 'vitest'
import { SESSION_KEY, sessionGlyph, useChatSessions } from '../../../frontend/src/agent/useChatSessions'
function memoryStorage() {
  const values = new Map<string, string>()
  return { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => { values.set(key, value) } }
}
describe('local conversation management', () => {
  it('assigns stable A–Z and numeric icons without reusing deleted identities', () => {
    const manager = useChatSessions(memoryStorage())
    for (let n = 1; n < 28; n++) manager.create()
    expect(manager.sessions.value.map(s => sessionGlyph(s.ordinal))).toEqual([...Array.from('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), '1', '2'])
    manager.remove('s-2'); manager.create()
    expect(sessionGlyph(manager.current.value.ordinal)).toBe('3')
  })
  it('keeps messages, names, thinking preferences and active session across reloads', () => {
    const storage = memoryStorage(), manager = useChatSessions(storage)
    manager.append('user', '医院'); manager.append('assistant', '匹配 4 个点位。')
    manager.rename('s-1', '医疗设施'); manager.setEffort('high')
    manager.create(); manager.append('user', '学校'); manager.select('s-1')
    const restored = useChatSessions(storage)
    expect(restored.current.value.title).toBe('医疗设施')
    expect(restored.current.value.effort).toBe('high')
    expect(restored.current.value.messages.map(m => m.text)).toEqual(['医院', '匹配 4 个点位。'])
    expect(restored.sessions.value[1]?.messages[0]?.text).toBe('学校')
  })
  it('keeps groups contiguous when pinning, supports regrouping and shared group names', () => {
    const manager = useChatSessions(memoryStorage())
    manager.create(); manager.create(); manager.createGroup('s-1', '城市设施')
    const groupId = manager.data.value.groups[0]!.id
    manager.group('s-3', groupId); manager.togglePin('s-3')
    expect(manager.sessions.value.map(s => s.id)).toEqual(['s-3', 's-1', 's-2'])
    manager.renameGroup(groupId, '武汉'); expect(manager.data.value.groups[0]?.name).toBe('武汉')
    manager.group('s-1', null); expect(manager.sessions.value.map(s => s.id)).toEqual(['s-3', 's-1', 's-2'])
    manager.createGroup('s-2', '武汉'); expect(manager.data.value.groups).toHaveLength(1)
    expect(manager.sessions.value.map(s => s.id)).toEqual(['s-3', 's-2', 's-1'])
  })
  it('deletes inactive or active sessions and always leaves a selectable conversation', () => {
    const storage = memoryStorage(), manager = useChatSessions(storage)
    manager.create(); manager.remove('s-1'); expect(manager.current.value.id).toBe('s-2')
    manager.remove('s-2'); expect(manager.sessions.value).toHaveLength(1)
    expect(manager.current.value.id).toBe('s-3')
    expect(useChatSessions(storage).current.value.id).toBe('s-3')
  })
  it('handles damaged storage and reports failed persistence without losing the live chat', () => {
    const manager = useChatSessions({ getItem: () => '{bad', setItem: () => { throw new Error('quota') } })
    expect(manager.storageError.value).toBeTruthy()
    manager.append('user', '公园')
    expect(manager.current.value.messages[0]?.text).toBe('公园')
    expect(manager.storageError.value).toContain('暂未保存')
    const storage = memoryStorage(); storage.setItem(SESSION_KEY, '{"version":1,"sessions":[]}')
    expect(useChatSessions(storage).current.value.id).toBe('s-1')
  })
})
