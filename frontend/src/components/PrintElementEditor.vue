<script setup lang="ts">
import {normalizedCells,type PrintElement} from '../printElements'
defineProps<{element:PrintElement}>()
</script>
<template>
 <div class="print-element-fields">
  <label><input v-model="element.visible" type="checkbox"/>是否显示</label>
  <textarea v-if="element.kind==='title'||element.kind==='text'" v-model="element.text" :aria-label="element.kind==='title'?'标题内容':'文字内容'" rows="3" maxlength="4000"/>
  <template v-if="element.kind==='table'"><div class="table-cell-editor"><table><tbody><tr v-for="(row,r) in element.cells" :key="r"><td v-for="(_cell,c) in row" :key="c"><input v-model="element.cells[r]![c]" :aria-label="`第${r+1}行第${c+1}列`"/></td></tr></tbody></table></div><div class="text-style-toggles"><button class="secondary-button" type="button" :disabled="element.cells.length>=50" @click="element.cells.push(Array(element.cells[0]?.length||1).fill(''))">加行</button><button class="secondary-button" type="button" :disabled="(element.cells[0]?.length||0)>=20" @click="element.cells.forEach(row=>row.push(''))">加列</button><button class="secondary-button" type="button" :disabled="element.cells.length<=1" @click="element.cells.pop()">减行</button><button class="secondary-button" type="button" :disabled="(element.cells[0]?.length||0)<=1" @click="element.cells.forEach(row=>row.pop())">减列</button></div><details><summary>批量粘贴</summary><textarea :value="element.cells.map(r=>r.join('\t')).join('\n')" aria-label="表格内容" rows="4" @input="element.cells=normalizedCells(($event.target as HTMLTextAreaElement).value)"/></details></template>
  <template v-if="!['box','image'].includes(element.kind)">
   <label>字体<AppSelect v-model="element.font"><option value='SimHei,"Noto Sans CJK SC",sans-serif'>黑体</option><option value='SimSun,"Noto Serif CJK SC",serif'>宋体</option><option value="Arial,sans-serif">Arial</option><option value="monospace">等宽</option></AppSelect></label>
   <div class="thematic-field-pair"><label>字号<input v-model.number="element.fontSize" type="number" min="8" max="160"/></label><label>颜色<input v-model="element.color" type="color"/></label></div>
   <div class="text-style-toggles"><label><input v-model="element.bold" type="checkbox"/>粗体</label><label><input v-model="element.italic" type="checkbox"/>斜体</label><label><input v-model="element.underline" type="checkbox"/>下划线</label></div>
   <label>对齐<AppSelect v-model="element.align"><option value="left">左对齐</option><option value="center">居中</option><option value="right">右对齐</option></AppSelect></label>
  </template>
  <div class="thematic-field-pair"><label v-for="key in (['x','y','width','height'] as const)" :key="key">{{ {x:'水平位置',y:'垂直位置',width:'宽度',height:'高度'}[key] }} %<input :value="+(element.box[key]*100).toFixed(2)" type="number" min="0" max="100" step=".5" @input="element.box[key]=Number(($event.target as HTMLInputElement).value)/100"/></label></div>
  <div class="thematic-field-pair"><label>方向 °<input v-model.number="element.rotation" type="number" min="-360" max="360"/></label><label>不透明度 %<input :value="Math.round(element.opacity*100)" type="number" min="0" max="100" @input="element.opacity=Math.max(0,Math.min(100,Number(($event.target as HTMLInputElement).value)))/100"/></label></div>
  <template v-if="element.kind==='image'"><fieldset><legend>裁剪 %</legend><div class="thematic-field-pair"><label v-for="key in (['x','y','width','height'] as const)" :key="key">{{ {x:'左',y:'上',width:'宽',height:'高'}[key] }}<input :value="Math.round(element.crop[key]*100)" type="number" min="0" max="100" @input="element.crop[key]=Number(($event.target as HTMLInputElement).value)/100"/></label></div></fieldset></template>
  <div class="thematic-field-pair"><label>边框粗细<input v-model.number="element.borderWidth" type="number" min="0" max="30"/></label><label>边框颜色<input v-model="element.borderColor" type="color"/></label></div>
  <label>边框线型<AppSelect v-model="element.borderDash"><option value="solid">实线</option><option value="dashed">虚线</option><option value="dotted">点线</option></AppSelect></label>
  <div class="thematic-field-pair"><label>背景颜色<input v-model="element.background" type="color"/></label><label>背景不透明度 %<input :value="Math.round(element.backgroundOpacity*100)" type="number" min="0" max="100" @input="element.backgroundOpacity=Math.max(0,Math.min(100,Number(($event.target as HTMLInputElement).value)))/100"/></label></div>
 </div>
</template>
