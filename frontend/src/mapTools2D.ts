import {Marker,type Map,type MapMouseEvent} from 'maplibre-gl'
import {isNewsResource,type ReportState} from './resourceFeed'
import {symbolCoordinates} from './symbolEditing'
import {frameQueue} from './frameQueue'
import {MapLibreScene} from './mapLayerPaint2D'
import {MapLibrePopup} from './mapLibrePopup'
import {paintFeature,type PaintFeature} from './mapLibreData'
import {layerStyle} from './layerStyle'
import type {StoredLayer} from './types/spatial'
import type {ExternalResource} from './types/external'
import {reportGroups,reportPopup,symbolLabels,symbolColors,formatMeasure,type Coordinate,type Interaction,type MapSymbol,type Measurement} from './mapInteractions'
export interface ToolProps { panelOpen?:boolean;sketch?:import('./drawing').SketchConfig;drawing?:boolean;selectedSymbol?:number;movingSymbol?:number;reportState:ReportState;interaction:Interaction;pins:ExternalResource[];symbols:MapSymbol[];measurement?:Measurement;models:StoredLayer[]}
export function mapTools2D(map:Map,props:()=>ToolProps,popup:MapLibrePopup,onDistance:(points:Coordinate[])=>void,onSymbol:(kind:MapSymbol['kind'],points:Coordinate[])=>void,onEdit:(id:number,moving:boolean)=>void,onMove:(id:number,point:Coordinate)=>void){
 const scene=new MapLibreScene(map,'tools'),selectedReport=props().reportState
 let pending:Coordinate[]=[],mode='',reportMarkers:Marker[]=[],measurementLabel:Marker|undefined,destroyed=false
 const primitive=(geometry:PaintFeature['geometry'],key:string,color:string,width=3)=>paintFeature({type:'Feature',geometry,properties:{}},key,layerStyle({stroke:color,fill:color,fillOpacity:.13,strokeWidth:width}))
 function paintSymbols(target?:Coordinate){
  const features:PaintFeature[]=[]
  for(const symbol of props().symbols){const coords=symbolCoordinates(symbol,props().movingSymbol===symbol.id?target:undefined),color=symbolColors[symbol.kind],scale=symbol.scale??1,key='symbol:'+symbol.id
   if(coords.length>1){const feature=primitive({type:'LineString',coordinates:coords},key,color,5*scale);feature.properties.__symbol=symbol.id;feature.properties.__dash=symbol.kind==='evacuation'?'dashed':'solid';features.push(feature)
    const a=map.project(coords.at(-2)!),b=map.project(coords.at(-1)!),angle=Math.atan2(b.y-a.y,b.x-a.x),size=17*scale,point=(x:number,y:number)=>map.unproject([x,y]).toArray() as Coordinate
    const arrow=primitive({type:'Polygon',coordinates:[[coords.at(-1)!,point(b.x-size*Math.cos(angle-.45),b.y-size*Math.sin(angle-.45)),point(b.x-size*Math.cos(angle+.45),b.y-size*Math.sin(angle+.45)),coords.at(-1)!]]},key,color,0);arrow.properties.__fillOpacity=1;arrow.properties.__symbol=symbol.id;features.push(arrow)
   }else{const feature=primitive({type:'Point',coordinates:coords[0]!},key,color),svg=`<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect x="2" y="2" width="44" height="44" rx="12" fill="${color}"/><text x="24" y="34" text-anchor="middle" fill="white" font-size="34">➤</text></svg>`;Object.assign(feature.properties,{__symbol:symbol.id,__image:scene.image('data:image/svg+xml,'+encodeURIComponent(svg)),__scale:32*scale/48,__rotate:symbol.rotation??0});features.push(feature)}
  }
  scene.vector('symbols',features)
 }
 function paintReports(){
  if(destroyed)return
  selectedReport.sync(props().pins)
  const groups=reportGroups(props().pins,c=>{const p=map.project(c);return p.x>=0&&p.y>=0&&p.x<=map.getCanvas().clientWidth&&p.y<=map.getCanvas().clientHeight?p:undefined})
  for(const marker of reportMarkers)marker.remove();reportMarkers=[]
  let found=false
  for(const g of groups){const el=document.createElement('button');el.type='button';el.className='report-pin '+(g.items[0]&&isNewsResource(g.items[0])?'news':g.items[0]?.category);el.textContent=g.items.length>1?String(g.items.length):'●';el.setAttribute('aria-label',g.items.length>1?`${g.items.length} 条地图信息`:g.items[0]!.name)
   const key='report:'+g.items.map(i=>i.id).sort((a,b)=>a-b).join(','),active=g.items.some(i=>i.id===selectedReport.current);el.classList.toggle('popup-feature-open',active)
   el.addEventListener('click',e=>{e.stopPropagation();if(props().drawing||props().sketch||props().interaction.mode)return;selectedReport.toggle(g.items.map(i=>i.id));if(selectedReport.current===undefined)popup.close();paintReports()})
   reportMarkers.push(new Marker({element:el}).setLngLat(g.point).addTo(map))
   if(active){found=true;popup.show(key,g.point,reportPopup(g.items),open=>{el.classList.toggle('popup-feature-open',open);if(!open){selectedReport.close();for(const m of reportMarkers)m.getElement().classList.remove('popup-feature-open')}});if(selectedReport.current===undefined)selectedReport.toggle(g.items.map(i=>i.id))}
  }
  if(!found&&popup.key?.startsWith('report:'))popup.close()
 }
 function paint(){
  if(destroyed)return
  const p=props(),key=String(p.interaction.mode)+p.interaction.symbol;if(mode!==key){pending=[];mode=key}
  paintSymbols();const features:PaintFeature[]=[]
  measurementLabel?.remove();measurementLabel=undefined
  if(p.measurement){const m=p.measurement,coordinates=m.coordinates;features.push(primitive(m.kind==='area'?{type:'Polygon',coordinates:[[...coordinates,coordinates[0]!]]}:{type:'LineString',coordinates},'measurement','#c68a23'))
   if(coordinates.length){const label=document.createElement('span');label.className='measure-label';label.textContent=formatMeasure(m.value,p.interaction.unit,m.kind==='area');measurementLabel=new Marker({element:label,anchor:'bottom'}).setLngLat(coordinates.at(-1)!).addTo(map)}
  }
  for(const [i,point] of pending.entries()){const feature=primitive({type:'Point',coordinates:point},'pending:'+i,'#f29921'),svg='<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><circle cx="8" cy="8" r="6" fill="#f29921" stroke="white" stroke-width="2"/></svg>';feature.properties.__image=scene.image('data:image/svg+xml,'+encodeURIComponent(svg));features.push(feature)}
  scene.vector('measurements',features);scene.finish(['tools-symbols','tools-measurements']);paintReports()
 }
 function tap(point:Coordinate){const p=props();if(p.movingSymbol!==undefined){onMove(p.movingSymbol,point);return true}if(p.interaction.mode!=='distance'&&p.interaction.mode!=='symbol')return false
  pending.push(point)
  if(p.interaction.mode==='distance'&&pending.length===2){onDistance([...pending]);pending=[]}
  else if(p.interaction.mode==='symbol'&&pending.length===2){onSymbol(p.interaction.symbol,[...pending]);pending=[]}
  paint();return true
 }
 const moveQueue=frameQueue<Coordinate>(point=>paintSymbols(point))
 function mousemove(e:MapMouseEvent){if(props().movingSymbol!==undefined)moveQueue.push(e.lngLat.toArray())}
 function handleClick(event:MapMouseEvent,double=false){if(props().drawing||props().sketch)return false;const hit=scene.hit(event.point),id=hit?.properties.__symbol;if(id===undefined)return false;if(props().movingSymbol!==undefined)onMove(Number(id),event.lngLat.toArray());else onEdit(Number(id),double);return true}
 function onMoveEnd(){paintSymbols();paintReports()}
 map.on('moveend',onMoveEnd);map.on('mousemove',mousemove);paint()
 function finishSymbol(){pending=[];paint();return false}
 return {paint,tap,handleClick,finishSymbol,get pendingCount(){return pending.length},clear:()=>{pending=[];paint()},destroy:()=>{destroyed=true;moveQueue.cancel();map.off('mousemove',mousemove);map.off('moveend',onMoveEnd);if(popup.key?.startsWith('report:'))popup.close();for(const marker of reportMarkers)marker.remove();measurementLabel?.remove();scene.destroy()}}
}
