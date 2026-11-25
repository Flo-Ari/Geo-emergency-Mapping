import {it,expect} from 'vitest'
import {fireTemplate} from '../../../frontend/src/agent/templates/fireTemplates'
it('builds both reference layouts as styled georeferenced features, labels and page elements',()=>{
 for(const kind of ['fire-isolation','fire-positions'] as const){const result=fireTemplate(kind,(x,y)=>[114+x,31-y]);expect(result.layers.some(l=>l.kind==='text')).toBe(true);expect(result.elements.some(e=>e.kind==='box')).toBe(true);for(const l of result.layers)for(const f of l.collection.features){expect(f.properties?.template).toBe(true);expect(l.style.stroke).toMatch(/^#/)}expect(result.elements.some(e=>e.text.includes('不代表真实火情'))).toBe(true)}
 const positions=fireTemplate('fire-positions',(x,y)=>[x,y]);expect(positions.layers.find(l=>l.name==='智能头盔')?.collection.features).toHaveLength(4);expect(positions.layers.find(l=>l.name==='布控球')?.collection.features).toHaveLength(5)
})
