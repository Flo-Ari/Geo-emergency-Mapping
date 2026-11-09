/** Browser-owned handles: the backend never receives or writes an arbitrary user path. */
export interface SaveDirectory {
  name:string
  getDirectoryHandle(name:string,options:{create:boolean}):Promise<SaveDirectory>
  getFileHandle(name:string,options:{create:boolean}):Promise<{createWritable():Promise<WritableStream<Uint8Array>>}>
}
export function directoryPicker(){return (window as unknown as {showDirectoryPicker?:(options:{id:string;mode:string})=>Promise<SaveDirectory>}).showDirectoryPicker}
export async function saveResponse(directory:SaveDirectory,name:string,response:Response,signal?:AbortSignal){
  const parts=name.replace(/\\/g,'/').split('/')
  if(parts.some(part=>!part||part==='.'||part==='..'))throw new Error('成果文件名无效')
  let parent=directory
  for(const part of parts.slice(0,-1))parent=await parent.getDirectoryHandle(part,{create:true})
  const handle=await parent.getFileHandle(parts.at(-1)!,{create:true})
  if(!response.body)throw new Error('成果下载为空')
  await response.body.pipeTo(await handle.createWritable(),{signal})
}
/** The server publishes flat, collision-resolved product names; never create a task folder. */
export async function saveFetchProducts(directory:SaveDirectory,names:string[],download:(name:string)=>Promise<Response>,signal?:AbortSignal){
  if(names.some(name=>!name||name==='.'||name==='..'||/[\\/]/.test(name)))throw new Error('成果文件名无效')
  for(const name of names){
    const response=await download(name)
    if(!response.ok)throw new Error('成果下载失败，请重试本地保存。')
    await saveResponse(directory,name,response,signal)
  }
}
export function browserDownload(blob:Blob,name:string){
  const url=URL.createObjectURL(blob),link=document.createElement('a')
  link.href=url;link.download=name.split('/').at(-1)??name;link.click()
  setTimeout(()=>URL.revokeObjectURL(url),60000)
}
