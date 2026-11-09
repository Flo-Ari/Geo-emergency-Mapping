export function locateDevice(geolocation:Pick<Geolocation,'getCurrentPosition'>|undefined):Promise<GeolocationCoordinates>{
 if(!geolocation)return Promise.reject(new Error('浏览器不支持定位'))
 return new Promise((resolve,reject)=>geolocation.getCurrentPosition(position=>resolve(position.coords),error=>reject(new Error(error.code===1?'定位权限未允许，请在浏览器中允许此站点定位':error.code===3?'定位超时，请稍后重试':'暂时无法取得设备位置')),{enableHighAccuracy:true,timeout:15000,maximumAge:60000}))
}
