import {readFile,readdir} from 'node:fs/promises'
const worker=await readFile(new URL('../../../frontend/dist/maplibre/worker.js',import.meta.url),'utf8')
if(!worker.includes('MapLibre GL JS')||worker.length<100000)throw new Error('MapLibre worker is missing or incomplete')
const assets=new URL('../../../frontend/dist/assets/',import.meta.url)
const views=(await readdir(assets)).filter(name=>name.startsWith('MapView-')&&name.endsWith('.js'))
if(!views.length||!(await Promise.all(views.map(name=>readFile(new URL(name,assets),'utf8')))).some(text=>text.includes('/maplibre/worker.js')))throw new Error('MapLibre worker URL is not configured in the production map component')
console.log('MapLibre production worker verified')
