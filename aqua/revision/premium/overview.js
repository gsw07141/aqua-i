// Keep the stage 09 predicates and ranking. Only display observations available at issue time.
const baseHeading = heading
const basePriority = priorityCard
const baseStats = stats
const baseTable = tableContents
const baseOverview = overview
const baseRank = A.rankMode
const baseRefresh = refreshTable
const reduced = matchMedia('(prefers-reduced-motion: reduce)')

function fragment(html) {
  const template = document.createElement('template')
  template.innerHTML = html
  return template.content
}

heading = function () {
  const node = fragment(baseHeading()).firstElementChild
  if (S.page === 'overview') {
    const tools = $('.heading-tools', node)
    $('.heading-name + p', node).innerHTML =
      `<span>월요일 00시 기준</span><span class="sep">·</span><span>${md(at().target)} 직전 공식 단계와 약 7일 뒤 채수 구간 예측</span>`
    $('.date-box', tools).insertAdjacentHTML(
      'afterend',
      btn('사례 탐색', 'play', 'examples', '', 'examples-btn', 'aria-haspopup="dialog"'),
    )
  }
  return node.outerHTML
}

stats = function () {
  const node = fragment(baseStats()).firstElementChild
  $$('.stat', node).forEach((tile, i) => {
    const names = view()
      .filter(statDefs[i][3])
      .map((r) => r.site_id)
    const note = $('.stat-note', tile)
    if (tile.dataset.v === 'defer') {
      // An old sample is not a zero or a forecast. No spark bars or pins for held data.
      $('.sparkbars,.mini-lake', tile)?.remove()
      tile.insertAdjacentHTML('beforeend', `<span class="held">${icon('clock-alert', 42)}</span>`)
    } else if (i !== 1 && names.length) {
      note.insertAdjacentHTML('beforeend', `<span class="stat-sites">${names.join(' · ')}</span>`)
    }
    tile.insertAdjacentHTML(
      'beforeend',
      `<span class="go-indicator">${icon('arrow-down-right', 16)}</span>`,
    )
    tile.setAttribute('aria-controls', 'summary-table')
  })
  // The spark bars denote forecasts for the last eight issue dates, including this week.
  const spark = $('.sparkbars', node)
  if (spark) {
    const days = weeks.slice(Math.max(0, current() - 7), current() + 1)
    const labels = days.map((day, idx) => {
      const rows = weekRows(day)
      const held = rows.every((r) => r.defer)
      spark.children[idx].classList.toggle('held-bar', held)
      return md(day) + ' ' + (held ? '보류' : count(rows, (r) => r.high) + '곳')
    })
    spark.title = '고농도 예측 · ' + labels.join(' / ')
  }
  return node.outerHTML
}

priorityCard = function () {
  const node = fragment(basePriority()).firstElementChild
  if (S.rankBy === 'manual') {
    for (const b of $$('.prio-list button', node)) {
      const row = byKey[b.dataset.v]
      if (row.defer) continue
      const note = $('.prio-note', b)
      note.insertAdjacentHTML(
        'afterend',
        `<span class="sample-count" title="채수일 ${dots(row.sample_date)}">${num(row.cells_last)} <small>세포/mL</small></span>`,
      )
    }
  }
  return node.outerHTML
}

function activeFilter() {
  return filterSet.find(([value]) => value === S.filter) || filterSet[0]
}
function resultScopeName() {
  return activeFilter()[1] + ' · ' + filteredRows().length + '곳'
}
function scopeTools() {
  if (S.filter === 'all') return ''
  return `<div class="scope-tools">
    <button ${act('results')} aria-controls="summary-table">${icon('list-filter', 17)}
    <span>${resultScopeName()}</span> 목록 보기 ${icon('chevron-down', 15)}</button>
    ${btn('필터 해제', 'x', 'clearScope', '', 'small')}</div>`
}
overview = function () {
  const root = fragment(baseOverview())
  const list = $('.overview', root)
  list.prepend($('.priority', root))
  $('.stats', root).insertAdjacentHTML('afterend', '<div id="scope">' + scopeTools() + '</div>')
  return [...root.children].map((el) => el.outerHTML).join('')
}
tableContents = function () {
  const root = fragment(baseTable())
  const total = filteredRows().length
  const download = $('[data-act="exportWeek"]', root)
  download.setAttribute('aria-label', resultScopeName() + ' CSV 내려받기')
  download.title = dots(S.day) + ' · ' + resultScopeName() + ' CSV 내려받기'
  download.innerHTML =
    icon('download', 16) + `<span>CSV<span class="csv-scope"> · ${total}곳</span></span>`
  if (S.filter !== 'all') {
    $('.number-tag', root).insertAdjacentHTML(
      'afterend',
      btn('지도 보기', 'map', 'showMap', '', 'small map-jump'),
    )
  }
  if (S.filter !== 'all' && total) {
    $('.card-title', root).insertAdjacentHTML(
      'afterend',
      `<div class="table-scope">${icon('filter', 15)} ${resultScopeName()}
         ${btn('전체 보기', 'rotate-ccw', 'filter', 'all', 'small')}</div>`,
    )
  }
  return [...root.children].map((el) => el.outerHTML).join('')
}

function markResults() {
  if (S.page !== 'overview') return
  $('#scope').innerHTML = scopeTools()
  const map = $('#main .map-panel')
  $('.map-results', map)?.remove()
  if (S.filter !== 'all') {
    map.insertAdjacentHTML(
      'beforeend',
      btn(
        resultScopeName() + ' 목록 보기',
        'list-filter',
        'results',
        '',
        'map-results',
        'aria-controls="summary-table"',
      ),
    )
  }
  for (const b of $$('button[data-act="filter"]:is(.stat, [data-ring])')) {
    b.setAttribute('aria-pressed', String(b.dataset.v === S.filter))
    b.setAttribute('aria-controls', 'summary-table')
  }
  const test = activeFilter()[2]
  for (const item of $$('.station,.prio-list button')) {
    item.classList.toggle('matches', S.filter !== 'all' && test(byKey[item.dataset.v]))
  }
}

function revealResults() {
  const table = $('#summary-table')
  const heading = $('h2', table)
  heading.tabIndex = -1
  heading.focus({ preventScroll: true })
  table.scrollIntoView({ block: 'start', behavior: reduced.matches ? 'instant' : 'smooth' })
}
A.results = revealResults
A.showMap = () => {
  const map = $('.map-window')
  map.focus({ preventScroll: true })
  map.scrollIntoView({ block: 'center', behavior: reduced.matches ? 'instant' : 'smooth' })
}
A.filter = (value) => {
  S.filter = value === S.filter ? 'all' : value
  refreshTable()
  revealResults()
}
A.clearScope = () => {
  S.filter = 'all'
  refreshTable()
  $('.stats button').focus({ preventScroll: true })
}
A.rankMode = (value) => {
  baseRank(value)
  markResults()
  saveView()
}

refreshTable = function () {
  // Measure live positions, even in the middle of a previous sort animation.
  const before = new Map(
    $$('.records tr[data-v]').map((el) => [el.dataset.v, el.getBoundingClientRect().top]),
  )
  baseRefresh()
  markResults()
  saveView()
  $('#announcement').textContent = resultScopeName() + ' · ' + $('#sort').selectedOptions[0].text
  if (reduced.matches) return
  for (const row of $$('.records tr[data-v]')) {
    const delta = before.get(row.dataset.v) - row.getBoundingClientRect().top
    if (Number.isFinite(delta) && Math.abs(delta) > 2) {
      row.animate([{ transform: `translateY(${delta}px)` }, { transform: 'translateY(0)' }], {
        duration: 220,
        easing: 'cubic-bezier(.23,.75,.3,1)',
      })
    }
  }
}

A.examples = () => {
  const choices = scenarios
    .map(
      ([site, day, label]) =>
        `<button ${act('scenario', site + day)}><span>${md(day)}</span>
      <b>${site}</b><span>${label}</span>${icon('chevron-right', 17)}</button>`,
    )
    .join('')
  modal(
    '사례 탐색',
    `<p class="caption">2026년 기록입니다. 지점을 열고 발행 당시의 예측과 사후 결과를 비교하세요.</p>
    <div class="example-list">${choices}</div>
    <a href="trial.html" target="_blank" rel="noopener" class="btn">${icon('eye-off', 17)}결과 가림 시연 ${icon('external-link', 15)}</a>`,
    'example-dialog',
    '.example-list button',
  )
}
