import { buildings,landmark,demoAttributes,BUILDINGS_ID,MODEL_ID } from './demoLayers'
import type { Geometry } from 'geojson'
import {symbolColors,type MapSymbol} from './mapInteractions'
import {geometryBounds} from './vectorLayers'
import type {VectorLayer,RasterLayer,StoredLayer} from './types/spatial'
import type { POI, Region } from './types/spatial'
import { mapSources, type Basemap } from './mapSources'
import { scaleDenominator, scaleText } from './scale'
import { defaultWidgets, defaultTextStyles, constrainBox, mapPlacement, legendGrid, rgba, scaleBarLayout, type Decoration, type TextElement, type TextStyle, type Rgba, type WidgetLayout } from './thematicLayout'
export interface ThematicScene { buildings:boolean; model:boolean; vectors?:VectorLayer[]; rasters?:RasterLayer[]; models?:StoredLayer[]; order?:number[]; symbols?:MapSymbol[] }
export function sceneFeatures(scene?:ThematicScene){return [...(scene?.buildings?demoAttributes(BUILDINGS_ID):[]),...(scene?.model?demoAttributes(MODEL_ID):[])]}
export type Bounds = [number,number,number,number]
export type FooterField = 'author'|'footerDate'|'dataSource'|'footerText'
export function footerLines(options:ThematicOptions){return (['author','footerDate','dataSource','footerText'] as const).filter(key=>options.footerFields[key]&&options[key].trim()).map(key=>(key==='author'?'制图：':key==='dataSource'?'数据：':'')+options[key])}
export interface ThematicOptions { footerFields:Record<FooterField,boolean>; dataSource:string; title:string; subtitle:string; author:string; layout:'landscape'|'portrait'; basemap:Basemap|'none'; extent:'features'|'view'|'region'; visible:Record<Decoration,boolean>; symbols:boolean; basemapVisible:boolean; labels:boolean; pointSize:number; widgets:WidgetLayout; northStyle:'arrow'|'compass'|'minimal'; scaleStyle:'line'|'blocks'|'double'; legendFont:string; legendFontSize:number; legendRows:number; legendColumns:number; legendBackground:[number,number,number,number]; footerText:string; footerDate:string; textStyles:Record<TextElement,TextStyle>; scaleBackground:Rgba }
export const defaultThematic: ThematicOptions = {footerFields:{author:true,footerDate:true,dataSource:true,footerText:true},dataSource:'当前工作区可见要素',title:'地理空间专题图',subtitle:'设施分布',author:'',layout:'landscape',basemap:'standard',extent:'features',visible:{map:true,title:true,subtitle:true,footer:true,legend:true,north:true,scale:true},symbols:true,basemapVisible:true,labels:false,pointSize:7,widgets:defaultWidgets,northStyle:'arrow',scaleStyle:'line',legendFont:'"Microsoft YaHei",sans-serif',legendFontSize:22,legendRows:4,legendColumns:1,legendBackground:[255,255,255,.85],footerText:'坐标系：WGS84 · EPSG:4326',footerDate:new Date().toLocaleDateString('zh-CN'),textStyles:defaultTextStyles,scaleBackground:[255,255,255,.85]}
const CIRCUMFERENCE = 40075016.686
const palette = ['#238cbe','#7597b5','#c1ac7d','#9b86bb','#dc9c78','#6bbfa8','#d58eaa']
export function project(lng:number,lat:number):[number,number] { const y=Math.max(-85.05112878,Math.min(85.05112878,lat))*Math.PI/180;return[(lng+180)/360,(1-Math.log(Math.tan(Math.PI/4+y/2))/Math.PI)/2] }
export function unproject(x:number,y:number):[number,number] {return[x*360-180,Math.atan(Math.sinh(Math.PI*(1-2*y)))*180/Math.PI]}
export function thematicBounds(features:POI[],view:Bounds,region:Region|undefined,extent:ThematicOptions['extent'],extra?:Bounds):Bounds {
 if(extent==='view')return view
 const coords=extent==='region'&&region?region.coordinates.flat():[...features.map(f=>f.geometry.coordinates),...(extra?[[extra[0],extra[1]],[extra[2],extra[3]]]:[])]
 if(!coords.length)throw new Error('没有可导出的点位或范围。')
 let west=Infinity,east=-Infinity,south=Infinity,north=-Infinity
 for(const p of coords){west=Math.min(west,p[0]!);east=Math.max(east,p[0]!);south=Math.min(south,p[1]!);north=Math.max(north,p[1]!)}
 const dx=Math.max(.003,east-west)*.09,dy=Math.max(.003,north-south)*.09
 return[west-dx,south-dy,east+dx,north+dy]
}
export function mapFrame(bounds:Bounds,width:number,height:number) {
 const a=project(bounds[0],bounds[3]),b=project(bounds[2],bounds[1]);let dx=Math.max(b[0]-a[0],1e-7),dy=Math.max(b[1]-a[1],1e-7)
 if(dx/dy<width/height)dx=dy*width/height;else dy=dx*height/width
 const cx=(a[0]+b[0])/2,cy=(a[1]+b[1])/2
 return {left:cx-dx/2,top:cy-dy/2,dx,dy}
}
/** Keep a normal printable viewport within the tile budget by adapting source zoom. */
export function thematicTiles(frame:ReturnType<typeof mapFrame>,width:number,basemap:Basemap){
 let z=Math.min(17,Math.max(0,Math.ceil(Math.log2(width/frame.dx/256))))
 while(true){
  const n=2**z,x0=Math.floor(frame.left*n),x1=Math.floor((frame.left+frame.dx)*n),y0=Math.max(0,Math.floor(frame.top*n)),y1=Math.min(n-1,Math.floor((frame.top+frame.dy)*n))
  if((x1-x0+1)*Math.max(0,y1-y0+1)<=100){
   const jobs:{tx:number;ty:number;url:string}[]=[]
   for(let tx=x0;tx<=x1;tx++)for(let ty=y0;ty<=y1;ty++)jobs.push({tx,ty,url:mapSources[basemap].url.replace('{z}',String(z)).replace('{x}',String((tx%n+n)%n)).replace('{y}',String(ty))})
   return {n,jobs,zoom:z}
  }
  if(z===0)throw new Error('范围过大，请缩小专题图范围。')
  z--
 }
}
const tileCache=new Map<string,Promise<HTMLImageElement>>()
async function tile(url:string,signal:AbortSignal) {
 if(!tileCache.has(url)){
  const promise=new Promise<HTMLImageElement>((resolve,reject)=>{const img=new Image();img.crossOrigin='anonymous';img.onload=()=>resolve(img);img.onerror=()=>reject(new Error('底图加载失败，请重试或选择“无底图”。'));img.src=url})
  tileCache.set(url,promise);promise.catch(()=>tileCache.delete(url));if(tileCache.size>192)tileCache.delete(tileCache.keys().next().value!)
 }
 if(signal.aborted)throw new DOMException('Aborted','AbortError')
 return tileCache.get(url)!
}
export async function renderThematic(canvas:HTMLCanvasElement,features:POI[],view:Bounds,region:Region|undefined,selected:number[],options:ThematicOptions,signal:AbortSignal,scene?:ThematicScene) {
 const w=options.layout==='landscape'?1800:1280,h=options.layout==='landscape'?1200:1800
 canvas.width=w;canvas.height=h
 const output=canvas.getContext('2d')!,box=constrainBox(options.widgets.map)
 const x=0,y=0,mw=Math.max(1,Math.round(box.width*w)),mh=Math.max(1,Math.round(box.height*h))
 const base=document.createElement('canvas');base.width=mw;base.height=mh
 const ctx=base.getContext('2d')!
 const spatialBounds=[...(scene?.vectors??[]).flatMap(l=>{const b=geometryBounds(l.collection);return b?[b]:[]}),...(scene?.rasters??[]).map(l=>l.bounds),...(scene?.models??[]).filter(l=>l.longitude!==undefined&&l.latitude!==undefined).map(l=>[l.longitude!,l.latitude!,l.longitude!,l.latitude!] as Bounds)]
 const extra=spatialBounds.length?spatialBounds.reduce<Bounds>((a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])],[Infinity,Infinity,-Infinity,-Infinity]):undefined
 const bounds=thematicBounds([...features,...sceneFeatures(scene)],view,region,options.extent,extra),frame=mapFrame(bounds,mw,mh)
 const point=(lng:number,lat:number)=>{const p=project(lng,lat);return[x+(p[0]-frame.left)/frame.dx*mw,y+(p[1]-frame.top)/frame.dy*mh]}
 ctx.save();ctx.beginPath();ctx.rect(x,y,mw,mh);ctx.clip();ctx.fillStyle='#eef4f6';ctx.fillRect(x,y,mw,mh)
 if(options.basemapVisible&&options.basemap!=='none'){
  const {n,jobs}=thematicTiles(frame,mw,options.basemap)
  let cursor=0
  await Promise.all(Array.from({length:Math.min(6,jobs.length)},async()=>{while(cursor<jobs.length){const job=jobs[cursor++]!;const img=await tile(job.url,signal);if(signal.aborted)throw new DOMException('Aborted','AbortError');ctx.drawImage(img,x+(job.tx/n-frame.left)/frame.dx*mw,y+(job.ty/n-frame.top)/frame.dy*mh,mw/frame.dx/n+1,mh/frame.dy/n+1)}}))
  if(options.basemap==='standard'){ctx.fillStyle='rgba(255,255,255,.2)';ctx.fillRect(x,y,mw,mh)}
 }
 if(signal.aborted)throw new DOMException('Aborted','AbortError')
 const categories=options.symbols?[...new Set([...features,...sceneFeatures(scene)].map(f=>f.properties.category).concat((scene?.vectors??[]).map(l=>l.name??'矢量图层')))]:[]
 const selectedSet=new Set(selected)
 const assets=[...(scene?.rasters??[]).map(layer=>({id:layer.id,raster:layer,vector:undefined})),...(scene?.vectors??[]).map(layer=>({id:layer.id,raster:undefined,vector:layer}))].sort((a,b)=>(scene?.order?.indexOf(b.id)??0)-(scene?.order?.indexOf(a.id)??0))
 function geometry(geom:Geometry,highlight:boolean,color:string){
  if(geom.type==='GeometryCollection'){geom.geometries.forEach(g=>geometry(g,highlight,color));return}
  if(geom.type==='MultiPolygon'){geom.coordinates.forEach(c=>geometry({type:'Polygon',coordinates:c},highlight,color));return}
  if(geom.type==='MultiLineString'){geom.coordinates.forEach(c=>geometry({type:'LineString',coordinates:c},highlight,color));return}
  if(geom.type==='MultiPoint'){geom.coordinates.forEach(c=>geometry({type:'Point',coordinates:c},highlight,color));return}
  ctx.fillStyle=highlight?'#ffd43b':color+'44';ctx.strokeStyle=highlight?'#b88800':color;ctx.lineWidth=2;ctx.beginPath()
  if(geom.type==='Point'){const p=point(geom.coordinates[0]!,geom.coordinates[1]!);ctx.arc(p[0]!,p[1]!,options.pointSize,0,Math.PI*2);ctx.fill()}
  else if(geom.type==='LineString')geom.coordinates.forEach((c,i)=>{const p=point(c[0]!,c[1]!);if(i)ctx.lineTo(p[0]!,p[1]!);else ctx.moveTo(p[0]!,p[1]!)})
  else {for(const ring of geom.coordinates){ring.forEach((c,i)=>{const p=point(c[0]!,c[1]!);if(i)ctx.lineTo(p[0]!,p[1]!);else ctx.moveTo(p[0]!,p[1]!)});ctx.closePath()};ctx.fill('evenodd')}
  ctx.stroke()
 }
 for(const layer of assets){
  if(layer.raster){const r=layer.raster,a=point(r.bounds[0],r.bounds[3]),b=point(r.bounds[2],r.bounds[1]),image=await tile(r.url,signal);if(signal.aborted)throw new DOMException('Aborted','AbortError');ctx.globalAlpha=.75;ctx.drawImage(image,a[0]!,a[1]!,b[0]!-a[0]!,b[1]!-a[1]!);ctx.globalAlpha=1}
  else if(options.symbols&&layer.vector)for(const feature of layer.vector.collection.features)geometry(feature.geometry,selected.includes(Number(feature.id)),palette[categories.indexOf(layer.vector.name??'矢量图层')%palette.length]??'#159ed0')
 }
 if(options.symbols)for(const model of scene?.models??[]){if(model.longitude===undefined||model.latitude===undefined)continue;const p=point(model.longitude,model.latitude);ctx.fillStyle='#197fa1';ctx.fillRect(p[0]!-5,p[1]!-5,10,10)}
 if(region){ctx.beginPath();for(const ring of region.coordinates){ring.forEach((p,i)=>{const c=point(p[0],p[1]);if(!i)ctx.moveTo(c[0]!,c[1]!);else ctx.lineTo(c[0]!,c[1]!) });ctx.closePath()};ctx.fillStyle='#48befe19';ctx.fill('evenodd');ctx.strokeStyle='#2098d1';ctx.lineWidth=2;ctx.stroke()}
 if(options.symbols&&scene?.buildings)for(const b of buildings){ctx.beginPath();b.ring.forEach((p,i)=>{const c=point(p[0]!,p[1]!);if(i)ctx.lineTo(c[0]!,c[1]!);else ctx.moveTo(c[0]!,c[1]!)});ctx.closePath();ctx.fillStyle=selectedSet.has(b.id)?'#ffd43b':palette[categories.indexOf('模拟建筑')%palette.length]!;ctx.fill();ctx.strokeStyle='#ffffff';ctx.lineWidth=2;ctx.stroke()}
 if(options.symbols&&scene?.model){const p=point(landmark.lng,landmark.lat),r=options.pointSize+4;ctx.beginPath();ctx.moveTo(p[0],p[1]-r);ctx.lineTo(p[0]+r,p[1]);ctx.lineTo(p[0],p[1]+r);ctx.lineTo(p[0]-r,p[1]);ctx.closePath();ctx.fillStyle=selectedSet.has(landmark.id)?'#ffd43b':palette[categories.indexOf('模拟模型')%palette.length]!;ctx.fill();ctx.strokeStyle='#ffffff';ctx.stroke()}
 for(const f of options.symbols?features:[]){const p=point(f.geometry.coordinates[0]!,f.geometry.coordinates[1]!);ctx.beginPath();ctx.arc(p[0]!,p[1]!,options.pointSize+(selectedSet.has(f.id)?2:0),0,Math.PI*2);ctx.fillStyle=selectedSet.has(f.id)?'#ffd43b':palette[categories.indexOf(f.properties.category)%palette.length]!;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke();if(options.labels){ctx.font='14px "Microsoft YaHei",sans-serif';ctx.textAlign='left';ctx.lineWidth=3;ctx.strokeStyle='white';ctx.strokeText(f.properties.name,p[0]!+options.pointSize+4,p[1]!+4);ctx.fillStyle='#354c5a';ctx.fillText(f.properties.name,p[0]!+options.pointSize+4,p[1]!+4)}}
 if(options.symbols)for(const symbol of scene?.symbols??[]){
  const a=symbol.coordinates[0]!,b=symbol.coordinates.at(-1)!,start=point(...a),end=point(...b),color=symbolColors[symbol.kind]
  ctx.save();ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=5
  if(symbol.kind==='danger'){ctx.beginPath();symbol.coordinates.forEach((c,i)=>{const p=point(...c);if(i)ctx.lineTo(p[0]!,p[1]!);else ctx.moveTo(p[0]!,p[1]!)});ctx.closePath();ctx.globalAlpha=.25;ctx.fill();ctx.globalAlpha=1;ctx.setLineDash([8,5]);ctx.stroke()}
  else if(symbol.coordinates.length>1){ctx.setLineDash(symbol.kind==='evacuation'?[12,8]:[]);ctx.beginPath();ctx.moveTo(start[0]!,start[1]!);ctx.lineTo(end[0]!,end[1]!);ctx.stroke();ctx.setLineDash([]);const angle=Math.atan2(end[1]!-start[1]!,end[0]!-start[0]!);ctx.translate(end[0]!,end[1]!);ctx.rotate(angle);ctx.beginPath();ctx.moveTo(3,0);ctx.lineTo(-18,-10);ctx.lineTo(-18,10);ctx.closePath();ctx.fill()}
  else{ctx.fillRect(start[0]!-14,start[1]!-14,28,28);ctx.fillStyle='white';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 22px sans-serif';ctx.fillText(({rescue:'✚',command:'⚑',danger:'!',blockade:'⊘'} as Record<string,string>)[symbol.kind]??'⚑',start[0]!,start[1]!)}
  ctx.restore()
 }
 ctx.restore();ctx.strokeStyle='#becfd9';ctx.lineWidth=1;ctx.strokeRect(x,y,mw,mh)
 const latitude=unproject(frame.left+frame.dx/2,frame.top+frame.dy/2)[1]!,metersPerPixel=frame.dx*CIRCUMFERENCE*Math.cos(latitude*Math.PI/180)/mw
 // Moving, resizing and hiding elements reuse the map bitmap, with no tile fetches.
 const repaint=(updated:ThematicOptions)=>{
  const target=constrainBox(updated.widgets.map),tw=target.width*w,th=target.height*h
  const placement=mapPlacement(mw,mh,tw,th)
  output.clearRect(0,0,w,h);output.fillStyle='#ffffff';output.fillRect(0,0,w,h)
  if(updated.visible.map){
   output.drawImage(base,placement.sx,placement.sy,placement.sw,placement.sh,target.x*w,target.y*h,tw,th)
   output.strokeStyle='#becfd9';output.lineWidth=1;output.strokeRect(target.x*w,target.y*h,tw,th)
  }
  drawThematicDecorations(output,updated,w,h,categories,updated.symbols?selected.length:0,metersPerPixel/placement.scale)
 }
 repaint(options)
 return {width:w,height:h,denominator:scaleDenominator(metersPerPixel),repaint}
}

export function drawThematicDecorations(ctx:CanvasRenderingContext2D,options:ThematicOptions,w:number,h:number,categories:string[],selectionCount:number,metersPerPixel:number){
 ctx.save()
 for(const kind of ['title','subtitle','footer','legend','north','scale'] as const){
  if(!options.visible[kind])continue
  const box=constrainBox(options.widgets[kind]),bw=box.width*w,bh=box.height*h
  ctx.save();ctx.translate(box.x*w,box.y*h);ctx.beginPath();ctx.rect(0,0,bw,bh);ctx.clip()
  if(kind==='legend'){
   ctx.fillStyle=rgba(...options.legendBackground);ctx.fillRect(0,0,bw,bh)
   const fontSize=Math.max(10,Math.min(72,options.legendFontSize||22)),padding=12
   ctx.textAlign='left';ctx.fillStyle='#193c50';ctx.font=`bold ${fontSize}px ${options.legendFont}`;ctx.fillText('图例',padding,padding+fontSize,bw-padding*2)
   const entries=categories.map((text,i)=>({text,color:palette[i%palette.length]!}))
   if(selectionCount)entries.push({text:'选中要素',color:'#ffd43b'})
   const grid=legendGrid(entries.length,options.legendRows,options.legendColumns),cellW=(bw-padding*2)/grid.columns,cellH=(bh-padding*3-fontSize)/grid.rows
   ctx.font=`${fontSize}px ${options.legendFont}`
   entries.forEach((entry,i)=>{const col=Math.floor(i/grid.rows),row=i%grid.rows,cx=padding+col*cellW,cy=padding*2+fontSize+(row+.5)*cellH;ctx.fillStyle=entry.color;ctx.beginPath();ctx.arc(cx+fontSize*.3,cy,Math.min(fontSize*.25,Math.max(2,cellH*.25)),0,Math.PI*2);ctx.fill();ctx.fillStyle='#193c50';ctx.fillText(entry.text,cx+fontSize*.85,cy+fontSize*.32,Math.max(1,cellW-fontSize))})
  }
  if(kind==='north'){
   ctx.scale(bw/100,bh/140);ctx.fillStyle='#193c50';ctx.strokeStyle='#193c50';ctx.lineWidth=2;ctx.textAlign='center';ctx.font='bold 24px sans-serif';ctx.fillText('N',50,25)
   if(options.northStyle==='minimal'){ctx.beginPath();ctx.moveTo(50,125);ctx.lineTo(50,42);ctx.moveTo(32,65);ctx.lineTo(50,42);ctx.lineTo(68,65);ctx.stroke()}
   else if(options.northStyle==='compass'){
    ctx.beginPath();ctx.arc(50,85,36,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.moveTo(50,40);ctx.lineTo(64,85);ctx.lineTo(50,130);ctx.lineTo(36,85);ctx.closePath();ctx.fillStyle='#ffffffd9';ctx.fill();ctx.stroke();ctx.beginPath();ctx.moveTo(50,40);ctx.lineTo(64,85);ctx.lineTo(50,85);ctx.closePath();ctx.fillStyle='#193c50';ctx.fill();ctx.beginPath();ctx.moveTo(10,85);ctx.lineTo(90,85);ctx.stroke()
   }else{ctx.beginPath();ctx.moveTo(50,38);ctx.lineTo(22,125);ctx.lineTo(50,105);ctx.lineTo(78,125);ctx.closePath();ctx.fill();ctx.beginPath();ctx.moveTo(50,45);ctx.lineTo(50,105);ctx.lineTo(73,120);ctx.closePath();ctx.fillStyle='white';ctx.fill()}
  }
  if(kind==='scale'){
   const layout=scaleBarLayout(bw,bh,metersPerPixel,options.scaleStyle),label=`${layout.length>=1000?`${layout.length/1000} km`:`${layout.length} m`} · ${scaleText(scaleDenominator(metersPerPixel))}`
   ctx.font=`${layout.fontSize}px sans-serif`
   const panelWidth=Math.min(bw,Math.max(layout.pixels,ctx.measureText(label).width)+20),panelHeight=Math.min(bh,layout.groupHeight+12)
   ctx.fillStyle=rgba(...options.scaleBackground);ctx.fillRect((bw-panelWidth)/2,(bh-panelHeight)/2,panelWidth,panelHeight)
   ctx.strokeStyle='#193c50';ctx.fillStyle='#193c50';ctx.lineWidth=2;ctx.textAlign='center';ctx.textBaseline='top';ctx.fillText(label,layout.labelX,layout.labelY,bw-20)
   const sx=layout.barX,sy=layout.barY,px=layout.pixels
   if(options.scaleStyle==='blocks'){for(let i=0;i<4;i++){ctx.fillStyle=i%2?'white':'#193c50';ctx.fillRect(sx+i*px/4,sy,px/4,layout.barHeight);ctx.strokeRect(sx+i*px/4,sy,px/4,layout.barHeight)}}
   else{const base=sy+(options.scaleStyle==='double'?5:layout.barHeight);ctx.beginPath();ctx.moveTo(sx,sy);ctx.lineTo(sx,base);ctx.lineTo(sx+px,base);ctx.lineTo(sx+px,sy);if(options.scaleStyle==='double'){ctx.moveTo(sx,sy+layout.barHeight);ctx.lineTo(sx+px,sy+layout.barHeight);for(let i=0;i<=4;i++){ctx.moveTo(sx+i*px/4,sy);ctx.lineTo(sx+i*px/4,sy+layout.barHeight)}}ctx.stroke()}
  }
  if(kind==='title'||kind==='subtitle'||kind==='footer'){
   const style=options.textStyles[kind],size=Math.max(8,Math.min(120,style.size||14)),align=style.align,tx=align==='center'?bw/2:align==='right'?bw-4:4
   ctx.font=`${kind==='title'?'600':'400'} ${size}px ${style.font}`;ctx.fillStyle=kind==='footer'?'#536b7a':'#193c50';ctx.textAlign=align;ctx.textBaseline='middle'
   if(kind!=='footer')ctx.fillText(options[kind],tx,bh/2,bw-8)
   else{
    const lines=footerLines(options),line=Math.min(bh/Math.max(1,lines.length),size*1.6),top=(bh-line*lines.length)/2+line/2
    lines.forEach((text,i)=>ctx.fillText(text,tx,top+line*i,bw-8))
   }
  }
  ctx.restore()
 }
 ctx.restore()
}
