<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue'
import {wheelPixels} from '../../directives/smoothWheel'
import {ElDialog} from 'element-plus'
import {directoryPicker,saveResponse} from '../../fileSaving'
import type {ThematicArtifact} from '../../types/workspace'
const props=defineProps<{artifact?:ThematicArtifact}>(),emit=defineEmits<{close:[]}>(),error=ref(''),saving=ref(false)
const stage=ref<HTMLElement>(),image=ref<HTMLImageElement>(),zoom=ref(1),offset=ref({x:0,y:0})
const imageTransform=computed(()=>({transform:`translate(${offset.value.x}px,${offset.value.y}px) scale(${zoom.value})`}))
let drag:{id:number;x:number;y:number;left:number;top:number}|undefined,resize:ResizeObserver|undefined
function resetView(){zoom.value=1;offset.value={x:0,y:0};drag=undefined;error.value=''}
function clampOffset(x:number,y:number,scale=zoom.value){
 const box=stage.value,img=image.value;if(!box||!img?.naturalWidth)return {x:0,y:0}
 const fit=Math.min(box.clientWidth/img.naturalWidth,box.clientHeight/img.naturalHeight),maxX=Math.max(0,(img.naturalWidth*fit*scale-box.clientWidth)/2),maxY=Math.max(0,(img.naturalHeight*fit*scale-box.clientHeight)/2)
 return {x:Math.max(-maxX,Math.min(maxX,x)),y:Math.max(-maxY,Math.min(maxY,y))}
}
function wheel(event:WheelEvent){
 if(!stage.value||!image.value?.naturalWidth)return
 const rect=stage.value.getBoundingClientRect(),delta=wheelPixels(event.deltaY,event.deltaMode,16,rect.height),next=Math.max(.25,Math.min(8,zoom.value*Math.exp(-Math.max(-160,Math.min(160,delta))*.002)))
 const ratio=next/zoom.value,x=event.clientX-rect.left-rect.width/2,y=event.clientY-rect.top-rect.height/2
 offset.value=clampOffset(x-(x-offset.value.x)*ratio,y-(y-offset.value.y)*ratio,next);zoom.value=next
}
function startPan(event:PointerEvent){if(event.button!==0||zoom.value<=1)return;stage.value?.setPointerCapture(event.pointerId);drag={id:event.pointerId,x:event.clientX,y:event.clientY,left:offset.value.x,top:offset.value.y}}
function pan(event:PointerEvent){if(drag?.id!==event.pointerId)return;offset.value=clampOffset(drag.left+event.clientX-drag.x,drag.top+event.clientY-drag.y)}
function endPan(event:PointerEvent){if(drag?.id!==event.pointerId)return;drag=undefined;if(stage.value?.hasPointerCapture(event.pointerId))stage.value.releasePointerCapture(event.pointerId)}
watch(()=>props.artifact?.url,resetView)
watch(stage,node=>{resize?.disconnect();if(node){resize=new ResizeObserver(()=>{offset.value=clampOffset(offset.value.x,offset.value.y)});resize.observe(node)}})
onBeforeUnmount(()=>resize?.disconnect())
async function save(){const picker=directoryPicker();if(!picker){error.value='此浏览器不支持选择文件夹';return}saving.value=true;try{const dir=await picker.call(window,{id:'agent-thematic-save',mode:'readwrite'});const response=await fetch(props.artifact!.url);if(!response.ok)throw new Error('读取成果失败');await saveResponse(dir,props.artifact!.title.replace(/[\\/:*?"<>|]/g,'_')+'.png',response);error.value='已保存'}catch(e){if((e as Error).name!=='AbortError')error.value=(e as Error).message}finally{saving.value=false}}
</script>
<template><ElDialog class="artifact-dialog" append-to-body top="3dvh" :model-value="!!artifact" :title="artifact?.title||'专题图结果'" width="min(1200px,95vw)" @update:model-value="!$event&&emit('close')"><div ref="stage" class="artifact-viewport" :class="{'is-zoomed':zoom>1}" role="region" aria-label="专题图图片查看区" title="滚轮缩放，放大后拖动查看，双击复位" @wheel.prevent.stop="wheel" @pointerdown.prevent="startPan" @pointermove="pan" @pointerup="endPan" @pointercancel="endPan" @lostpointercapture="drag=undefined" @dblclick="resetView"><img v-if="artifact" ref="image" :src="artifact.url" class="artifact-image" :style="imageTransform" :alt="artifact.title" draggable="false"/></div><p v-if="error" role="status">{{ error }}</p><template #footer><span class="artifact-zoom">{{ Math.round(zoom*100) }}%</span><button class="secondary-button" @click="resetView">适应窗口</button><button class="accent-button primary-button" :disabled="saving" @click="save">另存为</button></template></ElDialog></template>
