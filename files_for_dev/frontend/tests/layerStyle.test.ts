import {it,expect} from 'vitest'
import {bezierCoordinates,styledGeometry,layerStyle,pointIconUrl,pointIcons} from '../../../frontend/src/layerStyle'
import {drawingCollection,shouldSampleFreehand} from '../../../frontend/src/drawing'
it('uses cubic Bézier interpolation with stable endpoints and a bounded sample count',()=>{
 const points=[[0,0],[1,1],[2,0]],curve=bezierCoordinates(points);
 expect(curve[0]).toEqual(points[0]);expect(curve.at(-1)).toEqual(points.at(-1));expect(curve.length).toBeGreaterThan(3);expect(points).toEqual([[0,0],[1,1],[2,0]]);
 expect(bezierCoordinates(Array.from({length:1000},(_,i)=>[i/1000,0])).length).toBeLessThanOrEqual(8000);
 expect(styledGeometry({type:'LineString',coordinates:points},layerStyle({bezier:true}))).toEqual({type:'LineString',coordinates:curve});
})
it('ships every requested point symbol as a self-contained image',()=>{
 expect(Object.keys(pointIcons)).toHaveLength(15);
 for(const icon of Object.keys(pointIcons) as (keyof typeof pointIcons)[]){const url=pointIconUrl(layerStyle({icon,iconColor:'#ff0000'}));expect(url.startsWith('data:image/svg+xml,')).toBe(true);expect(decodeURIComponent(url)).toContain('#ff0000')}
})
it('creates points, lines and distinct text features and refuses unfinished curves',()=>{
 const config={kind:'text' as const,text:'现场',icon:'person' as const};
 expect(drawingCollection(config,[[114,30]])?.features[0]?.properties).toMatchObject({name:'现场',__text:true});
 expect(drawingCollection({...config,kind:'bezier'},[[114,30],[115,30]])).toBeUndefined();
 expect(drawingCollection({...config,kind:'line'},[[114,30],[115,30]])?.features[0]?.geometry.type).toBe('LineString');
})

it('samples freehand strokes by screen distance and caps geometry without requiring curve control points',()=>{
 expect(shouldSampleFreehand([10,10],[11,11],1)).toBe(false);
 expect(shouldSampleFreehand([10,10],[13,10],1)).toBe(true);
 expect(shouldSampleFreehand(undefined,[13,10],8000)).toBe(false);
 const config={kind:'freehand' as const,text:'',icon:'poi' as const};
 expect(drawingCollection(config,[[114,30]])).toBeUndefined();
 expect(drawingCollection(config,[[114,30],[114.1,30.1]])?.features[0]?.geometry.type).toBe('LineString');
})
