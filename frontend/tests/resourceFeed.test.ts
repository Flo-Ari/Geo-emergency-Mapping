import {it,expect} from 'vitest'
import {mergeResources,reportSelection} from '../src/resourceFeed'
import {reflowThematicWidgets,defaultWidgets,defaultMapBox,type Decoration} from '../src/thematicLayout'
import type {ExternalResource} from '../src/types/external'
it('does not reopen a dismissed report on pan, refresh or unrelated tool repaint',()=>{
 const state=reportSelection(),first={id:1},second={id:2};expect(state.sync([first])).toBe(1);state.close();expect(state.sync([first])).toBeUndefined();expect(state.sync([... [first]])).toBeUndefined();expect(state.sync([first,second])).toBe(2);state.close();expect(state.toggle([1,2])).toBe(1);expect(state.toggle([1,2])).toBeUndefined();expect(state.sync([first,{...second}])).toBe(2)
})
it('merges by timestamp rather than insertion ID and keeps existing feed rows',()=>{
 const a={id:10,discovered_at:'2026-11-04T12:00:00Z'},b={id:1,discovered_at:'2026-11-05T12:00:00Z'},c={id:2,discovered_at:b.discovered_at};expect(mergeResources([a] as ExternalResource[],[b,c,a] as ExternalResource[]).map(r=>r.id)).toEqual([2,1,10])
})
it('reclaims hidden title and footer bands and restores the same map extent on re-enable',()=>{
 const visible=Object.fromEntries(Object.keys(defaultWidgets).map(key=>[key,true])) as Record<Decoration,boolean>,hidden={...visible,title:false,subtitle:false,footer:false};const result=reflowThematicWidgets(defaultWidgets,visible,hidden);expect(result.map.y).toBeLessThan(defaultWidgets.map.y);expect(result.map.y+result.map.height).toBeGreaterThan(defaultWidgets.map.y+defaultWidgets.map.height);expect(result.map.height).toBeCloseTo(defaultWidgets.map.height+.18);const restore=reflowThematicWidgets(result,hidden,visible);expect(restore.map.y).toBeCloseTo(defaultWidgets.map.y);expect(restore.map.height).toBeCloseTo(defaultWidgets.map.height)
})

it('restores portrait header spacing when title elements are re-enabled',()=>{
 const widgets={...structuredClone(defaultWidgets),map:defaultMapBox('portrait')},visible=Object.fromEntries(Object.keys(widgets).map(key=>[key,true])) as Record<Decoration,boolean>,hidden={...visible,title:false,subtitle:false}
 const shrunk=reflowThematicWidgets(widgets,visible,hidden,'portrait'),restored=reflowThematicWidgets(shrunk,hidden,visible,'portrait');expect(shrunk.map.y).toBeCloseTo(.02);expect(restored.map.y).toBeCloseTo(widgets.map.y);expect(restored.map.height).toBeCloseTo(widgets.map.height)
})
