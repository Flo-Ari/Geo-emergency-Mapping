import { describe,it,expect } from 'vitest'
import { saveThematic } from '../../../frontend/src/thematicExport'
import type { SaveDirectory } from '../../../frontend/src/fileSaving'
describe('explicit thematic export destination',()=>{
 it('rejects missing folders before encoding or creating any download',async()=>{
  let encoded=false
  const canvas={toBlob(){encoded=true}} as unknown as HTMLCanvasElement
  await expect(saveThematic(canvas,'png','地图')).rejects.toThrow('请先选择导出文件夹')
  expect(encoded).toBe(false)
 })
 it('writes to the chosen folder and only completes after the writable closes',async()=>{
  const events:string[]=[],chunks:Uint8Array[]=[]
  const directory:SaveDirectory={name:'专题图',getDirectoryHandle:async()=>directory,getFileHandle:async name=>{events.push(name);return {createWritable:async()=>new WritableStream({write(chunk){chunks.push(chunk);events.push('write')},close(){events.push('closed')}})}}}
  const canvas={toBlob(callback:BlobCallback){callback(new Blob(['png bytes'],{type:'image/png'}))}} as HTMLCanvasElement
  expect(await saveThematic(canvas,'png','武汉/地图',directory)).toEqual({folder:'专题图',name:'武汉_地图.png'})
  expect(events).toEqual(['武汉_地图.png','write','closed']);expect(new TextDecoder().decode(chunks[0])).toBe('png bytes')
 })
})
