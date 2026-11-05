export type Basemap = 'standard' | 'satellite'
export interface MapPosition { longitude: number; latitude: number; zoom: number }
export const mapSources = {
  standard: { url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', credit: '© OpenStreetMap contributors', attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' },
  satellite: { url: 'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', credit: 'Esri, Maxar, Earthstar Geographics, and the GIS User Community', attribution: 'Tiles &copy; Esri — Sources: Esri, Maxar, Earthstar Geographics, and the GIS User Community' },
} as const
// Match the 2D ground resolution to Cesium's 60° perspective and 55° pitch.
export function zoomToHeight(zoom: number, latitude = 30.58, viewportSpan = 1920) {
  const metersPerPixel = 40075016.686 * Math.cos(Math.min(85, Math.abs(latitude)) * Math.PI / 180) / (256 * 2 ** zoom)
  return Math.max(150, metersPerPixel * viewportSpan * Math.sin(55 * Math.PI / 180) / (2 * Math.tan(Math.PI / 6)))
}
export function heightToZoom(height: number, latitude = 30.58, viewportSpan = 1920) {
  return Math.max(0, Math.min(19, Math.round(Math.log2(zoomToHeight(0, latitude, viewportSpan) / Math.max(height, 1)))))
}
