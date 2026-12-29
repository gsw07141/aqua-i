// Persist only display settings. Inspection notes stay in the existing journal.
const parseRoute = route
const renderPage = paint
const defaults = { filter: 'all', sort: 'priority', map: 'action', rankBy: 'manual' }
const choices = {
  filter: filterSet.map(([value]) => value),
  sort: ['priority', 'count', 'age', 'site', 'score'],
  map: mapModes.map(([value]) => value),
  rankBy: ['manual', 'rule'],
}
let resume = null
history.scrollRestoration = 'manual'

function urlForView() {
  const params = new URLSearchParams({ week: S.day, site: S.site })
  if (S.page === 'overview') {
    for (const [key, initial] of Object.entries(defaults)) {
      if (initial !== S[key]) params.set(key, S[key])
    }
  }
  return '#' + S.page + '?' + params
}

function saveView() {
  const source = layer.open ? focusBefore : document.activeElement
  const item = source?.closest('[data-hover]')
  const anchor =
    item &&
    (item.closest('.records') ? 'records' : item.closest('.prio-list') ? 'prio-list' : 'markers')
  const view = { y: scrollY, camera, anchor, site: item?.dataset.hover }
  history.replaceState(view, '', urlForView())
}

route = function () {
  parseRoute()
  const params = new URLSearchParams(location.hash.split('?')[1])
  for (const [key, values] of Object.entries(choices)) {
    const value = params.get(key)
    S[key] = values.includes(value) ? value : defaults[key]
  }
  resume = history.state
  camera = resume?.camera || defaultCamera()
}

go = function (page, attrs = {}, push = true) {
  saveView()
  cancelDrag?.()
  dismiss()
  Object.assign(S, { nav: false, page }, attrs)
  const next = urlForView()
  if (next !== location.hash) history[push ? 'pushState' : 'replaceState'](null, '', next)
  paint()
  $('#main').focus({ preventScroll: true })
  scrollTo({ top: 0, behavior: 'instant' })
}

paint = function () {
  renderPage()
  if (S.page === 'overview') markResults()
  for (const item of $$('main,.dock,.mobile-bar')) item.inert = S.nav
  if (!resume) return
  const state = resume
  resume = null
  if (['prio-list', 'records', 'markers'].includes(state.anchor) && sites.includes(state.site)) {
    const cell = $(`.${state.anchor} [data-hover="${state.site}"]`)
    const target = cell?.matches('button') ? cell : cell?.querySelector('button')
    target?.focus({ preventScroll: true })
  }
  scrollTo({ top: state.y || 0, behavior: 'instant' })
}
window.addEventListener('pagehide', () => {
  if (location.hash !== '#main') saveView()
})

// Keep a stable focus target when opening a utility closes the mobile menu.
for (const action of ['find', 'guide']) {
  const open = A[action]
  A[action] = () => {
    open()
    if (!focusBefore?.isConnected || focusBefore === document.body) {
      focusBefore = matchMedia('(max-width:970px)').matches
        ? $('.mobile-bar [data-act=menu]')
        : $('.rail [data-act="' + action + '"]')
    }
  }
}

const useScenario = A.scenario
A.scenario = (value) => {
  useScenario(value)
  focusBefore = $('.examples-btn')
}
const toggleMenu = A.menu
A.menu = () => {
  toggleMenu()
  if (!S.nav) $('.mobile-bar [data-act=menu]').focus()
}
const chooseDate = A.date
A.date = (value) => {
  chooseDate(value)
  $('#week')?.focus({ preventScroll: true })
}
const chooseWeek = A.step
A.step = (value) => {
  chooseWeek(value)
  const btn = $(`[data-act="step"][data-v="${value}"]`)
  ;(btn?.disabled ? $('#week') : btn)?.focus({ preventScroll: true })
}

// The base dialog and segmented controls are replaced when switching tabs.
// Move keyboard focus to the new node and slide the selected background across.
for (const action of ['rankMode', 'mode', 'detailTab', 'detailStep', 'xai']) {
  const run = A[action]
  A[action] = (value, button) => {
    if (!button) return run(value)
    const inDialog = layer.contains(button)
    const previous = button
      .closest('.segment')
      ?.querySelector('[aria-pressed=true]')
      ?.getBoundingClientRect()
    run(value, button)
    if (action === 'mode') saveView()
    const current = $(`[data-act="${action}"][data-v="${value}"]`, inDialog ? layer : $('#main'))
    if (!current) return
    if (inDialog) {
      const target = current.disabled ? $('.close', layer) : current
      target.focus({ preventScroll: true })
      const rect = target.getBoundingClientRect()
      if (
        rect.bottom > layer.getBoundingClientRect().bottom ||
        rect.top < $('.modal-head', layer).getBoundingClientRect().bottom
      )
        target.scrollIntoView({ block: 'center', behavior: 'instant' })
    }
    if (!previous || reduced.matches || !current.closest('.segment')) return
    const box = current.getBoundingClientRect()
    if (Math.abs(previous.left - box.left) < 1 || Math.abs(previous.top - box.top) > 6) return
    current.animate(
      [
        {
          transform: `translateX(${previous.left - box.left}px) scaleX(${previous.width / box.width})`,
        },
        { transform: 'translateX(0) scaleX(1)' },
      ],
      { duration: 210, easing: 'cubic-bezier(.23,.75,.3,1)', pseudoElement: '::before' },
    )
  }
}

document.addEventListener('keydown', (e) => {
  const b = e.target.closest('.segment button')
  if (
    !b ||
    !['mode', 'detailTab', 'rankMode', 'xai'].includes(b.dataset.act) ||
    !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)
  )
    return
  e.preventDefault()
  const buttons = $$('button:not(:disabled)', b.parentNode)
  const index = buttons.indexOf(b) + (e.key === 'ArrowRight' ? 1 : -1)
  buttons[
    e.key === 'Home'
      ? 0
      : e.key === 'End'
        ? buttons.length - 1
        : (buttons.length + index) % buttons.length
  ].click()
})

function contours() {
  const strokes = Array.from(
    { length: 35 },
    (_, i) =>
      `<path d="M-80 ${325 + i * 16} C 258 ${26 + i * 26}, 348 ${459 + i * 5}, 669 ${104 + i * 25} S 1185 ${-112 + i * 26}, 1530 ${-285 + i * 29}"/>`,
  )
  return `<svg class="contours" viewBox="0 0 1440 940" preserveAspectRatio="none" aria-hidden="true">
    <g fill="none" stroke="currentColor" stroke-width="1.15">${strokes.join('')}</g></svg>`
}

$('#app').insertAdjacentHTML(
  'beforebegin',
  contours() + '<div id="announcement" class="sr-only" role="status" aria-live="polite"></div>',
)
