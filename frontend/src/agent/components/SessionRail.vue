<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { panField as vPanField } from '../../directives/panField'
import { ElDialog } from 'element-plus'
import AppIcon from '../../components/AppIcon.vue'
import { sessionGlyph, type ChatSession, type SessionManager } from '../useChatSessions'
const props = defineProps<{ manager: SessionManager; disabled: boolean }>()
const sessions = computed(() => props.manager.sessions.value)
const list = ref<HTMLElement>()
const canUp = ref(false), canDown = ref(false)
let observer: ResizeObserver | undefined
function syncScroll() { const el = list.value; if (el) { canUp.value = el.scrollTop > 1; canDown.value = el.scrollTop + el.clientHeight < el.scrollHeight - 1 } }
function scroll(direction: number) { list.value?.scrollBy({ top: direction * 100, behavior: 'smooth' }) }
watch(sessions, async () => { await nextTick(); syncScroll() }, { deep: true })
const groups = computed(() => props.manager.data.value.groups)
const activeId = computed(() => props.manager.data.value.activeId)
const menu = ref<{ id: string; x: number; y: number }>()
const dialog = ref<'rename' | 'group' | 'group-name'>('rename')
const dialogOpen = ref(false)
const targetId = ref('')
const name = ref('')
const groupId = ref('')
const target = computed(() => props.manager.data.value.sessions.find(s => s.id === targetId.value))
const dialogTitle = computed(() => dialog.value === 'rename' ? '重命名会话' : dialog.value === 'group' ? '会话分组' : '修改组名')
function groupFor(session: ChatSession) { return groups.value.find(g => g.id === session.groupId) }
function label(session: ChatSession) { return [groupFor(session)?.name, session.title, session.pinned ? '已置顶' : ''].filter(Boolean).join(' · ') }
function openMenu(event: MouseEvent, id: string) {
  if (props.disabled) return
  if (menu.value?.id === id) { menu.value = undefined; return }
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  menu.value = { id, x: rect.right + 8, y: Math.min(rect.top, window.innerHeight - 220) }
}
function edit(kind: 'rename' | 'group' | 'group-name') {
  if (!menu.value) return
  targetId.value = menu.value.id
  const session = props.manager.data.value.sessions.find(s => s.id === targetId.value)!
  name.value = kind === 'rename' ? session.title : kind === 'group-name' ? groupFor(session)?.name ?? '' : ''
  groupId.value = session.groupId ?? ''
  dialog.value = kind; dialogOpen.value = true; menu.value = undefined
}
function save() {
  if (props.disabled || !target.value) return
  if (dialog.value === 'rename') { if (!name.value.trim()) return; props.manager.rename(targetId.value, name.value) }
  if (dialog.value === 'group-name') { if (!name.value.trim() || !target.value.groupId) return; props.manager.renameGroup(target.value.groupId, name.value) }
  if (dialog.value === 'group') {
    if (groupId.value === 'new') { if (!name.value.trim()) return; props.manager.createGroup(targetId.value, name.value) }
    else props.manager.group(targetId.value, groupId.value || null)
  }
  dialogOpen.value = false
}
function closeOnOutside(event: PointerEvent) { if (!(event.target as HTMLElement).closest('.session-menu, .session-more')) menu.value = undefined }
function closeOnEscape(event: KeyboardEvent) { if (event.key === 'Escape') menu.value = undefined }
onMounted(() => { observer = new ResizeObserver(syncScroll); observer.observe(list.value!); syncScroll(); document.addEventListener('pointerdown', closeOnOutside); document.addEventListener('keydown', closeOnEscape) })
onBeforeUnmount(() => { observer?.disconnect(); document.removeEventListener('pointerdown', closeOnOutside); document.removeEventListener('keydown', closeOnEscape) })
</script>
<template>
  <nav class="session-rail" aria-label="会话管理">
    <button v-pan-field class="new-session accent-button" aria-label="新建会话" title="新建会话" :disabled="disabled" @click="manager.create()"><AppIcon name="plus" :size="19"/></button>
    <button v-if="canUp" v-pan-field class="session-scroll up accent-button" aria-label="向上滚动会话" @click="scroll(-1)">▴</button>
    <div ref="list" class="session-list" @scroll="syncScroll">
      <div v-for="session in sessions" :key="session.id" class="session-row" :class="{ active: activeId === session.id, grouped: session.groupId }" :style="{ '--group-color': groupFor(session)?.color ?? '#48BEFE' }" :title="label(session)">
        <button class="session-avatar" :aria-label="label(session)" :aria-current="activeId === session.id ? 'true' : undefined" :disabled="disabled" @click="manager.select(session.id)">{{ sessionGlyph(session.ordinal) }}<i v-if="session.pinned" class="session-pin" aria-hidden="true"></i></button>
        <button class="session-more" :aria-label="`管理会话 ${sessionGlyph(session.ordinal)}`" aria-haspopup="menu" :aria-expanded="menu?.id === session.id" :disabled="disabled" @click.stop="openMenu($event, session.id)"><AppIcon name="more" :size="15"/></button>
      </div>
    </div>
    <button v-if="canDown" v-pan-field class="session-scroll down accent-button" aria-label="向下滚动会话" @click="scroll(1)">▾</button>
  </nav>
  <Teleport to="body">
    <div v-if="menu" class="session-menu" role="menu" aria-label="会话操作" :style="{ left: `${menu.x}px`, top: `${menu.y}px` }">
      <button :disabled="disabled" role="menuitem" @click="edit('rename')">重命名</button>
      <button :disabled="disabled" role="menuitem" @click="manager.togglePin(menu.id); menu = undefined">{{ manager.data.value.sessions.find(s => s.id === menu?.id)?.pinned ? '取消置顶' : '置顶' }}</button>
      <button :disabled="disabled" role="menuitem" @click="edit('group')">分组</button>
      <button v-if="manager.data.value.sessions.find(s => s.id === menu?.id)?.groupId" :disabled="disabled" role="menuitem" @click="edit('group-name')">组名</button>
      <button class="danger-action" :disabled="disabled" role="menuitem" @click="manager.remove(menu.id); menu = undefined">删除</button>
    </div>
  </Teleport>
  <ElDialog v-model="dialogOpen" :title="dialogTitle" width="360px">
    <form class="session-edit-form" @submit.prevent="save">
      <template v-if="dialog === 'group'"><label for="session-group">选择分组</label><AppSelect id="session-group" v-model="groupId"><option value="">不分组</option><option v-for="group in groups" :key="group.id" :value="group.id">{{ group.name }}</option><option value="new">新建分组…</option></AppSelect></template>
      <template v-if="dialog !== 'group' || groupId === 'new'"><label for="session-name">{{ dialog === 'rename' ? '会话名称' : '组名' }}</label><input id="session-name" v-model="name" :maxlength="dialog === 'rename' ? 80 : 40" required autocomplete="off"/></template>
      <div class="dialog-actions"><button class="secondary-button" type="button" @click="dialogOpen = false">取消</button><button class="primary-button" type="submit">保存</button></div>
    </form>
  </ElDialog>
</template>
