import {it,expect} from 'vitest'
import {mergeResources,reportSelection,resourcePoint,resourceHeading} from '../../../frontend/src/resourceFeed'
import type {ExternalResource} from '../../../frontend/src/types/external'
it('does not reopen a dismissed report on pan, refresh or unrelated tool repaint',()=>{
 const state=reportSelection(),first={id:1},second={id:2};expect(state.sync([first])).toBe(1);state.close();expect(state.sync([first])).toBeUndefined();expect(state.sync([... [first]])).toBeUndefined();expect(state.sync([first,second])).toBe(2);state.close();expect(state.toggle([1,2])).toBe(1);expect(state.toggle([1,2])).toBeUndefined();expect(state.sync([first,{...second}])).toBe(2)
})
it('merges by timestamp rather than insertion ID and keeps existing feed rows',()=>{
 const a={id:10,discovered_at:'2026-11-04T12:00:00Z'},b={id:1,discovered_at:'2026-11-05T12:00:00Z'},c={id:2,discovered_at:b.discovered_at};expect(mergeResources([a] as ExternalResource[],[b,c,a] as ExternalResource[]).map(r=>r.id)).toEqual([2,1,10])
})

it('keeps news and ordinary feature headings distinct and never maps an unresolved location',()=>{
 const news={origin:'news',location:{longitude:null,latitude:null},meta:{}} as ExternalResource
 expect(resourceHeading([news])).toBe('地理新闻');expect(resourcePoint(news)).toBeUndefined()
 expect(resourceHeading([{...news,origin:'layer'}])).toBe('要素信息')
 expect(resourceHeading([{...news,origin:'agent',meta:{submission_type:'news'}}])).toBe('地理新闻')
 expect(resourcePoint({...news,location:{name:'原文',longitude:114.3,latitude:30.58,precision:'原文坐标'}})).toEqual([114.3,30.58])
})
