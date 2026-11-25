import {it,expect} from 'vitest'
import {Entity,Color,ConstantProperty,ColorMaterialProperty,JulianDate} from 'cesium'
import {highlightPopupFeature} from '../../../frontend/src/popupHighlight'
it('darkens an open feature without changing opacity, and restores exact original style properties',()=>{
 const color=new ConstantProperty(new Color(.5,.7,.9,.45)),material=new ColorMaterialProperty(new Color(.6,.4,.2,.3))
 const entity=new Entity({billboard:{color},point:{color},polygon:{material}}),time=JulianDate.now()
 const restore=highlightPopupFeature(entity)
 expect(entity.billboard!.color!.getValue(time)).toEqual(new Color(.4,.7*.8,.9*.8,.45))
 expect(entity.point!.color!.getValue(time).alpha).toBe(.45)
 expect(entity.polygon!.material!.getValue(time).color).toEqual(new Color(.6*.8,.4*.8,.2*.8,.3))
 restore();expect(entity.billboard!.color).toBe(color);expect(entity.point!.color).toBe(color);expect(entity.polygon!.material).toBe(material)
})
it('restores a billboard that originally used the implicit white tint',()=>{
 const entity=new Entity({billboard:{image:'point.png'}}),original=entity.billboard!.color,restore=highlightPopupFeature(entity)
 expect(entity.billboard!.color!.getValue(JulianDate.now()).red).toBe(.8)
 restore();expect(entity.billboard!.color).toBe(original)
})
