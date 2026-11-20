<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import {symbolLabels,type MapSymbol} from '../mapInteractions'
import {panField as vPanField} from '../directives/panField'
defineProps<{symbol:MapSymbol;moving:boolean}>()
const emit=defineEmits<{close:[];remove:[];move:[];update:[Partial<MapSymbol>]}>()
</script>
<template><section class="symbol-editor normal-glass" aria-label="编辑指示符号"><header><h3>{{ symbolLabels[symbol.kind] }}</h3><button class="icon-button compact" aria-label="关闭符号编辑" @click="emit('close')"><AppIcon name="close" :size="14"/></button></header><div><button v-pan-field class="secondary-button accent-button" @click="emit('update',{scale:Math.min(8,(symbol.scale??1)*1.2)})">放大</button><button v-pan-field class="secondary-button accent-button" @click="emit('update',{scale:Math.max(.25,(symbol.scale??1)/1.2)})">缩小</button><button class="secondary-button danger-action" @click="emit('remove')">删除</button></div><div><label>旋转 <input type="number" :value="symbol.rotation??0" aria-label="指示符号旋转角度" min="-360" max="360" step="5" @input="emit('update',{rotation:Number(($event.target as HTMLInputElement).value)||0})"/> °</label><button v-pan-field class="secondary-button accent-button" aria-label="旋转指示符号 90 度" @click="emit('update',{rotation:((symbol.rotation??0)+90)%360})">↻ 90°</button></div><div><button v-pan-field class="secondary-button accent-button" @click="emit('move')">{{ moving?'取消移动':'移动位置' }}</button></div><small>{{ moving?'符号已跟随鼠标移动，单击地图确认位置。':'双击地图上的符号可移动，再次单击确认。' }}</small></section></template>
