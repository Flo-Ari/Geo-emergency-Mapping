import {it,expect,vi} from 'vitest'
import {reportBillboard,reportCardLayout} from '../../../frontend/src/reportBillboard'
import type {ExternalResource} from '../../../frontend/src/types/external'
it('reserves a gutter but paints a scroll track only when more than two entries exist',()=>{
 const rects:unknown[][]=[],fonts:string[]=[];const ctx=new Proxy({}, {get:(_t,k)=>k==='measureText'?()=>({width:20}):(...args:unknown[])=>{if(k==='fillRect')rects.push(args)},set:(_t,k,v)=>{if(k==='font')fonts.push(String(v));return true}})
 vi.stubGlobal('document',{createElement:()=>({width:0,height:0,getContext:()=>ctx})})
 try{const item={name:'新闻标题',content:'简要内容',origin:'news',location:{name:'武汉市',precision:'地名代表点'},meta:{}} as ExternalResource
 reportBillboard([item]);expect(rects).toHaveLength(0);expect(fonts).toContain('bold 24px sans-serif');expect(fonts).toContain('22px sans-serif')
 reportBillboard([item,item]);expect(rects).toHaveLength(0)
 reportBillboard([item,item,item]);expect(rects).toHaveLength(2);expect(reportCardLayout(1).height).toBeLessThan(reportCardLayout(2).height)
 }finally{vi.unstubAllGlobals()}
})
