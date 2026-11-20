import type {WidgetBox} from './thematicLayout'
export type PrintKind='title'|'text'|'table'|'box'|'image'
export interface PrintElement {
 id:string;kind:PrintKind;box:WidgetBox;visible:boolean;rotation:number;opacity:number;
 text:string;cells:string[][];font:string;fontSize:number;color:string;bold:boolean;italic:boolean;underline:boolean;align:'left'|'center'|'right';
 background:string;backgroundOpacity:number;borderColor:string;borderWidth:number;borderDash:'solid'|'dashed'|'dotted';
 src:string;crop:{x:number;y:number;width:number;height:number}
}
export const printLabels:Record<PrintKind,string>={title:'标题',text:'文字',table:'表格',box:'方框',image:'图片'}
export function makePrintElement(kind:PrintKind):PrintElement {
 return {id:crypto.randomUUID(),kind,box:kind==='title'?{x:.04,y:.02,width:.92,height:.065}:{x:.12,y:.2,width:.3,height:.2},visible:true,rotation:0,opacity:1,text:kind==='title'?'灾害应急专题图':'请输入文字',cells:[['项目','数量'],['示例','0']],font:'SimHei,"Noto Sans CJK SC",sans-serif',fontSize:kind==='title'?36:22,color:'#000000',bold:kind==='title',italic:false,underline:false,align:kind==='title'?'center':'left',background:'#ffffff',backgroundOpacity:kind==='box'?.3:0,borderColor:'#333333',borderWidth:kind==='box'||kind==='table'?2:0,borderDash:'solid',src:'',crop:{x:0,y:0,width:1,height:1}}
}
export function cropRectangle(crop:PrintElement['crop'],width:number,height:number) {
 const x=Math.min(.99,Math.max(0,crop.x)),y=Math.min(.99,Math.max(0,crop.y));
 return {x:x*width,y:y*height,width:Math.max(.01,Math.min(1-x,crop.width))*width,height:Math.max(.01,Math.min(1-y,crop.height))*height}
}
export function normalizedCells(text:string){return text.split('\n').slice(0,50).map(row=>row.split('\t').slice(0,20))}
/** Decode before painting/export, bound image memory, reject active/vector document payloads. */
export async function loadPrintImage(file:File,maxDimension=8192):Promise<string>{
 if(!['image/png','image/jpeg','image/webp','image/gif','image/bmp','image/avif','image/svg+xml'].includes(file.type))throw new Error('支持 PNG、JPEG、WebP、GIF、BMP、AVIF、SVG 图片')
 if(file.size>20*1024*1024)throw new Error('图片不能超过 20 MiB')
 if(file.type==='image/svg+xml'){
  const xml=await file.text(),doc=new DOMParser().parseFromString(xml,'image/svg+xml');
  if(doc.querySelector('parsererror,script,foreignObject,iframe,object,embed')||doc.documentElement.localName!=='svg'||Array.from(doc.querySelectorAll('*')).some(node=>Array.from(node.attributes).some(a=>a.name.startsWith('on')||(/href$/.test(a.name)&&!a.value.startsWith('#')&&!a.value.startsWith('data:'))))||/@import|url\(\s*["']?https?:/i.test(xml))throw new Error('SVG 必须是无脚本、无外部引用的独立图片')
 }
 const url=URL.createObjectURL(file)
 try{const image=new Image();image.src=url;await image.decode();if(image.naturalWidth*image.naturalHeight>40_000_000)throw new Error('图片像素不能超过四千万');const canvas=document.createElement('canvas');const ratio=Math.min(1,maxDimension/Math.max(image.naturalWidth,image.naturalHeight));canvas.width=Math.round(image.naturalWidth*ratio);canvas.height=Math.round(image.naturalHeight*ratio);canvas.getContext('2d')!.drawImage(image,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/png')}finally{URL.revokeObjectURL(url)}
}
