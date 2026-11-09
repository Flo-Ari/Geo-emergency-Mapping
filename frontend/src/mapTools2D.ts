import {symbolCoordinates} from './symbolEditing'
import {frameQueue} from './frameQueue'
import L from 'leaflet'
import type {ReportState} from './resourceFeed'
import type {StoredLayer} from './types/spatial'
import type {ExternalResource} from './types/external'
import {reportGroups,reportPopup,symbolLabels,symbolColors,formatMeasure,type Coordinate,type Interaction,type MapSymbol,type Measurement} from './mapInteractions'
export interface ToolProps {drawing?:boolean;selectedSymbol?:number;movingSymbol?:number;reportState:ReportState;interaction:Interaction;pins:ExternalResource[];symbols:MapSymbol[];measurement?:Measurement;models:StoredLayer[]}
export function mapTools2D(map:L.Map,props:()=>ToolProps,onDistance:(points:Coordinate[])=>void,onSymbol:(kind:MapSymbol['kind'],points:Coordinate[])=>void,onEdit:(id:number,moving:boolean)=>void,onMove:(id:number,point:Coordinate)=>void){
 const group=L.layerGroup().addTo(map),sketch=L.layerGroup().addTo(map);const selectedReport=props().reportState;let repainting=false;let pending:Coordinate[]=[],mode=''
 const symbolLayers=new Map<number,{shape?:L.Polyline|L.Polygon;marker?:L.Marker;arrow?:HTMLElement}>();let stoppedDragging=false
 function attach(layer:L.Layer,s:MapSymbol){layer.on('click',(e:L.LeafletMouseEvent)=>{if(e.originalEvent)L.DomEvent.stopPropagation(e.originalEvent);if(props().movingSymbol===s.id)onMove(s.id,[e.latlng.lng,e.latlng.lat]);else onEdit(s.id,false)});layer.on('dblclick',(e:L.LeafletMouseEvent)=>{if(e.originalEvent)L.DomEvent.stopPropagation(e.originalEvent);onEdit(s.id,true)})}
 const moveQueue=frameQueue<Coordinate>(point=>{const id=props().movingSymbol,s=props().symbols.find(s=>s.id===id),entry=id===undefined?undefined:symbolLayers.get(id);if(!s||!entry)return;const coords=symbolCoordinates(s,point),latlngs=coords.map(c=>[c[1],c[0]] as [number,number]);entry.shape?.setLatLngs(latlngs);entry.marker?.setLatLng(latlngs.at(-1)!);if(entry.arrow){const a=map.latLngToContainerPoint(latlngs[0]!),b=map.latLngToContainerPoint(latlngs.at(-1)!);entry.arrow.style.transform=`rotate(${Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI}deg)`}})
 function mousemove(e:L.LeafletMouseEvent){if(props().movingSymbol!==undefined)moveQueue.push([e.latlng.lng,e.latlng.lat])}
 function paint(){
  const p=props();const key=String(p.interaction.mode)+p.interaction.symbol;if(mode!==key){pending=[];sketch.clearLayers();mode=key}
  selectedReport.sync(p.pins);repainting=true;group.clearLayers();symbolLayers.clear();const moving=p.movingSymbol!==undefined;if(moving&&map.dragging.enabled()){map.dragging.disable();stoppedDragging=true}else if(!moving&&stoppedDragging){map.dragging.enable();stoppedDragging=false};const view=map.getBounds()
  if(p.measurement){const m=p.measurement,coords=m.coordinates.map(c=>[c[1],c[0]] as [number,number]),label=formatMeasure(m.value,p.interaction.unit,m.kind==='area');(m.kind==='area'?L.polygon(coords,{color:'#c68a23',fillOpacity:.13}):L.polyline(coords,{color:'#c68a23',weight:3})).bindTooltip(label,{permanent:true,direction:'center',className:'measure-label'}).addTo(group)}
  for(const s of p.symbols){const coords=symbolCoordinates(s),a=coords[0]!,b=coords.at(-1)!,color=symbolColors[s.kind],scale=s.scale??1;if(!coords.some(c=>view.contains([c[1],c[0]])))continue
   const entry:{shape?:L.Polyline|L.Polygon;marker?:L.Marker;arrow?:HTMLElement}={}
   if(s.kind==='danger'){entry.shape=L.polygon(coords.map(c=>[c[1],c[0]]),{color,weight:p.selectedSymbol===s.id?4:2,dashArray:'6 4',fillColor:color,fillOpacity:.22,bubblingMouseEvents:false}).bindTooltip(symbolLabels[s.kind]).addTo(group);attach(entry.shape!,s)}
   else if(coords.length===2){entry.shape=L.polyline(coords.map(c=>[c[1],c[0]]),{color,weight:5*scale,dashArray:s.kind==='evacuation'?'8 6':undefined,bubblingMouseEvents:false}).addTo(group);attach(entry.shape!,s);const aa=map.latLngToContainerPoint([a[1],a[0]]),bb=map.latLngToContainerPoint([b[1],b[0]]),node=document.createElement('span');node.textContent='➤';node.style.cssText=`color:${color};transform:rotate(${Math.atan2(bb.y-aa.y,bb.x-aa.x)*180/Math.PI}deg);display:block;font-size:${30*scale}px`;entry.arrow=node;entry.marker=L.marker([b[1],b[0]],{title:symbolLabels[s.kind],icon:L.divIcon({html:node,className:'map-symbol-arrow',iconSize:[28*scale,28*scale],iconAnchor:[14*scale,14*scale]})}).bindTooltip(symbolLabels[s.kind]).addTo(group);attach(entry.marker,s)}
   else{const el=document.createElement('span');el.className='map-symbol-badge '+s.kind;el.textContent={rescue:'✚',command:'⚑',danger:'!',blockade:'⊘'}[s.kind as 'rescue']??'⚑';el.style.cssText=`background:${color};width:${32*scale}px;height:${32*scale}px;font-size:${20*scale}px;transform:rotate(${s.rotation??0}deg)`;entry.marker=L.marker([a[1],a[0]],{title:symbolLabels[s.kind],icon:L.divIcon({html:el,className:'map-symbol',iconSize:[32*scale,32*scale],iconAnchor:[16*scale,16*scale]})}).bindTooltip(symbolLabels[s.kind]).addTo(group);attach(entry.marker,s)}
   symbolLayers.set(s.id,entry)
  }
  for(const model of p.models){if(model.longitude===undefined||model.latitude===undefined||!view.contains([model.latitude,model.longitude]))continue;L.marker([model.latitude,model.longitude],{icon:L.divIcon({html:'◇',className:'landmark-symbol',iconSize:[24,24]})}).bindTooltip(model.name+' · 三维模型').addTo(group)}
  const groups=reportGroups(p.pins,c=>view.contains([c[1],c[0]])?map.latLngToContainerPoint([c[1],c[0]]):undefined)
  for(const g of groups){const popup=reportPopup(g.items),el=document.createElement('span');el.className='report-pin '+(g.items[0]?.origin==='news'?'news':g.items[0]?.category);el.textContent=g.items.length>1?String(g.items.length):'●';const marker=L.marker([g.point[1],g.point[0]],{icon:L.divIcon({html:el,className:'report-marker',iconSize:[30,30],iconAnchor:[15,15]})}).bindPopup(popup,{maxWidth:310,maxHeight:250,autoPan:false}).addTo(group);marker.on('popupopen',()=>{if(!repainting&&!g.items.some(i=>i.id===selectedReport.current))selectedReport.toggle(g.items.map(i=>i.id))});marker.on('popupclose',()=>{if(!repainting)selectedReport.close()});if(g.items.some(i=>i.id===selectedReport.current))marker.openPopup()}
  repainting=false
 }
 function tap(point:Coordinate){const p=props();if(p.movingSymbol!==undefined){onMove(p.movingSymbol,point);return true}if(p.interaction.mode!=='distance'&&p.interaction.mode!=='symbol')return false
  pending.push(point);sketch.clearLayers();if(p.interaction.mode==='symbol'&&p.interaction.symbol==='danger'&&pending.length>1)L.polygon(pending.map(c=>[c[1],c[0]]),{color:symbolColors.danger,fillOpacity:.15,dashArray:'5 4'}).addTo(sketch);for(const c of pending)L.circleMarker([c[1],c[0]],{radius:5,color:'#f29921'}).addTo(sketch)
  if(p.interaction.mode==='distance'&&pending.length===2){onDistance([...pending]);pending=[];sketch.clearLayers()}
  else if(p.interaction.mode==='symbol'&&(p.interaction.symbol==='danger'?false:pending.length===2||!['arrow','evacuation'].includes(p.interaction.symbol))){onSymbol(p.interaction.symbol,[...pending]);pending=[];sketch.clearLayers()}
  return true
 }
 map.on('moveend zoomend',paint);map.on('mousemove',mousemove);paint()
 function finishSymbol(){if(props().interaction.mode==='symbol'&&props().interaction.symbol==='danger'&&pending.length>=3){onSymbol('danger',[...pending,pending[0]!]);pending=[];sketch.clearLayers();paint();return true}return false}
 return {paint,tap,finishSymbol,get pendingCount(){return pending.length},clear:()=>{pending=[];sketch.clearLayers()},destroy:()=>{moveQueue.cancel();if(stoppedDragging)map.dragging.enable();map.off('mousemove',mousemove);map.off('moveend zoomend',paint);map.removeLayer(group);map.removeLayer(sketch)}}
}
