const D = JSON.parse(document.querySelector('#snapshot').textContent)
const $ = (sel, el = document) => el.querySelector(sel)
const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel))
const esc = (text) =>
  String(text ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
const num = (x) =>
  x == null ? '확인 불가' : Number(x).toLocaleString('ko-KR', { maximumFractionDigits: 1 })
const dec = (x, k = 3) => (x == null ? '—' : Number(x).toFixed(k))
const per = (x, k = 1) => (x == null ? '—' : dec(x * 100, k) + '%')
const dots = (d) => (d ? d.slice(0, 10).replaceAll('-', '.') : '—')
const md = (d) => dots(d).slice(5)
const icon = (name, size = 19) =>
  `<svg class="ico" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24"><use href="#i-${name}"/></svg>`
const art = (name) => `<svg aria-hidden="true" class="art-${name}"><use href="#${name}"/></svg>`
const act = (action, value = '') => `data-act="${action}" data-v="${esc(value)}"`
const ib = (name, label, action, v = '', attrs = '') =>
  `<button class="ib" ${act(action, v)} title="${esc(label)}" aria-label="${esc(label)}" ${attrs}>${icon(name)}</button>`
const btn = (label, name, action, v = '', css = '', attrs = '') =>
  `<button class="btn ${css}" ${act(action, v)} ${attrs}>${name ? icon(name, 17) : ''}${label}</button>`
const link = (text, url) =>
  `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${text} ${icon('external-link', 14)}</a>`
const selected = (x, v) => (x === v ? ' selected' : '')
const checked = (flag) => (flag ? ' checked' : '')
const empty = (msg) => `<div class="empty">${icon('circle-dashed', 29)}<p>${msg}</p></div>`
const pair = (k, v) => `<div class="pair"><dt>${k}</dt><dd>${v}</dd></div>`
const options = (pairs, v) =>
  pairs.map(([k, l]) => `<option value="${esc(k)}"${selected(k, v)}>${esc(l)}</option>`).join('')
const selectBox = (title, id, pairs, v) =>
  `<label class="select"><select aria-label="${title}" id="${id}">${options(pairs, v)}</select>${icon('chevron-down', 15)}</label>`
const segment = (list, v, action, label) =>
  `<div class="segment" role="group" aria-label="${label}">${list.map(([key, l]) => `<button ${act(action, key)} aria-pressed="${v === key}">${l}</button>`).join('')}</div>`
const mark = (text, color = 'blue') => `<span class="badge ${color}">${text}</span>`
const dot = (color) => `<i class="dot ${color}"></i>`
const stateNames = ['미발령', '관심', '경계']
const stateColors = ['green', 'orange', 'red']
const ranges = ['1천 미만', '1천~1만 미만', '1만 이상']
const rangeLong = ['1,000 미만', '1,000 이상 10,000 미만', '10,000 이상']
const bandColors = ['green', 'blue', 'orange', 'gray']
const tags = { rise: 'red', high: 'orange', watch: 'blue', routine: 'green', gap: 'gray' }
const actionInfo = Object.fromEntries(D.actions.map(([k, ...info]) => [k, info]))
const stageMark = (n) => mark(stateNames[n], stateColors[n])
const statusMark = (r) => mark(actionInfo[r.action][0], tags[r.action])
const sites = D.sites.map((x) => x.site_id)
const weeks = D.weeks
const weekRows = (day) => D.rows.filter((r) => r.issue_at === day)
const keyOf = (r) => r.site_id + r.issue_at
const byKey = Object.fromEntries(D.rows.map((r) => [keyOf(r), r]))
const truth = Object.fromEntries(D.outcomes.map((r) => [keyOf(r), r]))
const siteInfo = (id) => D.sites.find((x) => x.site_id === id)
const defaultDay = '2026-08-03'
const pages = [
  ['overview', '대시보드', '대시보드', 'layout-dashboard', '대청호 수질 대시보드'],
  ['trend', '관측 추이', '관측 추이', 'chart-spline', '지점별 관측 추이'],
  ['validation', '예측 검증', '검증', 'chart-no-axes-combined', '예측 성능 검증'],
  ['write', '점검표 작성', '점검표', 'file-pen-line', '주간 점검표 작성'],
  ['history', '점검 이력', '이력', 'history', '점검 이력'],
]
const temporary = new Map()
let canSave = true
function saved(k, fallback) {
  if (!canSave && temporary.has(k)) return temporary.get(k)
  try {
    const val = localStorage.getItem('aqua-i-review-' + k)
    if (val != null) return JSON.parse(val)
  } catch {
    canSave = false
  }
  return temporary.get(k) ?? fallback
}
function persist(k, v) {
  temporary.set(k, v)
  try {
    localStorage.setItem('aqua-i-review-' + k, JSON.stringify(v))
    return true
  } catch {
    canSave = false
    return false
  }
}
const S = {
  page: 'overview',
  day: defaultDay,
  site: '문의',
  map: 'action',
  filter: 'all',
  sort: 'priority',
  fold: saved('fold', false),
  theme: saved('dark', false),
  nav: false,
  chart: 'cells',
  span: '12',
  modelTab: 'up',
  rankBy: 'manual',
  slots: '1',
  goal: 'up',
  historySite: 'all',
  historyPeriod: 'all',
  historyKind: 'all',
  rowsMode: 'all',
  reviewDay: 'all',
}
const view = () => weekRows(S.day)
const at = (s = S.site, d = S.day) => byKey[s + d]
const current = () => weeks.indexOf(S.day)
const layer = $('#layer')
const A = {}
let toastTimer
let focusBefore
function toast(text) {
  const el = $('#toast')
  el.textContent = text
  el.hidden = false
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    el.hidden = true
  }, 3300)
}
function modal(title, content, cls = '', focusSelector = '.close') {
  if (!layer.open) focusBefore = document.activeElement
  layer.className = cls
  layer.innerHTML = `<div class="modal-head"><h2 id="dialog-title">${title}</h2><button class="ib close" ${act('close')} aria-label="닫기">${icon('x', 21)}</button></div><div class="modal-body">${content}</div>`
  if (!layer.open) layer.showModal()
  const el = $(focusSelector, layer)
  if (el) el.focus({ preventScroll: true })
  layer.scrollTop = 0
}
function dismiss() {
  if (layer.open) layer.close()
}
layer.addEventListener('close', () => {
  if (layer.open) return
  layer.innerHTML = ''
  if (focusBefore?.isConnected) focusBefore.focus({ preventScroll: true })
})
layer.addEventListener('click', (event) => {
  if (event.target !== layer) return
  const r = layer.getBoundingClientRect()
  if (
    event.clientX < r.left ||
    event.clientX > r.right ||
    event.clientY < r.top ||
    event.clientY > r.bottom
  )
    dismiss()
})
function route() {
  const [page, opts] = location.hash.slice(1).split('?')
  const p = new URLSearchParams(opts)
  S.page = pages.some((t) => t[0] === page) ? page : 'overview'
  S.day = weeks.includes(p.get('week')) ? p.get('week') : defaultDay
  S.site = sites.includes(p.get('site')) ? p.get('site') : '문의'
  S.nav = false
  S.filter = 'all'
}
function go(page, attrs = {}, push = true) {
  dismiss()
  Object.assign(S, { nav: false, page }, attrs)
  const fragment = '#' + page + '?' + new URLSearchParams({ week: S.day, site: S.site })
  if (fragment !== location.hash) history[push ? 'pushState' : 'replaceState']({}, '', fragment)
  paint()
  window.scrollTo({ top: 0, behavior: 'instant' })
}
function changeDay(d) {
  if (!weeks.includes(d)) return
  go(S.page, { day: d, filter: 'all', rowsMode: 'all' })
}
function rail() {
  const brand = `<button class="brand" ${act('page', 'overview')} aria-label="AQUA-I 홈">${art('logo')}<span>AQUA<span class="brand-i">-I</span></span></button>`
  const nav = (mobile) =>
    pages
      .map(
        ([id, full, short, ico], k) =>
          `${mobile ? '' : k === 0 || k === 3 ? `<p class="nav-title"><span>${k === 0 ? '모니터링' : '점검 관리'}</span></p>` : ''}<button class="nav-item" ${act('page', id)} aria-label="${full}" title="${full}" ${S.page === id ? 'aria-current="page"' : ''}>${icon(ico, 21)}<span>${mobile ? short : full}</span></button>`,
      )
      .join('')
  return `<header class="mobile-bar">${brand}<div class="tools">${ib('search', '통합 검색 열기', 'find')}${ib('menu', '메뉴 열기', 'menu')}</div></header>
 ${S.nav ? `<button aria-label="메뉴 닫기" class="scrim" ${act('menu')}></button>` : ''}
 <aside class="rail ${S.nav ? 'opened' : ''}" aria-label="주 메뉴"><div class="rail-head">${brand}${ib(S.fold ? 'panel-left-open' : 'panel-left-close', S.fold ? '사이드바 펼치기' : '사이드바 접기', 'fold')}${ib('x', '메뉴 닫기', 'menu')}</div>
 <button class="finder" ${act('find')} aria-label="통합 검색" title="통합 검색">${icon('search', 18)}<span>통합 검색</span><kbd>${navigator.platform.includes('Mac') ? '⌘ K' : 'Ctrl K'}</kbd></button>
 <nav>${nav(false)}</nav>
 <a class="trial-link rail-action" title="결과 가림 시연" aria-label="결과 가림 시연" href="trial.html" target="_blank" rel="noopener">${icon('eye-off', 19)}<span>결과 가림 시연</span></a>
 <div class="rail-bottom"><div class="district"><div>${icon('map-pin', 15)} 대청호 · 금강 수계</div>${art('lake-art')}</div>
 <button class="rail-action" ${act('guide')} title="판정 기준 및 출처" aria-label="판정 기준 및 출처">${icon('circle-help')}<span>판정 기준 및 출처</span></button>
 <button class="rail-action" ${act('theme')} aria-label="다크 모드" aria-pressed="${S.theme}" title="다크 모드">${icon(S.theme ? 'sun' : 'moon')}<span>다크 모드</span><i class="switch"></i></button>
 </div></aside><nav class="dock" aria-label="바로가기">${nav(true)}</nav>`
}
function heading() {
  const title = pages.find((p) => p[0] === S.page)[4]
  const intro = {
    overview: `${dots(S.day)} 00시 기준<span class="sep">·</span>${dots(at().target)} 직전 공식 단계와 약 7일 뒤 채수 구간을 봅니다.`,
    trend: '각 월요일에 공개된 최신 관측을 비교합니다. 14일이 지난 시료는 추이에서 비워 둡니다.',
    validation: '2026년 49주 고정 평가와 이후에 추가한 비교를 나눠 봅니다. 자동 통보는 보류했습니다.',
    write: '당시 공개된 기록을 대조하고 지점별 확인 내용을 남깁니다.',
    history: '이 브라우저에 직접 저장한 점검표를 조회하고 내려받을 수 있습니다.',
  }[S.page]
  const dateControl = `<div class="date-box">${ib('chevron-left', '이전 주', 'step', '-1', current() === 0 ? 'disabled' : '')}<button id="week" ${act('dates')} aria-label="발행일 선택">${icon('calendar-days', 18)}${dots(S.day)}<small>월</small>${icon('chevron-down', 15)}</button>${ib('chevron-right', '다음 주', 'step', '1', current() === weeks.length - 1 ? 'disabled' : '')}</div>`
  document.title = title + ' · AQUA-I'
  return `<header class="heading"><div><div class="heading-name"><h1>${title}</h1>${mark(S.page === 'validation' ? '후향 평가' : S.page === 'history' ? '로컬 저장' : '과거 재생')}</div><p>${intro}</p></div><div class="heading-tools">${['overview', 'trend', 'write'].includes(S.page) ? dateControl : ''}${ib('circle-help', '사용 방법과 근거', 'guide')}</div></header>`
}
function paint() {
  document.documentElement.classList.toggle('dark', !!S.theme)
  document.body.classList.toggle('fold', !!S.fold)
  const render = { overview, trend, validation, write: writePage, history: historyPage }
  $('#app').innerHTML =
    rail() +
    `<main id="main" tabindex="-1">${heading()}<div class="page">${render[S.page]()}</div>
 <footer><span>AQUA-I · 대청호 주간 관측 연구</span><span>2026년 과거 자료 &nbsp;·&nbsp; 연구용 재생 · 자동 통보 보류</span></footer></main>`
  if (S.page === 'overview') initMap($('#main .map-window'))
  if (S.page === 'trend') initChart()
  if (S.page === 'write') initNote()
  if (S.nav) $('.rail-head [data-act="menu"]')?.focus()
}
function download(filename, data, type) {
  const url = URL.createObjectURL(new Blob(['\ufeff', data], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1200)
}
function csv(name, rows) {
  const cell = (x) => {
    let s = String(x ?? '')
    if (typeof x === 'string' && /^[\s\u0000-\u001f]*[=+\-@]/.test(s)) s = "'" + s
    return '"' + s.replaceAll('"', '""') + '"'
  }
  download(
    name + '.csv',
    rows.map((row) => row.map(cell).join(',')).join('\r\n'),
    'text/csv;charset=utf-8',
  )
}
Object.assign(A, {
  page: (page) => go(page, { filter: 'all', rowsMode: 'all' }),
  step: (v) => changeDay(weeks[current() + Number(v)]),
  menu: () => {
    S.nav = !S.nav
    paint()
  },
  fold: () => {
    S.fold = !S.fold
    persist('fold', S.fold)
    paint()
    $('.rail [data-act="fold"]').focus()
  },
  theme: () => {
    S.theme = !S.theme
    persist('dark', S.theme)
    paint()
    $('.rail [data-act="theme"]').focus()
  },
  close: dismiss,
  site: (site) => go(S.page, { site }, false),
})
