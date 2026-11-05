import type { ObjectDirective } from 'vue'
const cleanup = new WeakMap<HTMLElement, () => void>()

/** Align each glass window onto the shared network texture. */
export const panField: ObjectDirective<HTMLElement> = {
  mounted(element) {
    const align = () => {
      const rect = element.getBoundingClientRect()
      element.style.setProperty('--surface-x', `${rect.left}px`)
      element.style.setProperty('--surface-y', `${rect.top}px`)
    }
    const observer = new ResizeObserver(align)
    observer.observe(element)
    window.addEventListener('resize', align)
    window.addEventListener('scroll', align, true)
    align()
    cleanup.set(element, () => { observer.disconnect(); window.removeEventListener('resize', align); window.removeEventListener('scroll', align, true) })
  },
  unmounted(element) { cleanup.get(element)?.(); cleanup.delete(element) },
}
