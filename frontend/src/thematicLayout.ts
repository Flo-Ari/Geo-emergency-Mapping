export type TextElement = 'title' | 'subtitle' | 'footer'
export type Decoration = 'map' | 'legend' | 'north' | 'scale' | TextElement
export type Rgba = [number,number,number,number]
export interface TextStyle { font:string; size:number; align:'left'|'center'|'right' }
export interface WidgetBox { x:number; y:number; width:number; height:number }
export type WidgetLayout = Record<Decoration,WidgetBox>
export const defaultTextStyles:Record<TextElement,TextStyle>={
 title:{font:'"Microsoft YaHei",sans-serif',size:36,align:'center'},
 subtitle:{font:'"Microsoft YaHei",sans-serif',size:19,align:'center'},
 footer:{font:'"Microsoft YaHei",sans-serif',size:14,align:'left'},
}
export const defaultWidgets:WidgetLayout = {
  map:defaultMapBox('landscape'),
  title:{x:.04,y:.02,width:.92,height:.065},
  subtitle:{x:.04,y:.075,width:.92,height:.035},
  footer:{x:.04,y:.905,width:.92,height:.07},
  legend:{x:.77,y:.16,width:.18,height:.28},
  north:{x:.67,y:.16,width:.065,height:.13},
  scale:{x:.07,y:.80,width:.30,height:.075},
}
export function constrainBox(box:WidgetBox):WidgetBox {
  const width=Math.min(.98,Math.max(.035,box.width)),height=Math.min(.98,Math.max(.035,box.height))
  return {x:Math.min(1-width,Math.max(0,box.x)),y:Math.min(1-height,Math.max(0,box.y)),width,height}
}
export function defaultMapBox(layout:'landscape'|'portrait'):WidgetBox {
 const w=layout==='landscape'?1800:1280,h=layout==='landscape'?1200:1800
 return {x:64/w,y:150/h,width:(w-128)/w,height:(h-275)/h}
}
/** Uniformly fill the resized map frame, cropping around its centre without distortion. */
export function mapPlacement(sourceWidth:number,sourceHeight:number,width:number,height:number){
 const scale=Math.max(width/sourceWidth,height/sourceHeight)
 const sw=width/scale,sh=height/scale
 return {sx:(sourceWidth-sw)/2,sy:(sourceHeight-sh)/2,sw,sh,scale}
}
/** Pointer deltas are fractions of the preview paper, independent of export resolution. */
export function transformBox(box:WidgetBox,dx:number,dy:number,resize=false):WidgetBox {
  if(!resize)return constrainBox({...box,x:box.x+dx,y:box.y+dy})
  return constrainBox({...box,width:Math.min(1-box.x,Math.max(.035,box.width+dx)),height:Math.min(1-box.y,Math.max(.035,box.height+dy))})
}
export function legendGrid(count:number,rows:number,columns:number){
  const cols=Math.max(1,Math.min(10,Math.round(columns)||1))
  return {columns:cols,rows:Math.max(1,Math.min(30,Math.round(rows)||1),Math.ceil(count/cols))}
}
export function rgba(red:number,green:number,blue:number,alpha:number){
  const c=(value:number)=>Math.max(0,Math.min(255,Math.round(value)||0))
  return `rgba(${c(red)},${c(green)},${c(blue)},${Math.max(0,Math.min(1,Number(alpha)||0))})`
}
export const exportFormats={png:{mime:'image/png',label:'PNG · 无损图片'},jpeg:{mime:'image/jpeg',label:'JPEG · 压缩图片'},webp:{mime:'image/webp',label:'WebP · 高效图片'}} as const
export type ExportFormat=keyof typeof exportFormats
export async function thematicBlob(canvas:HTMLCanvasElement,format:ExportFormat):Promise<Blob>{
  const mime=exportFormats[format].mime
  const blob=await new Promise<Blob|null>(resolve=>canvas.toBlob(resolve,mime,.95))
  if(!blob)throw new Error('无法生成图片，请重试。')
  if(blob.type!==mime)throw new Error('此浏览器不支持所选文件类型，请改用 PNG。')
  return blob
}
export function thematicFilename(title:string,format:ExportFormat){return `${title.replace(/[\\/:*?"<>|\x00-\x1f]/g,'_').trim().slice(0,100)||'专题图'}.${format}`}

export function parseRgba(value:string):Rgba{
 const match=value.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)$/)
 if(!match)throw new Error('颜色格式无效')
 return [1,2,3].map(i=>Math.min(255,Math.max(0,Math.round(Number(match[i]))))).concat(Math.min(1,Math.max(0,Number(match[4]??1)))) as Rgba
}
export function scaleBarLayout(width:number,height:number,metersPerPixel:number,style:'line'|'blocks'|'double'){
 const target=metersPerPixel*Math.max(1,width-24),power=10**Math.floor(Math.log10(target)),length=[1,2,5,10].map(n=>n*power).filter(n=>n<=target).at(-1)??power,pixels=length/metersPerPixel
 const fontSize=Math.max(8,Math.min(20,height*.26)),barHeight=style==='blocks'?Math.max(4,Math.min(10,height*.12)):style==='double'?13:8,gap=4,groupHeight=fontSize+gap+barHeight,labelY=(height-groupHeight)/2
 return {length,pixels,fontSize,gap,barHeight,labelX:width/2,labelY,barX:(width-pixels)/2,barY:labelY+fontSize+gap,groupHeight}
}

/** Reclaim the reserved header/footer bands without changing paper size or losing manual placements. */
export function reflowThematicWidgets(widgets:WidgetLayout,before:Record<Decoration,boolean>,after:Record<Decoration,boolean>,layout:'landscape'|'portrait'='landscape'):WidgetLayout{
 const band=Math.max(0,defaultMapBox(layout).y-.02)
 const top=(Number(before.title)-Number(after.title))*band*.65+(Number(before.subtitle)-Number(after.subtitle))*band*.35
 const bottom=(Number(before.footer)-Number(after.footer))*.075
 const result=structuredClone(widgets),old=widgets.map,newY=Math.max(.02,old.y-top),newBottom=Math.min(.98,old.y+old.height+bottom)
 result.map={...old,y:newY,height:newBottom-newY}
 for(const key of ['legend','north','scale'] as const){const box=widgets[key],ratio=(box.y-old.y)/old.height;result[key]=constrainBox({...box,y:newY+ratio*result.map.height})}
 if(before.title&&!after.title&&after.subtitle)result.subtitle=constrainBox({...widgets.subtitle,y:Math.max(.01,widgets.subtitle.y-.065)})
 if(!before.title&&after.title&&after.subtitle)result.subtitle=constrainBox({...widgets.subtitle,y:widgets.subtitle.y+.065})
 return result
}

/** Reclaim each hidden/empty footer row, keeping the footer bottom and manual map placement. */
export function reflowFooterWidgets(widgets:WidgetLayout,before:number,after:number):WidgetLayout{
 const result=structuredClone(widgets),delta=(before-after)*.025,old=widgets.map
 const bottom=Math.max(old.y+.035,Math.min(.98,old.y+old.height+delta))
 result.map={...old,height:bottom-old.y}
 const footer=widgets.footer,height=before>0?footer.height*after/before:after*.07/3
 result.footer={...footer,y:Math.max(.02,footer.y+footer.height-height),height}
 for(const key of ['legend','north','scale'] as const){const box=widgets[key];result[key]=constrainBox({...box,y:old.y+(box.y-old.y)/old.height*result.map.height})}
 return result
}
