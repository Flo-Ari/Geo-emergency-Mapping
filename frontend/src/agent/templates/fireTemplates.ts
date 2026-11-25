import type {Coordinate} from '../../mapInteractions'
import {layerStyle,type LayerStyle} from '../../layerStyle'
import {makePrintElement,type PrintElement} from '../../printElements'
import type {FeatureCollection,Geometry} from 'geojson'
export interface TemplateLayer {name:string;kind:'point'|'line'|'text'|'polygon';collection:FeatureCollection;style:LayerStyle}
/** Hand-authored normalized locations from the two supplied references; never inferred fire damage. */
export function fireTemplate(kind:'fire-isolation'|'fire-positions',project:(x:number,y:number)=>Coordinate){
 const layers:TemplateLayer[]=[],elements:PrintElement[]=[]
 function add(name:string,type:TemplateLayer['kind'],shapes:number[][][],style:Partial<LayerStyle>,labels?:string[]){const s=layerStyle(style);layers.push({name,kind:type,style:s,collection:{type:'FeatureCollection',features:shapes.map((points,i)=>{const coords=points.map(p=>project(p[0]!,p[1]!));const geometry:Geometry=type==='point'||type==='text'?{type:'Point',coordinates:coords[0]!}:type==='line'?{type:'LineString',coordinates:coords}:{type:'Polygon',coordinates:[[...coords,coords[0]!]]};return {type:'Feature',geometry,properties:{name:labels?.[i]??name,template:true,__text:type==='text'}}})}})}
 function label(text:string,x:number,y:number,color:string,dx=45,dy=-50){const s=layerStyle({stroke:color});s.label={...s.label,frame:'bubble',width:kind==='fire-positions'?155:180,height:45,fontSize:15,color:'#111111',background:'#ffffff',opacity:.9,offsetX:dx,offsetY:dy,arrow:'line'};add(text,'text',[[[x,y]]],s,[text])}
 if(kind==='fire-isolation'){
  add('隔离带开辟边界','line',[[[.39,.86],[.51,.80],[.62,.67],[.67,.48],[.77,.27],[.87,.25]],[[.47,.91],[.59,.88],[.68,.76],[.72,.58],[.81,.43],[.93,.4]]],{stroke:'#ff2748',strokeWidth:5,dash:'dashed',bezier:true})
  add('开辟中心线','line',[[[.34,.85],[.48,.78],[.59,.64],[.66,.45],[.77,.32],[.94,.3]]],{stroke:'#1cbd30',strokeWidth:4,bezier:true})
  add('人工清理可燃物区域','polygon',[[[.65,.58],[.76,.58],[.72,.72],[.63,.72]],[[.63,.53],[.68,.53],[.66,.58],[.62,.58]]],{stroke:'#e4c200',strokeWidth:3,fill:'#f9ef00',fillOpacity:.55})
  add('大型挖掘机','point',[[[.62,.48]],[[.67,.4]],[[.7,.35]],[[.74,.3]],[[.77,.38]],[[.72,.47]],[[.69,.53]]],{icon:'excavator',iconColor:'#ff3557',iconSize:29})
  add('人工清障人员','point',Array.from({length:8},(_,i)=>[[.65+(i%2)*.045,.6+Math.floor(i/2)*.03]]),{icon:'person',iconColor:'#ef263a',iconSize:25})
  add('应急消防车','point',[[[.5,.88]],[[.55,.8]],[[.61,.69]]],{icon:'vehicle',iconColor:'#e5283b',iconSize:29})
  add('蓄水池','point',[[[.49,.83]],[[.54,.75]],[[.6,.68]],[[.64,.6]]],{icon:'circle',iconColor:'#00b8e7',iconSize:44})
  add('接力输水线路','line',[[[.49,.83],[.54,.75],[.6,.68],[.64,.6]]],{stroke:'#00c8ef',strokeWidth:7})
  add('阻燃剂喷洒方向','line',[[[.48,.89],[.51,.78]],[[.51,.86],[.57,.78]]],{stroke:'#eea21b',strokeWidth:7,arrow:'arrow'})
  label('大型挖掘机',.74,.3,'#ee3a43',-25,-65);label('远程遥控无人挖掘机',.77,.38,'#ee3a43',75,45);label('铺设土工膜',.64,.55,'#ee3a43',-100,-60);label('系留无人机阻燃剂喷洒',.57,.71,'#ee3a43',-110,-70);label('添加阻燃剂',.54,.75,'#ee3a43',-75,-45);label('接力送水',.58,.72,'#ee3a43',65,70);label('蓄水池应急补水',.49,.83,'#ee3a43',-65,65);label('消防水炮车喷洒阻燃剂',.53,.87,'#ee3a43',110,60)
  const note=makePrintElement('text');note.text='技战法：双向对进、梯段掘进、集群破障、全域封控。\n隔离带开辟与接力送水部署示意。';note.box={x:.03,y:.12,width:.3,height:.13};note.backgroundOpacity=.95;note.fontSize=20;elements.push(note)
 }else{
  add('智能头盔','point',[[[.51,.46]],[[.7,.48]],[[.8,.43]],[[.63,.59]]],{icon:'helmet',iconColor:'#ef3251',iconSize:32})
  add('固定机位','point',[[[.55,.47]],[[.56,.65]],[[.71,.76]]],{icon:'tripod',iconColor:'#069ee7',iconSize:30})
  add('移动机位','point',[[[.47,.46]],[[.67,.47]],[[.75,.43]],[[.8,.56]]],{icon:'camera',iconColor:'#069ee7',iconSize:30})
  add('无人机位','point',[[[.32,.48]]],{icon:'camera',iconColor:'#069ee7',iconSize:30})
  add('布控球','point',[[[.43,.51]],[[.54,.6]],[[.6,.58]],[[.65,.69]],[[.57,.47]]],{icon:'circle',iconColor:'#ebcb04',iconSize:25})
  add('火线示意','line',[[[.27,.49],[.56,.5],[.91,.52],[.92,.61],[.57,.58],[.28,.59],[.27,.49]]],{stroke:'#f03e4e',strokeWidth:2})
  label('4-智能头盔',.51,.46,'#ef3251',25,-190);label('3-智能头盔',.7,.48,'#ef3251',30,-190);label('2-智能头盔',.8,.43,'#ef3251',85,-40);label('5-智能头盔',.63,.59,'#ef3251',100,65)
  label('23-移动机位',.47,.46,'#078edc',15,-90);label('22-固定机位',.55,.47,'#078edc',50,-120);label('21-移动机位',.67,.47,'#078edc',25,-235);label('20-移动机位',.75,.43,'#078edc',85,-100);label('27-移动机位',.8,.56,'#078edc',100,60);label('24-无人机位',.32,.48,'#078edc',-110,65);label('25-固定长焦机位',.56,.65,'#078edc',-50,125);label('26-固定机位',.71,.76,'#078edc',-20,70)
  label('7-布控球',.43,.51,'#c5a200',-30,60);label('8-布控球',.54,.6,'#c5a200',-90,70);label('9-布控球',.65,.69,'#c5a200',-80,55);label('6-布控球',.57,.47,'#c5a200',80,-40);label('5-布控球',.6,.58,'#c5a200',120,10)
  const table=makePrintElement('table');table.box={x:.48,y:.79,width:.29,height:.105};table.fontSize=17;table.cells=[['机位类型','数量'],['固定机位','3'],['移动机位','4'],['无人机位','1'],['布控球','5'],['智能头盔','4']];table.backgroundOpacity=.95;elements.push(table)
 }
 const border=makePrintElement('box');border.box={x:.018,y:.0813,width:.964,height:.821};border.borderWidth=4;border.backgroundOpacity=0;elements.push(border)
 const footer=makePrintElement('text');footer.box={x:.03,y:.935,width:.94,height:.04};footer.text='模板示意 · 按参考图相对位置复现，不代表真实火情';footer.fontSize=20;elements.push(footer)
 return {layers,elements,title:kind==='fire-isolation'?'森林火灾隔离带开辟处置示意图':'森林火灾扑救演习机位分布示意图'}
}
