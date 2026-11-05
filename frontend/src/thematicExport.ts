import { saveResponse,type SaveDirectory } from './fileSaving'
import { thematicBlob,thematicFilename,type ExportFormat } from './thematicLayout'
/** A concrete user-selected folder is required even when invoked outside the submit button. */
export async function saveThematic(canvas:HTMLCanvasElement,format:ExportFormat,title:string,directory?:SaveDirectory){
 if(!directory)throw new Error('请先选择导出文件夹')
 const blob=await thematicBlob(canvas,format),name=thematicFilename(title,format)
 await saveResponse(directory,name,new Response(blob))
 return {folder:directory.name,name}
}
