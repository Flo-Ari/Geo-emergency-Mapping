import {Popup,type Map} from 'maplibre-gl'
import type {Coordinate} from './mapInteractions'

/** A single popup owner, shared by data features, live reports and news. */
export class MapLibrePopup {
 private popup?:Popup
 private state?:(open:boolean)=>void
 key?:string
 constructor(private map:Map,private panelOpen:()=>boolean){}
 close(){const popup=this.popup;if(popup)popup.remove()}
 show(key:string,point:Coordinate,content:HTMLElement,state:(open:boolean)=>void,toggle=false){
  if(this.key===key&&this.popup?.isOpen()){if(toggle)this.close();else this.popup.setLngLat(point);return}
  this.close();this.key=key;this.state=state
  const popup=new Popup({closeOnClick:false,closeButton:true,maxWidth:'460px',offset:18,anchor:'bottom-left',className:'feature-popup',focusAfterOpen:false}).setLngLat(point).setDOMContent(content)
  this.popup=popup
  popup.on('close',()=>{if(this.popup!==popup)return;this.popup=undefined;this.key=undefined;const callback=this.state;this.state=undefined;callback?.(false)})
  popup.addTo(this.map);state(true)
  // Keep the geographic anchor while avoiding the agent panel and top navigation.
  requestAnimationFrame(()=>{if(this.popup!==popup)return;const r=popup.getElement().getBoundingClientRect(),m=this.map.getContainer().getBoundingClientRect(),left=this.panelOpen()?Math.min(m.width*.5,(parseFloat(getComputedStyle(this.map.getContainer()).getPropertyValue('--panel-width'))||402)+44):12,right=m.width-72,top=64,bottom=m.height-42;
   let dx=r.left-m.left<left?r.left-m.left-left:r.right-m.left>right?r.right-m.left-right:0,dy=r.top-m.top<top?r.top-m.top-top:r.bottom-m.top>bottom?r.bottom-m.top-bottom:0
   if(dx||dy)this.map.panBy([dx,dy],{duration:0})
  })
 }
}
