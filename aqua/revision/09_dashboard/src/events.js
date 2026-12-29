function focusStation(id) {
  $$('[data-hover]').forEach((el) => el.classList.toggle('lit', el.dataset.hover === id))
}
function focusSlice(id) {
  const box = $('.donut-body')
  if (!box) return
  const target = $('.donut-key [data-ring="' + id + '"]')
  box.classList.toggle('focus', !!target)
  $$('[data-ring]', box).forEach((b) => b.classList.toggle('lit', b.dataset.ring === id))
  $('#ring-label').innerHTML =
    `<span>${target?.dataset.name ?? '전체 지점'}</span><strong>${target?.dataset.n ?? 3}<small>곳</small></strong>`
}
function highlight(e, active) {
  const m = e.target.closest('[data-hover]'),
    s = e.target.closest('[data-ring]')
  if (m) focusStation(active ? m.dataset.hover : null)
  if (s) focusSlice(active ? s.dataset.ring : null)
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act]')
  if (!b || b.disabled) return
  const a = b.dataset.act,
    v = b.dataset.v
  if (!Object.hasOwn(A, a)) throw Error('알 수 없는 동작 ' + a)
  if (S.nav && ['find', 'guide'].includes(a)) {
    S.nav = false
    paint()
  }
  A[a](v, b)
})
document.addEventListener('change', (e) => {
  const k = e.target.id
  if (
    ['filter', 'sort', 'rowsMode', 'chart', 'historyKind', 'historySite', 'historyPeriod'].includes(k)
  ) {
    S[k] = e.target.value
    if (['filter', 'sort'].includes(k)) refreshTable()
    else if (k === 'rowsMode') $('#trend-table').innerHTML = trendTable()
    else paint()
    $('#' + k)?.focus({ preventScroll: true })
  }
})
for (const ev of ['mouseover', 'focusin']) document.addEventListener(ev, (e) => highlight(e, true))
for (const ev of ['mouseout', 'focusout']) document.addEventListener(ev, (e) => highlight(e, false))
document.addEventListener('keydown', (e) => {
  if (e.isComposing) return
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (S.nav) {
      S.nav = false
      paint()
    }
    find()
    return
  }
  if (e.key === 'Escape' && S.nav && !layer.open) {
    S.nav = false
    paint()
    $('.mobile-bar [data-act="menu"]')?.focus()
  }
  if (S.nav && e.key === 'Tab') {
    const list = $$('.rail button').filter((b) => b.offsetParent !== null)
    if (e.shiftKey && document.activeElement === list[0]) {
      e.preventDefault()
      list.at(-1).focus()
    } else if (!e.shiftKey && document.activeElement === list.at(-1)) {
      e.preventDefault()
      list[0].focus()
    }
  }
})
window.addEventListener('hashchange', () => {
  if (location.hash === '#main') return
  dismiss()
  route()
  paint()
})
window.addEventListener('storage', (e) => {
  if (e.key === 'aqua-i-review-history' && S.page === 'history' && !layer.open) paint()
})
window.matchMedia('(max-width:970px)').addEventListener('change', () => {
  if (S.nav) {
    S.nav = false
    paint()
  }
})
route()
paint()
