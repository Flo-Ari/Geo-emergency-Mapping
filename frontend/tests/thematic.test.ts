import { describe, expect, it,vi } from 'vitest'
import { mapFrame,project,unproject,thematicBounds,renderThematic,drawThematicDecorations,defaultThematic,thematicTiles } from '../src/thematic'
import { scaleDenominator,scaleText } from '../src/scale'
import type { POI } from '../src/types/spatial'
const f:POI={type:'Feature',id:1,properties:{name:'医院',category:'医院',dataset_id:1},geometry:{type:'Point',coordinates:[114.3,30.58]}}
describe('thematic map geometry and screen scale',()=>{
 it('round trips Web Mercator without losing the map location',()=>{const p=project(114.3,30.58),q=unproject(...p);expect(q[0]).toBeCloseTo(114.3,8);expect(q[1]).toBeCloseTo(30.58,8)})
 it('preserves layout aspect and fully includes the requested area',()=>{const b=thematicBounds([f],[114,30,115,31],undefined,'features');expect(b[0]).toBeLessThan(114.3);expect(b[2]).toBeGreaterThan(114.3);const frame=mapFrame(b,1200,800);expect(frame.dx/frame.dy).toBeCloseTo(1.5);expect(()=>thematicBounds([],b,undefined,'features')).toThrow()})
 it('uses the exact view extent or unified map polygon when requested',()=>{const b:[number,number,number,number]=[114,30,115,31];expect(thematicBounds([f],b,undefined,'view')).toEqual(b);const result=thematicBounds([f],b,{type:'Polygon',coordinates:[[[114.1,30.1],[114.2,30.1],[114.2,30.2],[114.1,30.1]]]},'region');expect(result[0]).toBeLessThan(114.1);expect(result[2]).toBeLessThan(114.3)})
 it('calculates a representative 96 CSS dpi denominator',()=>{expect(scaleDenominator(1)).toBe(3780);expect(scaleText(123456)).toBe('1:123,456')})
})

// Verify the same canvas painter used by preview and export, without a browser/GPU.
it('renders editable footer, multi-column legend, styles and a distance-correct resized scale',()=>{
 const calls:{name:string;args:unknown[]}[]=[],styles:unknown[]=[]
 const ctx=new Proxy({}, {get:(_target,name)=> (...args:unknown[])=>{calls.push({name:String(name),args});if(name==='measureText')return {width:160}},set:(_target,_key,value)=>{styles.push(value);return true}}) as CanvasRenderingContext2D
 const options=structuredClone(defaultThematic)
 options.footerText='武汉市设施分析 · 审核版';options.footerDate='2026年11月';options.dataSource='用户图层';options.author='制图组'
 options.textStyles.title={font:'Arial',size:48,align:'right'};options.widgets.title={x:.1,y:.2,width:.7,height:.08};options.textStyles.footer.font='monospace'
 options.northStyle='compass';options.scaleStyle='blocks';options.legendColumns=2;options.legendRows=1;options.legendBackground=[16,40,140,.4]
 drawThematicDecorations(ctx,options,1800,1200,['医院','学校','公园'],1,10)
 const text=calls.filter(c=>c.name==='fillText').map(c=>c.args[0])
 expect(text).toContain(options.footerText);expect(text).toContain('数据：用户图层');expect(text).toContain(options.footerDate);expect(text).toContain('选中要素');expect(text.some(t=>String(t).startsWith('5 km'))).toBe(true)
 expect(styles).toContain('600 48px Arial');expect(styles).toContain('400 14px monospace');expect(calls.some(c=>c.name==='translate'&&c.args[0]===180&&c.args[1]===240)).toBe(true);expect(styles).toContain('rgba(16,40,140,0.4)');expect(calls.some(c=>c.name==='arc'&&c.args[2]===36)).toBe(true)
 const before=calls.length;options.widgets.scale.width=.15;options.scaleStyle='double';options.northStyle='minimal'
 drawThematicDecorations(ctx,options,1800,1200,['医院'],0,10)
 expect(calls.slice(before).some(c=>c.name==='fillText'&&String(c.args[0]).startsWith('2 km'))).toBe(true)
})

it('adapts base-map zoom to the tile budget instead of rejecting an ordinary print extent',()=>{
 const frame={left:.3,top:.4,dx:.0063,dy:.0063*925/1672}
 const plan=thematicTiles(frame,1672,'standard')
 expect(plan.jobs.length).toBeGreaterThan(0);expect(plan.jobs.length).toBeLessThanOrEqual(100);expect(plan.zoom).toBe(10)
 expect(plan.jobs.every(job=>job.ty>=0&&job.ty<plan.n)).toBe(true)
 const wrapped=thematicTiles({...frame,left:-.02},1672,'satellite')
 expect(wrapped.jobs.length).toBeLessThanOrEqual(100);expect(wrapped.jobs.every(job=>!job.url.includes('/-'))).toBe(true)
})

it('honours visibility independently for every decoration without clearing its settings',()=>{
 const positions:unknown[][]=[],texts:unknown[]=[]
 const ctx=new Proxy({}, {get:(_target,name)=>(...args:unknown[])=>{if(name==='translate')positions.push(args);if(name==='fillText')texts.push(args[0]);if(name==='measureText')return {width:160}},set:()=>true}) as CanvasRenderingContext2D
 for(const kind of ['title','subtitle','footer','legend','north','scale'] as const){
  const options=structuredClone(defaultThematic);options.visible[kind]=false;positions.length=0;texts.length=0
  drawThematicDecorations(ctx,options,1800,1200,['医院'],1,10)
  expect(positions).toHaveLength(5)
  expect(positions).not.toContainEqual([options.widgets[kind].x*1800,options.widgets[kind].y*1200])
  expect(texts.some(text=>String(text).startsWith('底图：')||text==='Geoinfo Mapping')).toBe(false)
  expect(options.title).toBe(defaultThematic.title)
 }
})

it('reuses the map bitmap when moving/resizing and omits it from the export canvas when hidden',async()=>{
 const images:unknown[][]=[],texts:string[]=[],created:unknown[]=[],sourceCalls:string[]=[]
 function context(record:boolean){return new Proxy({}, {get:(_target,name)=>(...args:unknown[])=>{
  if(record&&name==='drawImage')images.push(args)
  if(record&&name==='fillText')texts.push(String(args[0]))
  if(!record)sourceCalls.push(String(name))
  if(name==='measureText')return {width:160}
 },set:()=>true}) as CanvasRenderingContext2D}
 const ctx=context(true),source=context(false)
 vi.stubGlobal('document',{createElement:()=>{const c={width:0,height:0,getContext:()=>source};created.push(c);return c}})
 try{
  const options=structuredClone(defaultThematic);options.basemap='standard';options.basemapVisible=false
  const result=await renderThematic({getContext:()=>ctx} as unknown as HTMLCanvasElement,[f],[114,30,115,31],undefined,[],options,new AbortController().signal)
  const before=sourceCalls.length,originalScale=texts.find(text=>text.includes(' · 1:'))!
  images.length=0;texts.length=0
  options.widgets.map={x:.1,y:.2,width:1672/3600,height:925/2400}
  result.repaint(options)
  expect(images).toHaveLength(1);expect(images[0]!.slice(5)).toEqual([180,240,836,462.5])
  const resizedScale=texts.find(text=>text.includes(' · 1:'))!
  expect(resizedScale).not.toBe(originalScale)
  const denominator=(text:string)=>Number(text.split('1:')[1]!.replaceAll(',',''))
  expect(Math.abs(denominator(resizedScale)-denominator(originalScale)*2)).toBeLessThanOrEqual(1)
  expect(created).toHaveLength(1);expect(sourceCalls).toHaveLength(before)
  options.visible.map=false;images.length=0;result.repaint(options);expect(images).toHaveLength(0)
  options.visible.map=true;result.repaint(options);expect(images).toHaveLength(1)
 }finally{vi.unstubAllGlobals()}
})

it('keeps user polygons, emergency symbols and windowed rasters when only the basemap is hidden',async()=>{
 const urls:string[]=[],sourceCalls:{name:string;args:unknown[]}[]=[],outputText:string[]=[]
 const context=(source:boolean)=>new Proxy({}, {get:(_t,name)=>(...args:unknown[])=>{if(source)sourceCalls.push({name:String(name),args});else if(name==='fillText')outputText.push(String(args[0]));if(name==='measureText')return {width:160}},set:()=>true}) as CanvasRenderingContext2D
 const source=context(true),output=context(false)
 vi.stubGlobal('document',{createElement:()=>({width:0,height:0,getContext:()=>source})})
 vi.stubGlobal('Image',class{onload?:()=>void;crossOrigin='';set src(value:string){urls.push(value);queueMicrotask(()=>this.onload?.())}})
 try{
  const options=structuredClone(defaultThematic);options.basemapVisible=false;options.extent='view'
  await renderThematic({getContext:()=>output} as unknown as HTMLCanvasElement,[],[114.2,30.5,114.4,30.7],undefined,[],options,new AbortController().signal,{buildings:false,model:false,vectors:[{id:-10,name:'候选受灾区域',collection:{type:'FeatureCollection',features:[{type:'Feature',geometry:{type:'Polygon',coordinates:[[[114.2,30.5],[114.3,30.5],[114.3,30.6],[114.2,30.5]]]},properties:{}}]}}],rasters:[{id:-11,bounds:[114.2,30.5,114.4,30.7],url:'/api/workspace/layers/11/preview?bbox=114.2,30.5,114.4,30.7'}],symbols:[{id:1,kind:'arrow',coordinates:[[114.22,30.52],[114.32,30.62]]}]})
  expect(urls).toEqual(['/api/workspace/layers/11/preview?bbox=114.2,30.5,114.4,30.7'])
  expect(sourceCalls.some(c=>c.name==='lineTo')).toBe(true)
  expect(sourceCalls.some(c=>c.name==='rotate')).toBe(true)
  expect(sourceCalls.some(c=>c.name==='drawImage')).toBe(true)
  expect(outputText).toContain('候选受灾区域')
  expect(outputText.some(text=>text.startsWith('底图：'))).toBe(false)
 }finally{vi.unstubAllGlobals()}
})

it('independently hides footer fields and packs remaining text without empty lines',async()=>{
 const {footerLines}=await import('../src/thematic')
 const {reflowFooterWidgets}=await import('../src/thematicLayout')
 const options=structuredClone(defaultThematic);options.author='应急制图组'
 expect(footerLines(options)).toHaveLength(4)
 const boxes=structuredClone(options.widgets),originalBottom=boxes.map.y+boxes.map.height
 options.footerFields.footerDate=false;options.footerFields.dataSource=false
 expect(footerLines(options)).toEqual(['制图：应急制图组',options.footerText])
 const packed=reflowFooterWidgets(boxes,4,2)
 expect(packed.map.y+packed.map.height).toBeCloseTo(originalBottom+.05)
 expect(packed.footer.y+packed.footer.height).toBeCloseTo(boxes.footer.y+boxes.footer.height)
 const restored=reflowFooterWidgets(packed,2,4)
 expect(restored.map.height).toBeCloseTo(boxes.map.height)
 expect(restored.footer.height).toBeCloseTo(boxes.footer.height)
 options.footerFields.author=false;options.footerText='';expect(footerLines(options)).toEqual([])
})
