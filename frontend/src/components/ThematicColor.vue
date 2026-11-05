<script setup lang="ts">
import { computed } from 'vue'
import { ElColorPicker,ElConfigProvider } from 'element-plus'
import 'element-plus/es/components/color-picker/style/css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { parseRgba,type Rgba } from '../thematicLayout'
const props=defineProps<{modelValue:Rgba;label:string}>()
const emit=defineEmits<{'update:modelValue':[Rgba]}>()
const color=computed({
 get:()=>`rgb(${props.modelValue.slice(0,3).join(',')})`,
 set:(value:string|null)=>{if(!value){emit('update:modelValue',[props.modelValue[0],props.modelValue[1],props.modelValue[2],0]);return}const [r,g,b]=parseRgba(value);emit('update:modelValue',[r,g,b,props.modelValue[3]])},
})
function opacity(event:Event){const alpha=Math.max(0,Math.min(100,Number((event.target as HTMLInputElement).value)||0))/100;emit('update:modelValue',[props.modelValue[0],props.modelValue[1],props.modelValue[2],alpha])}
</script>
<template><ElConfigProvider :locale="zhCn"><div class="thematic-color-field"><div class="thematic-color-row"><span>{{ label }}颜色</span><ElColorPicker v-model="color" :show-alpha="false" color-format="rgb" popper-class="thematic-color-popover" :aria-label="`${label}色带`" :predefine="['#ffffff','#48BEFE','#10288C','#000000','#ffe9b8','#d2f4e8']"/></div><label class="thematic-opacity"><span>不透明度</span><div><input type="number" min="0" max="100" step="1" :value="Math.round(modelValue[3]*100)" :aria-label="`${label}不透明度`" @input="opacity"/><span>%</span></div></label></div></ElConfigProvider></template>
