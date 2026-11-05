import { createApp } from 'vue'
import 'leaflet/dist/leaflet.css'
import 'element-plus/es/components/dialog/style/css'
import './style.css'
import App from './App.vue'
import { installSmoothScrolling } from './directives/smoothWheel'
import './flow-glass.css'
installSmoothScrolling(document)
createApp(App).mount('#app')
