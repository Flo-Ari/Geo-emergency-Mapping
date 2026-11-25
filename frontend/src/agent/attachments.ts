export interface ChatAttachment { name: string; kind: 'text'|'image'|'pdf'; content: string }
export const attachmentAccept='.txt,.md,.csv,.json,.geojson,.pdf,.png,.jpg,.jpeg,.webp'
export async function readAttachment(file:File):Promise<ChatAttachment> {
  if(file.size>1024*1024)throw new Error(`${file.name} 超过 1 MiB，请压缩后添加。`)
  const name=file.name.slice(0,160), ext=name.split('.').pop()?.toLowerCase()
  if(['txt','md','csv','json','geojson'].includes(ext??'')){
    const content=await file.text()
    if(!content.trim()||content.length>24000)throw new Error(`${name} 的文本为空或超过 24000 字符。`)
    return {name,kind:'text',content}
  }
  const mime:Record<string,string>={png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',webp:'image/webp',pdf:'application/pdf'}
  if(!mime[ext??''])throw new Error('支持文本、CSV、JSON、GeoJSON、PDF 和 PNG/JPEG/WebP 图片。')
  const content=await new Promise<string>((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).replace(/^data:[^;]*;/,`data:${mime[ext!]};`));r.onerror=()=>reject(new Error('文件读取失败'));r.readAsDataURL(file)})
  return {name,kind:ext==='pdf'?'pdf':'image',content}
}
