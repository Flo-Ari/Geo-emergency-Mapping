import { readonly, ref } from 'vue'
const entries=ref<{id:number;text:string;category?:string}[]>([])
let sequence=0
export function useTaskMessages(){
  function publish(text:string,category?:string){
    if(entries.value.at(-1)?.text===text)return
    if(category){const i=entries.value.findIndex(e=>e.category===category);if(i>=0)entries.value.splice(i,1)}
    entries.value.push({id:++sequence,text,category})
    if(entries.value.length>6)entries.value.shift()
  }
  return {entries:readonly(entries),publish}
}
