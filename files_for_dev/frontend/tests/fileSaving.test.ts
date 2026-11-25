import { describe,it,expect } from 'vitest'
import { saveResponse,saveFetchProducts,type SaveDirectory } from '../../../frontend/src/fileSaving'
import { readAttachment } from '../../../frontend/src/agent/attachments'
describe('local saving before archiving',()=>{
 it('finishes writing the complete response before resolving',async()=>{
  const chunks:Uint8Array[]=[],events:string[]=[]
  const folder:SaveDirectory={name:'selected',getDirectoryHandle:async()=>{events.push('directory');return folder},getFileHandle:async()=>({createWritable:async()=>new WritableStream({write:chunk=>{chunks.push(chunk);events.push('write')},close:()=>{events.push('close')}})})}
  await saveResponse(folder,'medical/result.geojson',new Response('actual product'))
  expect(new TextDecoder().decode(chunks[0])).toBe('actual product')
  expect(events).toEqual(['directory','write','close'])
 })
 it('does not resolve as saved when a disk write fails',async()=>{
  const folder:SaveDirectory={name:'full',getDirectoryHandle:async()=>folder,getFileHandle:async()=>({createWritable:async()=>new WritableStream({write(){throw new Error('disk full')}})})}
  await expect(saveResponse(folder,'test.tif',new Response('data'))).rejects.toThrow('disk full')
  await expect(saveResponse(folder,'../test.tif',new Response('data'))).rejects.toThrow('成果文件名无效')
 })
 it('writes all fetched products directly into the selected folder and closes every file',async()=>{
  const events:string[]=[]
  const folder:SaveDirectory={name:'chosen',getDirectoryHandle:async()=>{throw new Error('Must not create a subfolder')},getFileHandle:async(name)=>{
   events.push(name);return {createWritable:async()=>new WritableStream({write:chunk=>{events.push(new TextDecoder().decode(chunk))},close:()=>{events.push('closed')}})}
  }}
  await saveFetchProducts(folder,['roads.geojson','dem.tif'],async name=>new Response(`content:${name}`))
  expect(events).toEqual(['roads.geojson','content:roads.geojson','closed','dem.tif','content:dem.tif','closed'])
  await expect(saveFetchProducts(folder,['task/roads.geojson'],async()=>new Response('data'))).rejects.toThrow('成果文件名无效')
  await expect(saveFetchProducts(folder,['failed.tif'],async()=>new Response('failure',{status:500}))).rejects.toThrow('成果下载失败')
  expect(events).toHaveLength(6)
 })
 it('stops saving fetched products when the selected disk fails',async()=>{
  const requested:string[]=[]
  const folder:SaveDirectory={name:'full',getDirectoryHandle:async()=>{throw new Error('Unexpected directory')},getFileHandle:async()=>({createWritable:async()=>new WritableStream({write(){throw new Error('disk full')}})})}
  await expect(saveFetchProducts(folder,['first.tif','second.tif'],async name=>{requested.push(name);return new Response('data')})).rejects.toThrow('disk full')
  expect(requested).toEqual(['first.tif'])
 })
 it('reads text attachments and rejects oversized or unsupported files',async()=>{
  expect(await readAttachment(new File(['医院,学校'],'x.csv'))).toEqual({name:'x.csv',kind:'text',content:'医院,学校'})
  await expect(readAttachment(new File(['a'.repeat(24001)],'x.txt'))).rejects.toThrow('24000')
  await expect(readAttachment(new File(['a'],'x.exe'))).rejects.toThrow('支持文本')
 })
})
