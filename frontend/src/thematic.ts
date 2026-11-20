import {makePrintElement,cropRectangle,type PrintElement} from './printElements'
import {layerStyle,pointIconUrl,type LayerStyle} from './layerStyle'
import {constrainBox,legendGrid,rgba,scaleBarLayout,type WidgetBox,type Rgba} from './thematicLayout'
export type Bounds=[number,number,number,number]
export type Decoration='legend'|'north'|'scale'
export interface LegendEntry {name:string;kind:'point'|'line'|'polygon'|'raster'|'model'|'terrain';style?:Partial<LayerStyle>}
export interface ThematicOptions {
 mapBox?:WidgetBox;layout:'landscape'|'portrait';basemapVisible:boolean;elements:PrintElement[];
 visible:Record<Decoration,boolean>;widgets:Record<Decoration,WidgetBox>;
 legendFont:string;legendFontSize:number;legendRows:number;legendColumns:number;legendBackground:Rgba;
 northStyle:'arrow'|'compass'|'minimal';scaleStyle:'line'|'blocks'|'double';scaleBackground:Rgba;
}
export const defaultThematic:ThematicOptions={layout:'landscape',basemapVisible:true,elements:[{...makePrintElement('title'),id:'initial-title'}],visible:{legend:true,north:true,scale:true},widgets:{legend:{x:.77,y:.16,width:.19,height:.3},north:{x:.67,y:.16,width:.065,height:.13},scale:{x:.05,y:.87,width:.3,height:.075}},legendFont:'SimHei,"Noto Sans CJK SC",sans-serif',legendFontSize:22,legendRows:4,legendColumns:1,legendBackground:[255,255,255,.85],northStyle:'arrow',scaleStyle:'line',scaleBackground:[255,255,255,.85]}
const images=new Map<string,HTMLImageElement>()
export async function preparePrintImages(options:ThematicOptions,entries:LegendEntry[]){
 const urls=[...options.elements.filter(e=>e.kind==='image'&&e.src).map(e=>e.src),...entries.filter(e=>e.kind==='point').map(e=>pointIconUrl(layerStyle(e.style)))];
 await Promise.all([...new Set(urls)].map(async src=>{if(images.has(src))return;const image=new Image();image.src=src;await image.decode();images.set(src,image)}))
}
export function clearPrintImages(){images.clear()}
function textLines(ctx:CanvasRenderingContext2D,text:string,width:number){
 const lines:string[]=[];let line='';for(const ch of text){if(ch==='\n'||ctx.measureText(line+ch).width>width){lines.push(line);line='';if(ch==='\n')continue}line+=ch}lines.push(line);return lines
}
export function drawPrintElement(ctx:CanvasRenderingContext2D,element:PrintElement,w:number,h:number){
 if(!element.visible)return
 element={...element,fontSize:Math.max(8,Math.min(160,Number(element.fontSize)||22)),borderWidth:Math.max(0,Math.min(30,Number(element.borderWidth)||0))}
 const box=constrainBox(element.box),bw=box.width*w,bh=box.height*h;
 ctx.save();ctx.translate((box.x+box.width/2)*w,(box.y+box.height/2)*h);ctx.rotate(element.rotation*Math.PI/180);ctx.translate(-bw/2,-bh/2);ctx.globalAlpha=element.opacity;
 if(element.backgroundOpacity>0){ctx.save();ctx.globalAlpha*=element.backgroundOpacity;ctx.fillStyle=element.background;ctx.fillRect(0,0,bw,bh);ctx.restore()}
 ctx.strokeStyle=element.borderColor;ctx.lineWidth=element.borderWidth;ctx.setLineDash(element.borderDash==='solid'?[]:element.borderDash==='dashed'?[12,7]:[2,5]);
 if(element.borderWidth>0)ctx.strokeRect(element.borderWidth/2,element.borderWidth/2,bw-element.borderWidth,bh-element.borderWidth);
 ctx.beginPath();ctx.rect(0,0,bw,bh);ctx.clip();
 if(element.kind==='image'){
  const image=images.get(element.src);if(image){const crop=cropRectangle(element.crop,image.naturalWidth,image.naturalHeight);ctx.drawImage(image,crop.x,crop.y,crop.width,crop.height,0,0,bw,bh)}
 }else if(element.kind!=='box'){
  ctx.font=`${element.italic?'italic ':''}${element.bold?'bold ':''}${element.fontSize}px ${element.font}`;ctx.fillStyle=element.color;ctx.textBaseline='top';ctx.textAlign=element.align;
  const drawText=(text:string,x:number,y:number,width:number,height:number,size=element.fontSize)=>{let yy=y;for(const line of textLines(ctx,text,width)){if(yy+size>y+height)break;const xx=x+(element.align==='center'?width/2:element.align==='right'?width:0);ctx.fillText(line,xx,yy,width);if(element.underline){const length=Math.min(width,ctx.measureText(line).width);ctx.fillRect(xx-(element.align==='center'?length/2:element.align==='right'?length:0),yy+size+2,length,1)}yy+=size*1.25}}
  if(element.kind==='table'){
   const rows=element.cells.length,cols=Math.max(1,...element.cells.map(r=>r.length)),cw=bw/cols,ch=bh/Math.max(1,rows),size=Math.min(element.fontSize,Math.max(8,ch-8));ctx.font=`${element.italic?'italic ':''}${element.bold?'bold ':''}${size}px ${element.font}`;
   element.cells.forEach((row,r)=>{for(let c=0;c<cols;c++){if(element.borderWidth>0)ctx.strokeRect(c*cw,r*ch,cw,ch);drawText(row[c]??'',c*cw+4,r*ch+4,cw-8,ch-8,size)}})
  }else drawText(element.text,8,8,bw-16,bh-16)
 }
 ctx.restore()
}
export function drawThematicDecorations(ctx:CanvasRenderingContext2D,options:ThematicOptions,w:number,h:number,entries:LegendEntry[],metersPerPixel:number){
 for(const kind of ['legend','north','scale'] as const){
  if(!options.visible[kind])continue
  const b=constrainBox(options.widgets[kind]),bw=b.width*w,bh=b.height*h;ctx.save();ctx.translate(b.x*w,b.y*h);ctx.beginPath();ctx.rect(0,0,bw,bh);ctx.clip();
  if(kind==='legend'){
   ctx.fillStyle=rgba(...options.legendBackground);ctx.fillRect(0,0,bw,bh);const grid=legendGrid(entries.length,options.legendRows,options.legendColumns),size=Math.max(8,Math.min(options.legendFontSize,(bh-24)/(grid.rows+1)*.8)),cw=bw/grid.columns,rh=(bh-size-24)/grid.rows;
   ctx.fillStyle='#000';ctx.textAlign='left';ctx.textBaseline='top';ctx.font=`bold ${size}px ${options.legendFont}`;ctx.fillText('图例',12,8);ctx.font=`${size}px ${options.legendFont}`;
   entries.forEach((entry,i)=>{const style=layerStyle(entry.style),x=(i%grid.columns)*cw+12,y=Math.floor(i/grid.columns)*rh+size+24,s=Math.max(4,Math.min(28,rh-6));ctx.strokeStyle=style.stroke;ctx.lineWidth=style.strokeWidth;ctx.setLineDash(style.dash==='solid'?[]:style.dash==='dashed'?[7,4]:[2,3]);ctx.globalAlpha=style.strokeOpacity;
    if(entry.kind==='polygon')ctx.strokeRect(x,y,s,s*.65);
    else if(entry.kind==='line'){ctx.beginPath();ctx.moveTo(x,y+s/2);if(style.bezier)ctx.bezierCurveTo(x+s*.3,y,x+s*.7,y+s,x+s,y+s/2);else ctx.lineTo(x+s,y+s/2);ctx.stroke();if(style.arrow){ctx.beginPath();ctx.moveTo(x+s,y+s/2);ctx.lineTo(x+s-6,y+s/2-4);ctx.lineTo(x+s-6,y+s/2+4);ctx.closePath();ctx.fillStyle=style.stroke;ctx.fill()}}
    else if(entry.kind==='point'){const image=images.get(pointIconUrl(style));if(image){ctx.globalAlpha=style.iconOpacity;ctx.drawImage(image,x,y,s,s)}}
    else{ctx.strokeRect(x,y,s,s*.65);ctx.fillStyle=entry.kind==='raster'?'#a2bccb':'#dce4e9';ctx.fillRect(x+2,y+2,s-4,s*.65-4)}
    ctx.globalAlpha=1;ctx.fillStyle='#000';ctx.fillText(entry.name,x+s+8,y,Math.max(1,cw-s-26))
   })
  }else if(kind==='north'){
   const cx=bw/2;ctx.fillStyle='#111';ctx.strokeStyle='#111';ctx.lineWidth=2;ctx.textAlign='center';ctx.font=`bold ${Math.min(26,bw*.38)}px sans-serif`;ctx.fillText('N',cx,24);
   if(options.northStyle==='compass'){ctx.beginPath();ctx.arc(cx,bh*.6,Math.min(bw,bh)*.35,0,Math.PI*2);ctx.stroke()}
   ctx.beginPath();ctx.moveTo(cx,36);ctx.lineTo(cx+bw*.27,bh-8);ctx.lineTo(cx,bh*.75);ctx.lineTo(cx-bw*.27,bh-8);ctx.closePath();if(options.northStyle==='minimal')ctx.stroke();else ctx.fill()
  }else{
   ctx.fillStyle=rgba(...options.scaleBackground);ctx.fillRect(0,0,bw,bh);const scale=scaleBarLayout(bw,bh,Math.max(.000001,metersPerPixel),options.scaleStyle);ctx.fillStyle='#111';ctx.strokeStyle='#111';ctx.font=`${scale.fontSize}px sans-serif`;ctx.textAlign='center';ctx.textBaseline='top';ctx.fillText(scale.length>=1000?`${scale.length/1000} km`:`${scale.length} m`,scale.labelX,scale.labelY);ctx.lineWidth=2;
   if(options.scaleStyle==='blocks'){for(let i=0;i<4;i++){ctx.fillStyle=i%2?'white':'#111';ctx.fillRect(scale.barX+i*scale.pixels/4,scale.barY,scale.pixels/4,scale.barHeight)}ctx.strokeRect(scale.barX,scale.barY,scale.pixels,scale.barHeight)}else{ctx.beginPath();ctx.moveTo(scale.barX,scale.barY);ctx.lineTo(scale.barX,scale.barY+scale.barHeight);ctx.lineTo(scale.barX+scale.pixels,scale.barY+scale.barHeight);ctx.lineTo(scale.barX+scale.pixels,scale.barY);if(options.scaleStyle==='double'){ctx.moveTo(scale.barX,scale.barY+3);ctx.lineTo(scale.barX+scale.pixels,scale.barY+3)}ctx.stroke()}
  }
  ctx.restore()
 }
 options.elements.forEach(element=>drawPrintElement(ctx,element,w,h))
}
