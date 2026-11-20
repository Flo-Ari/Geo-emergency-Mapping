<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
import type {ThinkingEffort} from '../composables/useChatSessions'
import {panField as vPanField} from '../directives/panField'
const props=defineProps<{modelValue:ThinkingEffort;disabled:boolean;connected:boolean}>(),emit=defineEmits<{'update:modelValue':[ThinkingEffort]}>()
const open=ref(false),root=ref<HTMLElement>(),labels={low:'低',medium:'中',high:'高'} as const
function select(value:ThinkingEffort){emit('update:modelValue',value);open.value=false}
function outside(event:PointerEvent){if(!root.value?.contains(event.target as Node))open.value=false}
function keyboard(event:KeyboardEvent){if(event.key==='Escape'){open.value=false;event.stopPropagation()}else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();open.value=true;const keys=Object.keys(labels) as ThinkingEffort[];const index=keys.indexOf(props.modelValue);emit('update:modelValue',keys[(index+(event.key==='ArrowDown'?1:2))%3]!)}else if(event.key==='Enter'&&open.value){event.preventDefault();open.value=false}}
onMounted(()=>document.addEventListener('pointerdown',outside));onBeforeUnmount(()=>document.removeEventListener('pointerdown',outside))
</script>
<template><div ref="root" class="effort-picker" @keydown="keyboard"><button v-pan-field id="thinking-effort" class="effort-control accent-button" role="combobox" type="button" aria-label="大模型思考强度" aria-haspopup="listbox" :aria-expanded="open" :aria-disabled="disabled" :disabled="disabled" :title="connected?'大模型思考强度':'配置模型 API 后生效'" @click="open=!open">{{ labels[modelValue] }} ▾</button><div v-if="open" class="effort-options normal-glass" role="listbox" aria-label="选择思考强度"><button v-for="(label,key) in labels" :key="key" type="button" role="option" :aria-selected="modelValue===key" @click="select(key)">{{ label }}</button></div></div></template>
