import {shallowRef} from 'vue'
import type {LayerStyle} from './layerStyle'
export const styleClipboard=shallowRef<{kind:string;style:LayerStyle}>()
export function copyStyle(kind:string,style:LayerStyle){styleClipboard.value={kind,style:JSON.parse(JSON.stringify(style))}}
