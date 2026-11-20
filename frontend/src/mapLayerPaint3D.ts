import {PolylineArrowMaterialProperty,BillboardGraphics,Cartesian2,Cartesian3,Color,ColorMaterialProperty,ConstantProperty,GeoJsonDataSource,HeightReference,PolylineDashMaterialProperty,PolygonHierarchy,SceneTransforms,type Viewer} from 'cesium'
import type {VectorLayer} from './types/spatial'
import {layerStyle,styledGeometry,pointIconUrl,labelBillboard,type LayerStyle} from './layerStyle'
const color=(value:string,alpha:number)=>Color.fromCssColorString(value).withAlpha(Math.max(0,Math.min(1,alpha)))
function material(style:LayerStyle){if(style.arrow)return new PolylineArrowMaterialProperty(color(style.stroke,style.strokeOpacity));return style.dash==='solid'?new ColorMaterialProperty(color(style.stroke,style.strokeOpacity)):new PolylineDashMaterialProperty({color:color(style.stroke,style.strokeOpacity),dashLength:style.dash==='dotted'?5:16})}
export async function paintVector3D(viewer:Viewer,layer:VectorLayer,rank=0){
 const style=layerStyle(layer.style),collection={...layer.collection,features:layer.collection.features.map(f=>({...f,id:String(f.id),geometry:styledGeometry(f.geometry,style),properties:{...f.properties,__geoinfo_feature_id:f.id}}))};
 const source=await GeoJsonDataSource.load(collection,{clampToGround:true,stroke:color(style.stroke,style.strokeOpacity),strokeWidth:style.strokeWidth,fill:color(style.fill,style.fillOpacity)})
 for(const entity of [...source.entities.values]){
  if(entity.polyline){entity.polyline.zIndex=new ConstantProperty(rank);entity.polyline.width=new ConstantProperty(style.strokeWidth);entity.polyline.material=material(style)}
  if(entity.polygon){entity.polygon.zIndex=new ConstantProperty(rank);entity.polygon.material=new ColorMaterialProperty(color(style.fill,style.fillOpacity));entity.polygon.outline=new ConstantProperty(false);const f=collection.features.find(f=>String(f.id)===entity.id);const rings=f?.geometry.type==='Polygon'?f.geometry.coordinates:f?.geometry.type==='MultiPolygon'?f.geometry.coordinates.flat():[];for(const ring of rings)source.entities.add({polyline:{positions:Cartesian3.fromDegreesArray(ring.flatMap(p=>[p[0]!,p[1]!])),width:Math.max(1,style.strokeWidth),show:style.strokeWidth>0,clampToGround:true,zIndex:rank,material:material(style)}})}
  if(entity.billboard||entity.point){
   entity.point=undefined
   if(layer.geometry_type==='Text'){
    const l=style.label,angle=l.direction*Math.PI/180,dx=l.offsetX*Math.cos(angle)-l.offsetY*Math.sin(angle),dy=l.offsetX*Math.sin(angle)+l.offsetY*Math.cos(angle);
    entity.billboard=undefined;entity.billboard=new BillboardGraphics({image:labelBillboard(entity.name??String(entity.properties?.name?.getValue()??''),style),width:l.width+40,height:l.height+40,pixelOffset:new Cartesian2(dx,dy),eyeOffset:new Cartesian3(0,0,-rank*.001),heightReference:HeightReference.CLAMP_TO_GROUND,disableDepthTestDistance:Number.POSITIVE_INFINITY});
    const anchor=entity.position?.getValue(viewer.clock.currentTime),screen=anchor?SceneTransforms.worldToWindowCoordinates(viewer.scene,anchor):undefined;
    if(anchor&&screen&&l.arrowVisible){const ground=(x:number,y:number)=>{const ray=viewer.camera.getPickRay(new Cartesian2(screen.x+x,screen.y+y));return ray?viewer.scene.globe.pick(ray,viewer.scene)??viewer.camera.pickEllipsoid(new Cartesian2(screen.x+x,screen.y+y)):undefined},end=ground(dx,dy);if(end){if(l.arrow==='triangle'){const a=ground(dx-6,dy),b=ground(dx+6,dy);if(a&&b)source.entities.add({polygon:{hierarchy:new PolygonHierarchy([anchor,a,b]),material:color(style.stroke,style.strokeOpacity),heightReference:HeightReference.CLAMP_TO_GROUND}})}else{const corner=l.arrow==='connector'?ground(0,dy):undefined;source.entities.add({polyline:{positions:corner?[anchor,corner,end]:[anchor,end],width:Math.max(1,style.strokeWidth),clampToGround:true,material:color(style.stroke,style.strokeOpacity)}})}}}
   }else{
    entity.billboard=new BillboardGraphics({image:pointIconUrl(style),width:style.iconSize,height:style.iconSize,color:Color.WHITE.withAlpha(style.iconOpacity),eyeOffset:new Cartesian3(0,0,-rank*.001),heightReference:HeightReference.CLAMP_TO_GROUND})
   }
  }
 }
 return source
}
