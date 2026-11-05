import { readFileSync, readdirSync } from 'node:fs'
import assert from 'node:assert/strict'
const png = readFileSync('dist/cesium/Assets/Images/ion-credit.png')
assert.equal(png.subarray(1, 4).toString(), 'PNG', 'Cesium credit image is missing')
assert(readdirSync('dist/cesium/Workers').some(name => name.endsWith('.js')), 'Cesium workers are missing')
assert(readdirSync('dist/cesium/ThirdParty').length > 0, 'Cesium third-party assets are missing')
assert(readFileSync('dist/cesium/Widgets/widgets.css', 'utf8').includes('cesium'), 'Cesium widget CSS is missing')
console.log('Cesium production assets verified')
