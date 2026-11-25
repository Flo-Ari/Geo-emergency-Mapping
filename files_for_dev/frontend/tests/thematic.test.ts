import {it,expect} from 'vitest'
import {defaultThematic,drawPrintElement,drawThematicDecorations} from '../../../frontend/src/thematic'
import {makePrintElement,cropRectangle,normalizedCells} from '../../../frontend/src/printElements'
import {renderSnapshotThematic} from '../../../frontend/src/mapSnapshot'
function painter(){
 const calls:{name:string;args:unknown[]}[]=[],styles:Record<string,unknown[]>={};
 const ctx=new Proxy({}, {get:(_target,name)=>(...args:unknown[])=>{calls.push({name:String(name),args});if(name==='measureText')return {width:String(args[0]).length*10}},set:(_target,key,value)=>{(styles[String(key)]??=[]).push(value);return true}}) as CanvasRenderingContext2D;
 return {ctx,calls,styles}
}
it('supports independent title, text and table elements with rich text instead of fixed subtitle/footer fields',()=>{
 const {ctx,calls,styles}=painter(),title=makePrintElement('title'),text=makePrintElement('text'),table=makePrintElement('table');
 title.text='第一标题';text.text='说明';text.bold=true;text.italic=true;text.underline=true;text.font='Arial';text.fontSize=25;text.color='#123456';
 table.cells=[['车辆','数量'],['救援车','3']];
 for(const e of [title,text,table])drawPrintElement(ctx,e,1800,1200);
 const texts=calls.filter(c=>c.name==='fillText').map(c=>c.args[0]);expect(texts).toContain('第一标题');expect(texts).toContain('说明');expect(texts).toContain('救援车');expect(styles.font).toContain('italic bold 25px Arial');expect(styles.fillStyle).toContain('#123456');
 const before=calls.length;title.visible=false;drawPrintElement(ctx,title,1800,1200);expect(calls).toHaveLength(before);
 expect(defaultThematic).not.toHaveProperty('subtitle');expect(defaultThematic).not.toHaveProperty('footerText');expect(defaultThematic.visible).not.toHaveProperty('map');
})
it('paints frame fill opacity, outline dash and rotation without changing other objects',()=>{
 const {ctx,calls,styles}=painter(),frame=makePrintElement('box');frame.rotation=30;frame.background='#ff0000';frame.backgroundOpacity=.4;frame.borderDash='dashed';frame.borderWidth=5;
 drawPrintElement(ctx,frame,1800,1200);
 expect(calls.some(c=>c.name==='rotate'&&c.args[0]===Math.PI/6)).toBe(true);expect(calls.some(c=>c.name==='setLineDash'&&JSON.stringify(c.args[0])==='[12,7]')).toBe(true);expect(styles.fillStyle).toContain('#ff0000');expect(styles.lineWidth).toContain(5);expect(calls.filter(c=>c.name==='strokeRect')).toHaveLength(1);
})
it('legend polygon swatches contain an outline only, and can show raster and point/line layers',()=>{
 const {ctx,calls}=painter(),options=structuredClone(defaultThematic);options.elements=[];options.visible={legend:true,north:false,scale:false};
 drawThematicDecorations(ctx,options,1800,1200,[{name:'危险区域',kind:'polygon'},{name:'路线',kind:'line',style:{bezier:true}}],10);
 expect(calls.filter(c=>c.name==='fillRect')).toHaveLength(1); // legend background only
 expect(calls.filter(c=>c.name==='strokeRect')).toHaveLength(1);
 expect(calls.filter(c=>c.name==='fillText').map(c=>c.args[0])).toEqual(['图例','危险区域','路线']);
 expect(calls.some(c=>c.name==='bezierCurveTo')).toBe(true);
})
it('keeps the actual camera bitmap in both orientations and reclaims the title band when no title is visible',()=>{
 for(const layout of ['portrait','landscape'] as const){
  const {ctx,calls}=painter(),options={...structuredClone(defaultThematic),layout};options.visible={legend:false,north:false,scale:false};
  const bitmap={width:1800,height:1200} as HTMLCanvasElement,canvas={getContext:()=>ctx} as HTMLCanvasElement;
  const result=renderSnapshotThematic(canvas,{canvas:bitmap,mode:'3d',metersPerPixel:10,capturedAt:''},options,[]);
  const first=calls.find(c=>c.name==='drawImage')!.args;expect(first[0]).toBe(bitmap);expect(Number(first[3])/Number(first[4])).toBeCloseTo(Number(first[7])/Number(first[8]));
  calls.length=0;options.elements[0]!.visible=false;result.repaint(options);const second=calls.find(c=>c.name==='drawImage')!.args;
  expect(second[0]).toBe(bitmap);expect(Number(second[6])).toBeLessThan(Number(first[6]));
 }
})
it('bounds image crop coordinates inside the actual image and parses spreadsheet-like table content',()=>{
 const c=cropRectangle({x:.8,y:.9,width:.5,height:.5},1000,500);
 expect(c.x+c.width).toBeCloseTo(1000);expect(c.y+c.height).toBeCloseTo(500);
 expect(normalizedCells('设备\t数量\n车辆\t3')).toEqual([['设备','数量'],['车辆','3']]);
})

it('supports moving and resizing the map frame without changing the captured camera bitmap',()=>{
 const {ctx,calls}=painter(),options=structuredClone(defaultThematic),bitmap={width:1920,height:1080} as HTMLCanvasElement,canvas={getContext:()=>ctx} as HTMLCanvasElement;
 options.mapBox={x:.1,y:.2,width:.7,height:.6};renderSnapshotThematic(canvas,{canvas:bitmap,mode:'3d',metersPerPixel:10,capturedAt:''},options,[]);
 const draw=calls.find(c=>c.name==='drawImage')!.args;expect(draw.slice(5)).toEqual([180,240,1260,720]);expect(Number(draw[3])/Number(draw[4])).toBeCloseTo(1260/720);
})

it('fits table text to short rows instead of silently producing an empty table',()=>{
 const {ctx,calls}=painter(),table=makePrintElement('table');table.box={x:.5,y:.8,width:.3,height:.12};table.fontSize=17;table.cells=[['机位类型','数量'],['固定','3'],['移动','4'],['无人机','1'],['布控球','5'],['头盔','4']];drawPrintElement(ctx,table,1800,1200);expect(calls.filter(c=>c.name==='fillText')).toHaveLength(12)
})
