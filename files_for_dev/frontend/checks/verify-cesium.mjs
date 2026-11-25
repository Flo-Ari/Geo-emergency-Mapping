import { readFileSync, readdirSync } from 'node:fs'
import assert from 'node:assert/strict'
const png = readFileSync(new URL('../../../frontend/dist/cesium/Assets/Images/ion-credit.png',import.meta.url))
assert.equal(png.subarray(1, 4).toString(), 'PNG', 'Cesium credit image is missing')
assert(readdirSync(new URL('../../../frontend/dist/cesium/Workers',import.meta.url)).some(name => name.endsWith('.js')), 'Cesium workers are missing')
assert(readdirSync(new URL('../../../frontend/dist/cesium/ThirdParty',import.meta.url)).length > 0, 'Cesium third-party assets are missing')
assert(readFileSync(new URL('../../../frontend/dist/cesium/Widgets/widgets.css',import.meta.url), 'utf8').includes('cesium'), 'Cesium widget CSS is missing')
console.log('Cesium production assets verified')
