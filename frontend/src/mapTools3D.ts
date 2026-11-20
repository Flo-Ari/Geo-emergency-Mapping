import {highlightPopupFeature} from './popupHighlight'
import {resourcePoint,isNewsResource} from './resourceFeed'
import {symbolCoordinates,symbolCenter} from './symbolEditing'
import {frameQueue} from './frameQueue'
import {CallbackProperty,CallbackPositionProperty,Matrix3,Cartesian2,Cartesian3,Color,CustomDataSource,Matrix4,Transforms,SceneTransforms,ScreenSpaceEventHandler,ScreenSpaceEventType,PolylineArrowMaterialProperty,PolygonHierarchy,HeightReference,VerticalOrigin,HorizontalOrigin,NearFarScalar,BillboardGraphics,ConstantPositionProperty,ConstantProperty,type Viewer,type Entity,type EntityCollection} from 'cesium'
import {reportBillboard,reportMarker,symbolMarker,reportCardLayout,REPORT_WIDTH,REPORT_HEADER,REPORT_ROW} from './reportBillboard'
import type {ExternalResource} from './types/external'
import {axisDragDistance,reportGroups,reportPopup,symbolColors,symbolLabels,formatMeasure,type Coordinate,type MapSymbol} from './mapInteractions'
import type {ToolProps} from './mapTools2D'
export function mapTools3D(viewer:Viewer,props:()=>ToolProps,onDistance:(points:Coordinate[])=>void,onSymbol:(kind:MapSymbol['kind'],points:Coordinate[])=>void,onEdit:(id:number,moving:boolean)=>void,onMove:(id:number,point:Coordinate)=>void){
 const data=new CustomDataSource('map-tools');void viewer.dataSources.add(data)
 const ruler=new CustomDataSource('visual-ruler');void viewer.dataSources.add(ruler)
 const feedback=document.createElement('div');feedback.className='ruler-drag-status normal-glass';feedback.setAttribute('role','status');feedback.hidden=true;viewer.container.append(feedback);let feedbackTimer:ReturnType<typeof setTimeout>|undefined
 const handler=new ScreenSpaceEventHandler(viewer.canvas),reports=new CustomDataSource('geographic-reports'),reportCards=new CustomDataSource('geographic-info-cards');void viewer.dataSources.add(reports);void viewer.dataSources.add(reportCards)
 let cardPixelOffset=new Cartesian2(20,-20)
 let lastSymbolHit:{id:number;point:Cartesian2;time:number}|undefined
 const selectedReport=props().reportState;let activeItems:ExternalResource[]=[],cardKey='',cardOffset=0,lastPointer=new Cartesian2(),featureInfo:ExternalResource|undefined
 let featureCollection:EntityCollection|undefined,featureEntity:Entity|undefined,restoreFeature:(()=>void)|undefined
 function clearFeature(){restoreFeature?.();restoreFeature=undefined;featureEntity=undefined;featureCollection=undefined;featureInfo=undefined}
 const reportTints=new Map<string,string>()
 const distanceScale=new NearFarScalar(100,1,500000,.65)
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.classList.add('cesium-ruler-overlay');svg.setAttribute('aria-hidden','true');viewer.container.append(svg)
 function rulerFrame(point:Cartesian3){return Matrix4.multiply(Transforms.eastNorthUpToFixedFrame(point),Matrix4.fromRotationTranslation(Matrix3.fromRotationZ(rulerRotation)),new Matrix4())}
 const axisLines=['#f33','#32e454','#318dff'].map((color,axis)=>{const line=document.createElementNS('http://www.w3.org/2000/svg','line');line.setAttribute('stroke',color);line.setAttribute('stroke-width','3');line.dataset.axis=String(axis);svg.append(line);return line})
 function paintAxisOverlay(){
  if(!origin||props().interaction.mode!=='ruler'){svg.style.display='none';return};svg.style.display='block'
  svg.setAttribute('viewBox',`0 0 ${viewer.canvas.clientWidth} ${viewer.canvas.clientHeight}`)
  const frame=rulerFrame(origin),start=SceneTransforms.worldToWindowCoordinates(viewer.scene,origin),length=props().interaction.rulerStep*10
  axisLines.forEach((line,axis)=>{const end=SceneTransforms.worldToWindowCoordinates(viewer.scene,Matrix4.multiplyByPoint(frame,new Cartesian3(axis===0?length:0,axis===1?length:0,axis===2?length:0),new Cartesian3()));if(!start||!end){line.style.display='none';return};line.style.display='';line.setAttribute('x1',String(start.x));line.setAttribute('y1',String(start.y));line.setAttribute('x2',String(end.x));line.setAttribute('y2',String(end.y))})
 }
 let origin:Cartesian3|undefined,rulerRotation=0,pending:Coordinate[]=[],lastSymbol='',lastMode:ToolProps['interaction']['mode']=null,drag:{origin:Cartesian3;ground:Cartesian3}|undefined,movingTarget:Coordinate|undefined,cardDragging=false
 function groundAt(position:Cartesian2){const ray=viewer.camera.getPickRay(position);return ray?viewer.scene.globe.pick(ray,viewer.scene)??viewer.camera.pickEllipsoid(position,viewer.scene.globe.ellipsoid):undefined}
 const symbolMoveQueue=frameQueue<Cartesian2>(position=>{if(props().movingSymbol===undefined)return;const p=groundAt(position);if(!p)return;const c=viewer.scene.globe.ellipsoid.cartesianToCartographic(p);movingTarget=[c.longitude*180/Math.PI,c.latitude*180/Math.PI];viewer.scene.requestRender()})
 function rulerPaint(){
  ruler.entities.removeAll();if(props().interaction.mode!=='ruler'||!origin)return
  const colors=[Color.RED,Color.LIME,Color.DODGERBLUE],names=['X · 东','Y · 北','Z · 高'],step=props().interaction.rulerStep,length=step*10,frame=rulerFrame(origin)
  for(let axis=0;axis<3;axis++){
   const v=(value:number)=>{const p=new Cartesian3();if(axis===0)p.x=value;else if(axis===1)p.y=value;else p.z=value;return Matrix4.multiplyByPoint(frame,p,new Cartesian3())}
   ruler.entities.add({id:`ruler-${axis}`,polyline:{positions:[origin,v(length)],width:4,material:colors[axis],depthFailMaterial:colors[axis]}})
   ruler.entities.add({id:`ruler-${axis}:handle`,position:v(length),point:{pixelSize:15,color:colors[axis],outlineColor:Color.WHITE,outlineWidth:2,disableDepthTestDistance:Infinity},label:{text:names[axis],font:'13px sans-serif',pixelOffset:new Cartesian2(axis===1?-30:axis===2?38:28,-18),fillColor:colors[axis],showBackground:true,disableDepthTestDistance:Infinity}})
   for(let i=0;i<=10;i++)ruler.entities.add({id:`ruler-${axis}:tick-${i}`,position:v(i*step),point:{pixelSize:i%5===0?7:4,color:colors[axis],disableDepthTestDistance:Infinity},label:i%5===0&&(i!==0||axis===0)?{text:formatMeasure(i*step,props().interaction.unit),font:'11px sans-serif',pixelOffset:new Cartesian2(axis===1?-34:axis===2?34:0,axis===0?15:0),fillColor:Color.WHITE,showBackground:true,disableDepthTestDistance:Infinity}:undefined})
  }
  ruler.entities.add({id:'ruler-origin',position:origin,point:{pixelSize:18,color:Color.WHITE,outlineColor:Color.DARKSLATEGRAY,outlineWidth:2,disableDepthTestDistance:Infinity},label:{text:'原点 · 拖动',font:'12px sans-serif',pixelOffset:new Cartesian2(-45,25),showBackground:true,disableDepthTestDistance:Infinity}})
  ruler.entities.add({id:'ruler-rotate',position:origin,label:{text:'↻',font:'bold 30px sans-serif',pixelOffset:new Cartesian2(36,-26),fillColor:Color.DARKSLATEGRAY,showBackground:true,backgroundColor:Color.WHITE.withAlpha(.9),disableDepthTestDistance:Infinity}})
 }
 function paintReports(){
  if(viewer.isDestroyed())return
  if(featureEntity){const current=featureCollection?.getById(featureEntity.id);if(!current)clearFeature();else if(current!==featureEntity){restoreFeature?.();featureEntity=current;restoreFeature=highlightPopupFeature(current)}}
  const previous=selectedReport.current;selectedReport.sync(props().pins);if(previous!==selectedReport.current)clearFeature()
  const groups=reportGroups(props().pins,c=>{const p=SceneTransforms.worldToWindowCoordinates(viewer.scene,Cartesian3.fromDegrees(...c));if(!p||p.x<0||p.y<0||p.x>viewer.canvas.clientWidth||p.y>viewer.canvas.clientHeight)return;return p})
  activeItems=[];const keep=new Set<string>()
  for(const g of groups){
   const point=Cartesian3.fromDegrees(...g.point),color=Color.fromCssColorString(g.items[0]&&isNewsResource(g.items[0])?'#169dcc':g.items[0]?.category==='rescue'?'#cf2939':g.items[0]?.category==='command'?'#4b6535':'#5c6571'),id='report:'+g.items.map(i=>i.id).join(',')
   const opened=g.items.some(i=>i.id===selectedReport.current)&&!featureInfo,markerColor=opened?new Color(color.red*.8,color.green*.8,color.blue*.8,color.alpha):color
   keep.add(id);if(!reports.entities.getById(id))reports.entities.add({id,position:point,billboard:{image:reportMarker(g.items.length,markerColor.toCssColorString()),width:g.items.length>1?32:22,height:g.items.length>1?32:22,heightReference:HeightReference.CLAMP_TO_GROUND,verticalOrigin:VerticalOrigin.CENTER,scaleByDistance:distanceScale}})
   const marker=reports.entities.getById(id)!;marker.position=new ConstantPositionProperty(point)
   const tintKey=markerColor.toCssColorString();if(reportTints.get(id)!==tintKey){marker.billboard!.image=new ConstantProperty(reportMarker(g.items.length,tintKey));reportTints.set(id,tintKey)}
   if(g.items.some(i=>i.id===selectedReport.current))activeItems=g.items
  }
  for(const entity of [...reports.entities.values])if(!keep.has(entity.id)){reports.entities.remove(entity);reportTints.delete(entity.id)}
  const items=featureInfo?[featureInfo]:activeItems
  if(items.length){
   cardOffset=Math.max(0,Math.min(cardOffset,Math.max(0,items.length-2)));const p=resourcePoint(items[0]!);if(!p)return
   const layout=reportCardLayout(items.length),base=Cartesian3.fromDegrees(...p),surface=Cartesian3.fromDegrees(...p,viewer.scene.globe.getHeight(viewer.scene.globe.ellipsoid.cartesianToCartographic(base))??0),anchor=SceneTransforms.worldToWindowCoordinates(viewer.scene,surface)
   if(anchor){const scale=cardScale(surface),left=Math.max(8,Math.min(viewer.canvas.clientWidth-layout.width*scale-8,anchor.x+20*scale)),bottom=Math.max(layout.height*scale+64,Math.min(viewer.canvas.clientHeight-8,anchor.y-20*scale));cardPixelOffset=new Cartesian2((left-anchor.x)/scale,(bottom-anchor.y)/scale)}
   const key=items.map(i=>i.id+':'+i.name+':'+i.content+':'+JSON.stringify(i.location)+':'+i.origin).join('|')+':'+cardOffset,entity=reportCards.entities.getOrCreateEntity('report-card');entity.position=new ConstantPositionProperty(base)
   if(key!==cardKey){cardKey=key;entity.billboard=new BillboardGraphics({image:reportBillboard(items,cardOffset),width:layout.width,height:layout.height,horizontalOrigin:HorizontalOrigin.LEFT,verticalOrigin:VerticalOrigin.BOTTOM,heightReference:HeightReference.CLAMP_TO_GROUND,disableDepthTestDistance:Number.POSITIVE_INFINITY,scaleByDistance:distanceScale,pixelOffsetScaleByDistance:distanceScale})}
   entity.billboard!.pixelOffset=new ConstantProperty(cardPixelOffset)
  }else {cardKey='';reportCards.entities.removeById('report-card')}
  viewer.scene.requestRender()
 }
 function cardScale(surface:Cartesian3){const d2=Cartesian3.distanceSquared(viewer.camera.position,surface),t=Math.pow(Math.max(0,Math.min(1,(d2-10000)/(500000**2-10000))),.2);return 1-t*.35}
 function cardPosition(position:Cartesian2){
  const items=featureInfo?[featureInfo]:activeItems,first=items[0];if(!first)return;const p=resourcePoint(first);if(!p)return
  const base=Cartesian3.fromDegrees(...p),surface=Cartesian3.fromDegrees(...p,viewer.scene.globe.getHeight(viewer.scene.globe.ellipsoid.cartesianToCartographic(base))??0),anchor=SceneTransforms.worldToWindowCoordinates(viewer.scene,surface);if(!anchor)return
  const scale=cardScale(surface);return {x:(position.x-anchor.x)/scale-cardPixelOffset.x,y:(position.y-anchor.y)/scale-cardPixelOffset.y+reportCardLayout(items.length).height}
 }
 function scrollCard(position:Cartesian2){const local=cardPosition(position);if(!local||activeItems.length<3)return;const height=reportCardLayout(activeItems.length).height-REPORT_HEADER-16,next=Math.round(Math.max(0,Math.min(1,(local.y-REPORT_HEADER)/height))*(activeItems.length-2));if(next!==cardOffset){cardOffset=next;paintReports()}}

 function handleClick(position:Cartesian2){
  if(props().movingSymbol!==undefined)return false
  const id=String(viewer.scene.pick(position)?.id?.id??'')
  if(!props().drawing&&id.startsWith('symbol-')){const n=Number(id.slice(7));if(Number.isFinite(n)){lastSymbolHit={id:n,point:Cartesian2.clone(position),time:performance.now()};onEdit(n,false);return true}}
  if(props().drawing||props().interaction.mode)return false
  if(id==='report-card'){
   const items=featureInfo?[featureInfo]:activeItems,first=items[0];if(!first)return true
   const local=cardPosition(position);if(!local)return true;const {x,y}=local
   if(x>REPORT_WIDTH-44&&y<REPORT_HEADER){clearFeature();selectedReport.close();paintReports();return true}
   if(x>REPORT_WIDTH-22)return true
   const index=Math.max(0,Math.floor((y-REPORT_HEADER)/REPORT_ROW)),item=items[cardOffset+index];if(item?.meta.url&&y-(REPORT_HEADER+index*REPORT_ROW)>=150){try{const url=new URL(item.meta.url);if(['https:','http:'].includes(url.protocol))window.open(url.href,'_blank','noopener,noreferrer')}catch{}}
   return true
  }
  if(id.startsWith('report:')){clearFeature();cardOffset=0;selectedReport.toggle(id.slice(7).split(',').map(Number));paintReports();return true}return false
 }
 function openFeature(entity:Entity,name:string,point:Coordinate,content:string){const same=featureEntity?.id===entity.id;clearFeature();selectedReport.close();if(same){paintReports();return};featureEntity=entity;featureCollection=entity.entityCollection;restoreFeature=highlightPopupFeature(entity);featureInfo={id:-1,name,content,importer:'数据图层',resource_type:'point',origin:'layer',category:'damage',location:{longitude:point[0],latitude:point[1],name:'要素位置',precision:'数据坐标'},meta:{},discovered_at:'',imported_at:''};paintReports()}

 function paint(){
  const p=props();if(!drag)viewer.scene.screenSpaceCameraController.enableInputs=p.movingSymbol===undefined&&p.sketch?.kind!=='freehand';if(p.movingSymbol===undefined)movingTarget=undefined;if(p.interaction.mode!==lastMode||p.interaction.symbol!==lastSymbol){pending=[];lastMode=p.interaction.mode;lastSymbol=p.interaction.symbol;if(lastMode==='ruler'){origin=viewer.camera.pickEllipsoid(new Cartesian2(viewer.canvas.clientWidth/2,viewer.canvas.clientHeight/2),viewer.scene.globe.ellipsoid);if(!origin)origin=Cartesian3.fromDegrees(114.3,30.58)}}
  data.entities.removeAll()
  if(p.measurement){const m=p.measurement,positions=m.coordinates.map(c=>Cartesian3.fromDegrees(...c,10));data.entities.add({id:'tool-measure',polyline:{positions:m.kind==='area'?[...positions,positions[0]!]:positions,width:3,material:Color.ORANGE},polygon:m.kind==='area'?{hierarchy:new PolygonHierarchy(positions),material:Color.ORANGE.withAlpha(.15)}:undefined});data.entities.add({id:'tool-measure-label',position:positions.at(-1),label:{text:formatMeasure(m.value,p.interaction.unit,m.kind==='area'),font:'14px sans-serif',showBackground:true,disableDepthTestDistance:Infinity}})}
  for(const s of p.symbols){
   const moving=p.movingSymbol===s.id,coords=()=>symbolCoordinates(s,moving?movingTarget:undefined),positions=()=>coords().map(c=>Cartesian3.fromDegrees(...c,3)),color=Color.fromCssColorString(symbolColors[s.kind]),scale=s.scale??1,id='symbol-'+s.id
   if(s.coordinates.length>1)data.entities.add({id,polyline:{positions:moving?new CallbackProperty(positions,false):positions(),width:12*scale,material:new PolylineArrowMaterialProperty(color),clampToGround:!moving},name:symbolLabels[s.kind]})
   else data.entities.add({id,position:moving?new CallbackPositionProperty(()=>positions()[0]!,false):positions()[0],billboard:{image:symbolMarker(s.kind),width:32*scale,height:32*scale,rotation:-(s.rotation??0)*Math.PI/180,heightReference:moving?HeightReference.NONE:HeightReference.CLAMP_TO_GROUND,disableDepthTestDistance:Infinity},name:symbolLabels[s.kind]})
  }
  for(const m of p.models)if(m.model_url&&m.longitude!==undefined&&m.latitude!==undefined)data.entities.add({id:'external-model-'+m.id,position:Cartesian3.fromDegrees(m.longitude,m.latitude,m.height??0),model:{uri:m.model_url,minimumPixelSize:35,maximumScale:300,heightReference:HeightReference.CLAMP_TO_GROUND},name:m.name})
  for(let i=0;i<pending.length;i++)data.entities.add({id:'tool-pending-'+i,position:Cartesian3.fromDegrees(...pending[i]!,10),point:{pixelSize:9,color:Color.ORANGE,disableDepthTestDistance:Infinity}})
  if(p.interaction.mode!=='ruler')feedback.hidden=true;rulerPaint();paintReports();viewer.scene.requestRender()
 }
 function tap(point:Coordinate){if(props().movingSymbol!==undefined){onMove(props().movingSymbol!,point);movingTarget=undefined;return true};const mode=props().interaction.mode
  if(mode==='ruler')return true
  if(mode!=='distance'&&mode!=='symbol')return false
  pending.push(point)
  if(mode==='distance'&&pending.length===2){onDistance([...pending]);pending=[]}
  if(mode==='symbol'&&pending.length===2){onSymbol(props().interaction.symbol,[...pending]);pending=[]}
  paint();return true
 }
 handler.setInputAction((event:{position:Cartesian2})=>{
  if(String(viewer.scene.pick(event.position)?.id?.id??'')==='report-card'){const local=cardPosition(event.position);if(local&&activeItems.length>2&&local.x>REPORT_WIDTH-22&&local.y>REPORT_HEADER){cardDragging=true;viewer.scene.screenSpaceCameraController.enableInputs=false;scrollCard(event.position)};return}
  if(props().interaction.mode!=='ruler'||!origin)return
  const center=SceneTransforms.worldToWindowCoordinates(viewer.scene,origin),id=String(viewer.scene.pick(event.position)?.id?.id??'')
  if(id==='ruler-rotate')return
  if(!center||Cartesian2.distance(center,event.position)>13)return
  const ground=groundAt(event.position);if(!ground)return
  drag={origin:Cartesian3.clone(origin),ground};viewer.scene.screenSpaceCameraController.enableInputs=false;clearTimeout(feedbackTimer);feedback.hidden=false;feedback.textContent='正在拖动尺子原点'
 },ScreenSpaceEventType.LEFT_DOWN)
 handler.setInputAction((event:{endPosition:Cartesian2})=>{lastPointer=event.endPosition;const overCard=String(viewer.scene.pick(lastPointer)?.id?.id??'')==='report-card';viewer.scene.screenSpaceCameraController.enableZoom=!overCard
  if(cardDragging){scrollCard(event.endPosition);return}
  if(props().movingSymbol!==undefined)symbolMoveQueue.push(Cartesian2.clone(event.endPosition))
  if(!drag)return;const point=groundAt(event.endPosition);if(!point)return;origin=Cartesian3.add(drag.origin,Cartesian3.subtract(point,drag.ground,new Cartesian3()),new Cartesian3());rulerPaint();viewer.scene.requestRender()
 },ScreenSpaceEventType.MOUSE_MOVE)
 handler.setInputAction(()=>{if(drag){feedback.textContent='已移动测量尺原点';feedbackTimer=setTimeout(()=>feedback.hidden=true,2500)}drag=undefined;cardDragging=false;viewer.scene.screenSpaceCameraController.enableInputs=props().movingSymbol===undefined&&props().sketch?.kind!=='freehand'},ScreenSpaceEventType.LEFT_UP)
 handler.setInputAction((event:{position:Cartesian2})=>{if(props().interaction.mode==='ruler'&&String(viewer.scene.pick(event.position)?.id?.id??'')==='ruler-rotate'){rulerRotation+=Math.PI/12;rulerPaint();viewer.scene.requestRender()}},ScreenSpaceEventType.LEFT_CLICK)
 handler.setInputAction((event:{position:Cartesian2})=>{const id=String(viewer.scene.pick(event.position)?.id?.id??'');const recent=lastSymbolHit&&performance.now()-lastSymbolHit.time<750&&Cartesian2.distance(lastSymbolHit.point,event.position)<12?lastSymbolHit.id:undefined;const selected=id.startsWith('symbol-')?Number(id.slice(7)):recent;if(!props().drawing&&selected!==undefined)onEdit(selected,true)},ScreenSpaceEventType.LEFT_DOUBLE_CLICK)
 handler.setInputAction((delta:number)=>{if(String(viewer.scene.pick(lastPointer)?.id?.id??'')!=='report-card'||activeItems.length<=2)return;cardOffset=Math.max(0,Math.min(Math.max(0,activeItems.length-2),cardOffset+(delta<0?1:-1)));paintReports()},ScreenSpaceEventType.WHEEL)
 function finishSymbol(){pending=[];paint();return false}
 return {paint,refreshPopup:paintReports,tap,handleClick,openFeature,finishSymbol,get pendingCount(){return pending.length},destroy:()=>{clearFeature();viewer.scene.screenSpaceCameraController.enableInputs=true;viewer.scene.screenSpaceCameraController.enableZoom=true;symbolMoveQueue.cancel();clearTimeout(feedbackTimer);feedback.remove();viewer.scene.postRender.removeEventListener(paintAxisOverlay);svg.remove();handler.destroy();viewer.camera.moveEnd.removeEventListener(paintReports);void viewer.dataSources.remove(reports,true);void viewer.dataSources.remove(reportCards,true);void viewer.dataSources.remove(data,true);void viewer.dataSources.remove(ruler,true)}}
}
