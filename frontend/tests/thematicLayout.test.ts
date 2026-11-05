import { describe,expect,it } from 'vitest'
import { constrainBox,transformBox,defaultMapBox,mapPlacement,legendGrid,rgba,parseRgba,scaleBarLayout,thematicBlob,thematicFilename } from '../src/thematicLayout'
describe('thematic editor and export',()=>{
 it('moves and resizes in normalized page coordinates with page-edge limits',()=>{
  const box={x:.2,y:.3,width:.3,height:.2}
  expect(transformBox(box,.1,-.1)).toEqual({x:.30000000000000004,y:.19999999999999998,width:.3,height:.2})
  expect(transformBox(box,2,2)).toEqual({x:.7,y:.8,width:.3,height:.2})
  const resized=transformBox(box,2,2,true);expect(resized.x).toBeCloseTo(.2);expect(resized.y).toBeCloseTo(.3);expect(resized.width).toBeCloseTo(.8);expect(resized.height).toBeCloseTo(.7)
  expect(transformBox(box,-2,-2,true).width).toBe(.035)
  expect(constrainBox({x:-1,y:2,width:1,height:1})).toEqual({x:0,y:1-.98,width:.98,height:.98})
  expect(box).toEqual({x:.2,y:.3,width:.3,height:.2})
 })
 it('fits both page orientations and crops resized map frames uniformly around their centre',()=>{
  for(const layout of ['landscape','portrait'] as const){const box=defaultMapBox(layout);expect(constrainBox(box)).toEqual(box);expect(box.x+box.width).toBeLessThan(1);expect(box.y+box.height).toBeLessThan(1)}
  const p=mapPlacement(1600,900,800,600)
  expect(p.scale).toBeCloseTo(2/3);expect(p.sw/p.sh).toBeCloseTo(800/600)
  expect(p.sx+p.sw/2).toBe(800);expect(p.sy+p.sh/2).toBe(450)
  expect(p.sw*p.scale).toBe(800);expect(p.sh*p.scale).toBe(600)
  expect(mapPlacement(1600,900,800,450)).toEqual({sx:0,sy:0,sw:1600,sh:900,scale:.5})
 })
 it('keeps every legend item when configured rows are insufficient and clamps RGBA',()=>{
  expect(legendGrid(13,2,3)).toEqual({rows:5,columns:3})
  expect(legendGrid(3,4,2)).toEqual({rows:4,columns:2})
  expect(rgba(-2,256,128.7,1.5)).toBe('rgba(0,255,129,1)')
  expect(rgba(12,20,30,.35)).toBe('rgba(12,20,30,0.35)')
 })
 it('exports the requested encoding and refuses browsers silently falling back to PNG',async()=>{
  const fake=(type:string)=>({toBlob(callback:BlobCallback){callback(new Blob(['image'],{type}))}} as HTMLCanvasElement)
  expect((await thematicBlob(fake('image/jpeg'),'jpeg')).type).toBe('image/jpeg')
  expect((await thematicBlob(fake('image/webp'),'webp')).type).toBe('image/webp')
  await expect(thematicBlob(fake('image/png'),'webp')).rejects.toThrow('不支持')
  expect(thematicFilename('武汉/设施:分布','jpeg')).toBe('武汉_设施_分布.jpeg')
 })
})

it('converts picker colors including transparency without losing RGBA channels',()=>{
 expect(parseRgba('rgba(16, 40, 140, 0.35)')).toEqual([16,40,140,.35])
 expect(parseRgba('rgb(72, 190, 254)')).toEqual([72,190,254,1])
 expect(()=>parseRgba('unknown')).toThrow('颜色格式无效')
})
it('centers the scale and label as one compact group for all styles',()=>{
 for(const style of ['line','blocks','double'] as const){const b=scaleBarLayout(540,90,10,style)
 expect(b.barX+b.pixels/2).toBe(270);expect(b.labelX).toBe(270);expect(b.barY-b.labelY-b.fontSize).toBe(4)
 expect(b.labelY+(b.groupHeight/2)).toBe(45);expect(b.length).toBe(5000)}
})
