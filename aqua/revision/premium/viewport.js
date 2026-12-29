// Express offsets in map-height units, so the large and compact maps share a centre.
const defaultCamera = () => ({ zoom: 1, x: 0, y: 0 })
let camera = defaultCamera()
let cancelDrag = null

function mountViewport(el, read, apply) {
  // Inline the small list of layer references. An outer <use> shadow tree misses
  // ancestor theme selectors in Chromium. The SVG paths themselves stay shared.
  $('.basemap', el).replaceChildren(
    ...Array.from($('#map-layer').children, (item) => item.cloneNode(true)),
  )
  const height = () => Math.max(el.clientHeight, el.clientWidth / 2.49)
  const remember = () => {
    const { zoom, x, y } = read()
    camera = { zoom, x: x / height(), y: y / height() }
    el.classList.toggle('zoomed', zoom > 1)
  }
  el.restoreView = () => {
    apply({ zoom: camera.zoom, x: camera.x * height(), y: camera.y * height() })
    el.classList.toggle('zoomed', camera.zoom > 1)
  }
  el.restoreView()
  const adjust = el.adjust
  el.adjust = (steps) => {
    adjust(steps)
    remember()
  }
  let drag
  const finish = (undo) => {
    if (!drag) return
    const { pointerId, start } = drag
    drag = null
    cancelDrag = null
    if (undo) apply(start)
    remember()
    el.classList.remove('panning')
    if (el.hasPointerCapture(pointerId)) el.releasePointerCapture(pointerId)
  }
  el.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary || e.button !== 0 || e.target.closest('button,a')) return
    cancelDrag?.()
    drag = { start: read(), px: e.clientX, py: e.clientY, pointerId: e.pointerId }
    cancelDrag = () => finish(true)
    el.setPointerCapture(e.pointerId)
    el.classList.add('panning')
  })
  el.addEventListener('pointermove', (e) => {
    if (drag?.pointerId !== e.pointerId) return
    const { start, px, py } = drag
    apply({ zoom: start.zoom, x: start.x + e.clientX - px, y: start.y + e.clientY - py })
  })
  for (const evt of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    el.addEventListener(evt, (e) => {
      if (drag?.pointerId === e.pointerId) finish(evt !== 'pointerup')
    })
  }
  // The inherited key handler updates coordinates before this microtask.
  el.addEventListener('keydown', (e) => {
    if (e.key.startsWith('Arrow')) queueMicrotask(remember)
  })
}

window.addEventListener('blur', () => cancelDrag?.())
window.addEventListener(
  'keydown',
  (e) => {
    if (cancelDrag && e.key === 'Escape') {
      e.preventDefault()
      e.stopImmediatePropagation()
      cancelDrag()
    }
  },
  true,
)

const setMapMode = A.mode
A.mode = (value, button) => {
  cancelDrag?.()
  setMapMode(value, button)
  if (layer.open) {
    // Reflect a full-screen choice on the map underneath, without moving focus.
    const panel = $('#main .map-panel')
    if (panel) {
      panel.outerHTML = mapPanel()
      initMap($('#main .map-window'))
      focusBefore = $('#main [data-act="expand"]')
    }
  }
  markResults()
}
layer.addEventListener('close', () => $('#main .map-window')?.restoreView())
