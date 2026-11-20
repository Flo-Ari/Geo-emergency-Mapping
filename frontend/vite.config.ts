import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { viteStaticCopy } from 'vite-plugin-static-copy'
export default defineConfig({
  plugins: [vue(), viteStaticCopy({ targets: [...['Workers', 'ThirdParty', 'Assets', 'Widgets'].map(folder => ({ src: `node_modules/cesium/Build/Cesium/${folder}`, dest: 'cesium', rename: { stripBase: 4 } })),{src:'node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs',dest:'maplibre',rename:{stripBase:true,name:'worker.js'}}] })],
  define: { CESIUM_BASE_URL: JSON.stringify('/cesium/') },
  server: { proxy: { '/api': 'http://api:8000' } },
})
