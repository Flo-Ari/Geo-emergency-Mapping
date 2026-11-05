<script setup lang="ts">
import { constrainBox,type WidgetBox } from '../thematicLayout'
const props=defineProps<{modelValue:WidgetBox}>()
const emit=defineEmits<{'update:modelValue':[WidgetBox]}>()
const fields={x:'水平位置',y:'垂直位置',width:'宽度',height:'高度'} as const
function limit(key:keyof WidgetBox){return key==='x'?1-props.modelValue.width:key==='y'?1-props.modelValue.height:key==='width'?1-props.modelValue.x:1-props.modelValue.y}
function change(key:keyof WidgetBox,event:Event){
 const value=Number((event.target as HTMLInputElement).value)/100
 emit('update:modelValue',constrainBox({...props.modelValue,[key]:Math.min(limit(key),value)}))
}
</script>
<template><div class="thematic-field-pair thematic-map-frame"><label v-for="(label,key) in fields" :key="key">{{ label }} %<input :value="+(modelValue[key]*100).toFixed(2)" type="number" :min="key==='width'||key==='height'?3.5:0" :max="+(limit(key)*100).toFixed(2)" step="0.1" :aria-label="`地图${label}`" @input="change(key,$event)"/></label></div></template>
