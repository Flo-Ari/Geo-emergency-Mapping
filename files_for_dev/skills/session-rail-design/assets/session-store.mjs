const COLORS = ['#48BEFE', '#A8A1EC', '#F0B788', '#9ED8B5', '#EAA8C6', '#C9C581'];
const EFFORTS = ['low', 'medium', 'high'];
const clone = value => structuredClone(value);
const positive = value => Number.isSafeInteger(value) && value > 0;
const text = value => typeof value === 'string' && value.trim().length > 0;

export function sessionGlyph(ordinal) {
  if (!positive(ordinal)) throw new RangeError('ordinal must be a positive safe integer');
  return ordinal <= 26 ? String.fromCharCode(64 + ordinal) : String(ordinal - 26);
}

/** Keep groups contiguous even when a member is pinned. */
export function orderedSessions(sessions) {
  const buckets = new Map();
  for (const session of sessions) {
    const key = session.groupId === null ? `session:${session.id}` : `group:${session.groupId}`;
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(session);
  }
  return [...buckets.values()]
    .sort((a, b) => Number(b.some(s => s.pinned)) - Number(a.some(s => s.pinned))
      || Math.min(...a.map(s => s.ordinal)) - Math.min(...b.map(s => s.ordinal)))
    .flatMap(bucket => bucket.sort((a, b) => Number(b.pinned) - Number(a.pinned) || a.ordinal - b.ordinal))
    .map(clone);
}

export function validSessionData(data) {
  if (!data || data.version !== 1 || !positive(data.sequence)
    || !Array.isArray(data.sessions) || !data.sessions.length || !Array.isArray(data.groups)) return false;
  const groups = data.groups;
  if (!groups.every(g => g && text(g.id) && text(g.name) && /^#[0-9a-f]{6}$/i.test(g.color))
    || new Set(groups.map(g => g.id)).size !== groups.length) return false;
  const groupIds = new Set(groups.map(g => g.id));
  const sessions = data.sessions;
  if (new Set(sessions.map(s => s?.id)).size !== sessions.length
    || new Set(sessions.map(s => s?.ordinal)).size !== sessions.length) return false;
  return sessions.every(s => s && text(s.id) && positive(s.ordinal) && s.ordinal <= data.sequence
    && text(s.title) && typeof s.pinned === 'boolean' && EFFORTS.includes(s.effort)
    && (s.groupId === null || groupIds.has(s.groupId))
    && Number.isSafeInteger(s.messageSequence) && s.messageSequence >= 0
    && Array.isArray(s.messages) && new Set(s.messages.map(m => m?.id)).size === s.messages.length
    && s.messages.every(m => m && text(m.id) && ['user', 'assistant'].includes(m.role) && typeof m.text === 'string'))
    && sessions.some(s => s.id === data.activeId);
}

/** Inject storage and an account-scoped key; no global browser state is required. */
export function createSessionStore({ storage, key = 'chat.sessions.v1', idFactory = () => crypto.randomUUID() } = {}) {
  const listeners = new Set();
  let error = '', blocked = false;
  const newSession = ordinal => ({
    id: `s-${idFactory()}`, ordinal, title: `新会话 ${sessionGlyph(ordinal)}`,
    pinned: false, groupId: null, effort: 'medium', messages: [], messageSequence: 0,
  });
  const first = newSession(1);
  let state = { version: 1, sequence: 1, activeId: first.id, sessions: [first], groups: [] };
  try {
    const raw = storage?.getItem(key);
    if (raw !== null && raw !== undefined) {
      const parsed = JSON.parse(raw);
      if (!validSessionData(parsed)) throw new Error('Invalid session data');
      state = parsed;
    }
  } catch {
    blocked = true;
    error = '无法读取会话存储；原数据未覆盖。';
  }
  function save() {
    if (!storage || blocked) return;
    try { storage.setItem(key, JSON.stringify(state)); error = ''; }
    catch { error = '会话暂未保存：存储不可用或空间不足。'; }
  }
  const notify = () => {
    for (const listener of listeners) listener({ state: clone(state), error });
  };
  const changed = () => { save(); notify(); return true; };
  const find = id => state.sessions.find(s => s.id === id);
  const api = {
    snapshot: () => clone(state),
    get error() { return error; },
    get sessions() { return orderedSessions(state.sessions); },
    subscribe(listener) {
      listeners.add(listener); listener({ state: clone(state), error });
      return () => listeners.delete(listener);
    },
    create() {
      const session = newSession(state.sequence + 1);
      if (find(session.id)) throw new Error('idFactory returned a duplicate session ID');
      state.sequence = session.ordinal;
      state.sessions.push(session); state.activeId = session.id;
      changed(); return session.id;
    },
    select(id) { if (!find(id)) return false; state.activeId = id; return changed(); },
    rename(id, name) {
      const session = find(id);
      if (!session || !text(name)) return false;
      session.title = name.trim().slice(0, 80); return changed();
    },
    togglePin(id) {
      const session = find(id); if (!session) return false;
      session.pinned = !session.pinned; return changed();
    },
    setEffort(id, effort) {
      const session = find(id); if (!session || !EFFORTS.includes(effort)) return false;
      session.effort = effort; return changed();
    },
    setGroup(id, groupId) {
      const session = find(id);
      if (!session || (groupId !== null && !state.groups.some(g => g.id === groupId))) return false;
      session.groupId = groupId; return changed();
    },
    createGroup(id, name) {
      if (!find(id) || !text(name)) return false;
      const clean = name.trim().slice(0, 40);
      let group = state.groups.find(g => g.name === clean);
      if (!group) {
        group = { id: `g-${idFactory()}`, name: clean, color: COLORS[state.groups.length % COLORS.length] };
        if (state.groups.some(g => g.id === group.id)) throw new Error('idFactory returned a duplicate group ID');
        state.groups.push(group);
      }
      find(id).groupId = group.id; changed(); return group.id;
    },
    renameGroup(id, name) {
      const group = state.groups.find(g => g.id === id);
      if (!group || !text(name)) return false;
      group.name = name.trim().slice(0, 40); return changed();
    },
    remove(id) {
      const sorted = api.sessions;
      const index = sorted.findIndex(s => s.id === id);
      if (index < 0) return false;
      // Create the replacement before removing the last session, so a factory error is atomic.
      let replacement;
      if (state.sessions.length === 1) {
        replacement = newSession(state.sequence + 1);
        if (find(replacement.id)) throw new Error('idFactory returned a duplicate session ID');
      }
      state.sessions = state.sessions.filter(s => s.id !== id);
      if (replacement) {
        state.sequence = replacement.ordinal;
        state.sessions.push(replacement); state.activeId = replacement.id;
      } else if (state.activeId === id) {
        const remaining = sorted.filter(s => s.id !== id);
        state.activeId = remaining[Math.min(index, remaining.length - 1)].id;
      }
      return changed();
    },
    appendMessage(id, message) {
      const session = find(id);
      if (!session || !message || !['user', 'assistant'].includes(message.role) || typeof message.text !== 'string') return false;
      const entry = { id: `${id}:m-${session.messageSequence + 1}`, role: message.role, text: message.text };
      // Store attachment metadata, never binary File objects or temporary object URLs.
      if (message.attachments !== undefined) entry.attachments = JSON.parse(JSON.stringify(message.attachments));
      session.messageSequence++;
      session.messages.push(entry);
      if (message.role === 'user' && message.text.trim() && session.title === `新会话 ${sessionGlyph(session.ordinal)}`) {
        session.title = message.text.trim().slice(0, 24);
      }
      return changed();
    },
    retrySave() { save(); notify(); return !error; },
    allowOverwriteInvalidStorage() { blocked = false; error = ''; return api.retrySave(); },
  };
  return api;
}
