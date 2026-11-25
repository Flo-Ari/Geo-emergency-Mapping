import { describe,it,expect } from 'vitest'
import { WheelMotion,wheelPixels } from '../../../frontend/src/directives/smoothWheel'
import { isSendKey } from '../../../frontend/src/agent/chatInput'
describe('delta-based linear wheel motion',()=>{
 it('interpolates in elapsed time without jumping a fixed distance and keeps exact deltas',()=>{
  const m=new WheelMotion(0);m.push(120,1000)
  expect(m.advance(16,1000)).toBe(16);expect(m.advance(16,1000)).toBe(32);expect(m.advance(8,1000)).toBe(40)
  for(let i=0;i<10;i++)m.advance(16,1000)
  expect(m.position).toBe(120);expect(m.done).toBe(true)
  const small=new WheelMotion(0);small.push(60,1000);expect(small.advance(16,1000)).toBe(8)
  const burst=new WheelMotion(0);burst.push(120,1000);burst.advance(16,1000);burst.push(120,1000)
  expect(burst.target).toBe(240);expect(burst.advance(16,1000)).toBeCloseTo(16+224/120*16)
  for(let i=0;i<8;i++)burst.advance(16,1000)
  expect(burst.position).toBe(240);expect(burst.done).toBe(true)
 })
 it('responds immediately to reversal and clamps against live content bounds',()=>{
  const m=new WheelMotion(100);m.push(120,500);m.advance(16,500);m.push(-60,500)
  expect(m.advance(16,500)).toBe(108)
  const end=new WheelMotion(495);end.push(120,500);expect(end.advance(16,500)).toBeGreaterThan(495);expect(end.position).toBeLessThanOrEqual(500)
  for(let i=0;i<8;i++)end.advance(16,500)
  expect(end.position).toBe(500);expect(end.done).toBe(true)
  end.push(50,300);expect(end.advance(16,300)).toBe(300)
 })
 it('retains high-resolution wheel pixels and normalizes line/page devices',()=>{
  expect(wheelPixels(.75,0,20,500)).toBe(.75);expect(wheelPixels(3,1,20,500)).toBe(60);expect(wheelPixels(-1,2,20,500)).toBe(-500)
 })
})
describe('chat composer keys',()=>{
 const enter={key:'Enter',shiftKey:false,ctrlKey:false,metaKey:false,altKey:false,isComposing:false,keyCode:13}
 it('sends plain Enter and leaves Shift+Enter as a native newline',()=>{expect(isSendKey(enter)).toBe(true);expect(isSendKey({...enter,shiftKey:true})).toBe(false)})
 it('does not submit IME confirmation or modified keyboard shortcuts',()=>{
  for(const patch of [{isComposing:true},{keyCode:229},{ctrlKey:true},{metaKey:true},{altKey:true},{key:'a'}])expect(isSendKey({...enter,...patch})).toBe(false)
 })
})
