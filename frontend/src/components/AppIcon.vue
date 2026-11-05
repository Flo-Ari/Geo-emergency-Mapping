<script setup lang="ts">
export type IconName = 'fullscreen' | 'fullscreen-exit' | 'eye-off' | 'terrain' | 'building' | 'model' | 'attachment' | 'user' | 'logout' | 'settings' | 'more' | 'poi' | 'agent' | 'folder' | 'map' | 'layers' | 'polygon' | 'search' | 'arrow' | 'chevron' | 'close' | 'locate' | 'plus' | 'minus' | 'reset' | 'download' | 'upload' | 'table' | 'chart' | 'info' | 'check' | 'pin'
defineProps<{ name: IconName; size?: number }>()
const paths: Record<IconName, string> = {
  fullscreen: 'M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5',
  'fullscreen-exit': 'M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5',
  'eye-off': 'm3 3 18 18M9 5a12 12 0 0 1 13 7 19 19 0 0 1-4 5M6 6a19 19 0 0 0-4 6c4 7 11 9 17 5M10 10a3 3 0 0 0 4 4',
  terrain: 'm2 20 7-14 4 7 3-5 6 12H2ZM7 10l2 2 2-2M14 11l2 2 2-2',
  building: 'M4 22V4h10v18M14 10h6v12H2m6-15h2m-2 4h2m-2 4h2m6-1h1m-1 4h1',
  model: 'm12 2 9 5v10l-9 5-9-5V7l9-5ZM3 7l9 5 9-5M12 12v10',
  attachment: 'm8 13 6-6a3 3 0 0 1 4 4l-8 8a5 5 0 0 1-7-7l9-9',
  user: 'M17 7a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM3 22v-2a9 9 0 0 1 18 0v2H3Z',
  logout: 'M9 4H4v16h5M13 8l4 4-4 4M8 12h13',
  settings: 'M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8ZM9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1 1-3Z',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  poi: 'M12 2a8 8 0 0 0-8 8c0 5 5 7 6 10l2 2 2-2c1-3 6-5 6-10a8 8 0 0 0-8-8Zm0 5a3 3 0 1 1 0 6 3 3 0 0 1 0-6Z',
  agent: 'M12 2v3M7 5h10a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3ZM1 10v5m22-5v5M8 10h.01M16 10h.01M8 15h8m-4-5v2',
  folder: 'M3 7V5a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v1M3 7h18l-2 12H3V7Z',
  map: 'm3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Zm6-3v15m6-12v15',
  layers: 'm12 3 10 6-10 6L2 9l10-6ZM2 13l10 6 10-6M2 17l10 6 10-6',
  polygon: 'm5 4 14 2 2 12-12 3-6-9 2-8ZM5 4h.01M19 6h.01M21 18h.01M9 21h.01M3 12h.01',
  search: 'M20 20l-4.5-4.5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Z',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  chevron: 'm9 5 7 7-7 7',
  close: 'm6 6 12 12M6 18 18 6',
  locate: 'M12 2v3m0 14v3M2 12h3m14 0h3m-3 0a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-4 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  plus: 'M12 5v14M5 12h14',
  minus: 'M5 12h14',
  reset: 'M3 10a9 9 0 1 1 2 8M3 3v7h7',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  upload: 'M12 16V3m-5 5 5-5 5 5M4 16v5h16v-5',
  table: 'M3 4h18v16H3V4Zm0 5h18M3 14h18M9 4v16',
  chart: 'M4 3v18h17M9 16v-5m5 5V6m5 10V9',
  info: 'M12 11v6m0-10h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z',
  check: 'm5 12 4 4L19 6',
  pin: 'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
}
</script>
<template><svg :width="size ?? 18" :height="size ?? 18" viewBox="0 0 24 24" :fill="name === 'poi' ? 'currentColor' : 'none'" fill-rule="evenodd" stroke="currentColor" :stroke-width="name === 'poi' ? 0 : name === 'more' ? 3 : 1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]"/></svg></template>
