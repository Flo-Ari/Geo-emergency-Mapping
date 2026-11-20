import {Color,ColorMaterialProperty,ConstantProperty,JulianDate,type Entity} from 'cesium'

/** Temporary popup tint; closing restores the exact original graphics properties. */
export function highlightPopupFeature(entity:Entity){
 const restore:(()=>void)[]=[],time=JulianDate.now()
 const darker=(color:Color)=>new Color(color.red*.8,color.green*.8,color.blue*.8,color.alpha)
 for(const graphic of [entity.billboard,entity.point,entity.model]){
  if(!graphic)continue
  const original=graphic.color
  graphic.color=new ConstantProperty(darker(original?.getValue(time)??Color.WHITE))
  restore.push(()=>{graphic.color=original})
 }
 if(entity.label){const graphic=entity.label,original=graphic.fillColor;graphic.fillColor=new ConstantProperty(darker(original?.getValue(time)??Color.WHITE));restore.push(()=>{graphic.fillColor=original})}
 for(const graphic of [entity.polygon,entity.polyline]){
  const original=graphic?.material,color=original?.getValue(time)?.color
  if(graphic&&original&&color instanceof Color){graphic.material=new ColorMaterialProperty(darker(color));restore.push(()=>{graphic.material=original})}
 }
 return ()=>restore.forEach(reset=>reset())
}
