import { createApp } from 'vue'
import 'maplibre-gl/dist/maplibre-gl.css'
import 'element-plus/es/components/dialog/style/css'
import './style.css'
import './button-material.css'
import App from './App.vue'
import AppSelect from './components/AppSelect.vue'
import { installSmoothScrolling } from './directives/smoothWheel'
import './accent-button.css'
installSmoothScrolling(document)
createApp(App).component('AppSelect',AppSelect).mount('#app')

// Keep browser editing in insertion mode; Insert is not a platform shortcut.
document.addEventListener('keydown', event => {
  if (event.key === 'Insert' && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey && event.target instanceof HTMLElement && event.target.closest('input,textarea,[contenteditable="true"]')) event.preventDefault()
}, true)

// Clear click feedback on every action. Map tools use application state exclusively.
document.addEventListener('click',event=>{const target=(event.target as HTMLElement)?.closest<HTMLButtonElement>('button.accent-button');document.querySelectorAll('[data-accent-activated]').forEach(e=>e.removeAttribute('data-accent-activated'));if(!target||target.disabled||target.closest('.map-toolrail,.map-tools-popover'))return;target.setAttribute('data-accent-activated','true')})
