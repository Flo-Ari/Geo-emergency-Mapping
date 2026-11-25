import {it,expect,vi} from 'vitest'
import {frameQueue} from '../../../frontend/src/frameQueue'
import {symbolCenter,symbolCoordinates,moveMapSymbol} from '../../../frontend/src/symbolEditing'
import {renderSnapshotThematic} from '../../../frontend/src/mapSnapshot'
import {defaultThematic} from '../../../frontend/src/thematic'
import type {MapSymbol} from '../../../frontend/src/mapInteractions'
it('coalesces a burst of pointer samples to the latest sample in one display frame',()=>{
 let callback:FrameRequestCallback|undefined;const paint=vi.fn(),request=vi.fn((fn:FrameRequestCallback)=>{callback=fn;return 4}),cancel=vi.fn();const queue=frameQueue(paint,request,cancel)
 for(let i=0;i<100;i++)queue.push(i)
 expect(request).toHaveBeenCalledTimes(1);callback!(0);expect(paint).toHaveBeenCalledExactlyOnceWith(99)
 queue.push(100);queue.cancel();expect(cancel).toHaveBeenCalledWith(4)
})
it('rotates and scales around the geographic centre, moves without changing size or rotation',()=>{
 const s:MapSymbol={id:1,kind:'arrow',coordinates:[[114.29,30.58],[114.31,30.58]],rotation:90,scale:2}
 const [a,b]=symbolCoordinates(s);expect(a![0]).toBeCloseTo(114.3);expect(b![0]).toBeCloseTo(114.3);expect(a![1]).toBeLessThan(b![1]!)
 const moved=moveMapSymbol(s,[115,31]);expect(symbolCenter(moved)).toEqual([115,31]);expect(moved.rotation).toBe(90);expect(moved.scale).toBe(2)
 const polygon={...s,kind:'arrow' as const,coordinates:[[0,0],[2,0],[2,2],[0,2],[0,0]] as [number,number][]};expect(symbolCenter(polygon)).toEqual([1,1]);const ring=symbolCoordinates(polygon);expect(ring[0]).toEqual(ring.at(-1))
})
it('uses the captured view bitmap directly, filling the layout without stretching the cropped camera bitmap',()=>{
 const draws:unknown[][]=[];const ctx=new Proxy({}, {get:(_t,name)=>(...args:unknown[])=>{if(name==='drawImage')draws.push(args);if(name==='measureText')return {width:10}},set:()=>true}) as CanvasRenderingContext2D
 const output={width:0,height:0,getContext:()=>ctx} as unknown as HTMLCanvasElement,screenshot={width:1440,height:1080} as HTMLCanvasElement,options=structuredClone(defaultThematic)
 const result=renderSnapshotThematic(output,{canvas:screenshot,metersPerPixel:10,mode:'3d',capturedAt:''},options,[])
 expect(draws[0]![0]).toBe(screenshot);expect(Number(draws[0]![3])/Number(draws[0]![4])).toBeCloseTo(Number(draws[0]![7])/Number(draws[0]![8]));expect(Number(draws[0]![7])).toBeCloseTo(output.width*.96);options.elements=[];draws.length=0;result.repaint(options);expect(draws[0]![0]).toBe(screenshot);expect(Number(draws[0]![6])).toBeCloseTo(output.height*.02)
})

it('requests the browser location and reports permission failures without inventing a position',async()=>{
 const {locateDevice}=await import('../../../frontend/src/geolocation')
 const getCurrentPosition=vi.fn((success:PositionCallback,_error?:PositionErrorCallback|null,options?:PositionOptions)=>{expect(options).toMatchObject({enableHighAccuracy:true,timeout:15000});success({coords:{longitude:114.3,latitude:30.58}} as GeolocationPosition)})
 expect(await locateDevice({getCurrentPosition})).toMatchObject({longitude:114.3,latitude:30.58});expect(getCurrentPosition).toHaveBeenCalledTimes(1)
 await expect(locateDevice(undefined)).rejects.toThrow('不支持定位')
 await expect(locateDevice({getCurrentPosition:(_success,error)=>error!({code:1} as GeolocationPositionError)})).rejects.toThrow('定位权限未允许')
})
