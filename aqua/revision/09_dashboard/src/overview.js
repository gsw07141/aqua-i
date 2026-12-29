const count = (items, predicate) => items.filter(predicate).length
const statDefs = [
  ['official', '공식 발령 중', 'radio-tower', (r) => r.official],
  ['fresh', '최근 관측', 'circle-check', (r) => !r.defer],
  ['high', '고농도 예측', 'flask-conical', (r) => r.high],
  ['rise', '상향 신호', 'trending-up', (r) => r.rise],
]
const filterSet = [
  ['all', '전체 지점', () => true],
  ['review', '추가 점검', (r) => r.review],
  ['simple', '단순 규칙 신호', (r) => r.simple],
  ['mismatch', '상향 판단 다름', (r) => !r.defer && r.simple !== r.rise],
  ['discord', '분류·회귀 차이', (r) => r.disagree],
  ...statDefs.map(([k, n, , matches]) => [k, n, matches]),
  ['defer', '자료 보류', (r) => r.defer],
  ...ranges.map((l, k) => ['band' + k, l, (r) => !r.defer && r.cells === k]),
  ...stateNames.map((l, k) => ['official' + k, l, (r) => r.state_asof === k]),
]
function waveLines() {
  return `<svg class="wave-lines" viewBox="0 0 216 124" preserveAspectRatio="none" aria-hidden="true">
 ${Array.from({ length: 20 }, (_, j) => `<path d="M5 ${50 + j * 2.6} C65 ${3 + j * 2.75} 131 ${161 - j * 1.58} 187 ${77 - j * 2.5} T271 ${48 + j * 1.6}" fill="none" stroke="currentColor" stroke-width=".9" opacity="${0.55 - j * 0.012}"/>`).join('')}</svg>`
}
function gauge(n) {
  return `<div class="gauge"><svg viewBox="0 0 76 76" aria-hidden="true"><circle fill="none" stroke="currentColor" stroke-width="7.5" opacity=".14" cx="38" cy="38" r="32"/><circle fill="none" stroke="currentColor" stroke-width="7.5" stroke-linecap="round" stroke-dasharray="${(n / 3) * 100} 100" pathLength="100" cx="38" cy="38" r="32" transform="rotate(-90 38 38)"/></svg><b>${per(n / 3, 0)}</b></div>`
}
function bars(matches) {
  const values = weeks
    .slice(Math.max(0, current() - 7), current() + 1)
    .map((day) => count(weekRows(day), matches))
  return `<span class="sparkbars" title="최근 ${values.length}주 예측 지점 수 · ${values.join(', ')}">${values.map((v) => `<i style="height:${5 + v * 25}%"></i>`).join('')}</span>`
}
function stats() {
  const rows = view(),
    before = weekRows(weeks[current() - 1])
  return `<section class="stats" aria-label="이번 주 지표">${statDefs
    .map(([key, label, ico, matches], idx) => {
      const n = count(rows, matches),
        diff = n - count(before, matches),
        none = idx >= 2 && rows.every((r) => r.defer)
      const diffNote =
        diff === 0
          ? '전주와 동일'
          : `<span class="delta ${diff > 0 ? 'inc' : 'dec'}">${diff > 0 ? '▲' : '▼'} ${Math.abs(diff)}</span> 전주 대비`
      const note = none
        ? '최근 관측 없음'
        : idx === 1
          ? '채수 14일 이내'
          : !before.length
            ? '첫 발행 주'
            : idx >= 2 && before.every((r) => r.defer)
              ? '전주 자료 보류'
              : diffNote
      return `<button class="card stat" ${act('filter', none ? 'defer' : key)} aria-label="${label} ${none ? '보류' : n + '개 지점'} 상세">
     <span class="stat-title">${icon(ico, 20)}${label}</span>
     <span class="stat-value">${none ? '—' : n}<small>${none ? '보류' : idx === 1 ? '/ 3개 지점' : '개 지점'}</small></span>
     <span class="stat-note">${note}</span>${idx === 0 ? waveLines() : idx === 1 ? gauge(n) : idx === 2 ? bars(matches) : miniLake(rows)}
    </button>`
    })
    .join('')}</section>`
}
function miniLake(rows) {
  return `<svg class="mini-lake" viewBox="-318 -405 638 825" aria-hidden="true"><use href="#g-water" fill="currentColor" opacity=".42" fill-rule="evenodd"/>${rows
    .map((r) => {
      const { x, y } = siteInfo(r.site_id)
      return `<circle cx="${x}" cy="${y}" r="43" fill="${r.rise ? 'currentColor' : 'var(--muted)'}" stroke="var(--surface)" stroke-width="16"/>`
    })
    .join('')}</svg>`
}
function donut() {
  const rows = view()
  const groups = [...ranges, '자료 보류'].map((label, j) => ({
    label,
    n: count(rows, (r) => (r.defer ? j === 3 : r.cells === j)),
    key: j === 3 ? 'defer' : 'band' + j,
    tone: bandColors[j],
  }))
  let off = 0
  const slices = groups
    .map(({ label, n, tone, key }, idx) => {
      if (!n) return ''
      const start = off,
        arc = (100 * n) / 3
      off += arc
      return `<circle class="arc ${tone}" r="42" cx="52" cy="52" pathLength="100" stroke-dasharray="${arc - (n === 3 ? 0 : 1.1)} 100" stroke-dashoffset="${-start}" ${act('filter', key)} data-ring="${idx}" transform="rotate(-90 52 52)"><title>${label} ${n}개 지점</title></circle>`
    })
    .join('')
  return `<section class="card donut-card"><div class="card-title"><h2>약 7일 뒤 채수 예측</h2><span class="caption">세포/mL</span>${ib('info', '실측 예측 기준', 'guide')}</div>
 <div class="donut-body"><div class="donut"><svg aria-hidden="true" viewBox="0 0 104 104">${slices}</svg><div id="ring-label"><span>전체 지점</span><strong>3<small>곳</small></strong></div></div>
 <div class="donut-key">${groups.map(({ label, n, key, tone }, idx) => `<button ${act('filter', key)} data-ring="${idx}" data-name="${label}" data-n="${n}">${dot(tone)}<span>${label}</span><b>${n}곳</b><small>${per(n / 3, 0)}</small></button>`).join('')}</div></div></section>`
}
const ruleText = (r) => (r.defer ? '자료 보류' : r.simple ? '점검 신호' : '신호 없음')
const modelText = (r) => (r.defer ? '자료 보류' : r.rise ? '점검 신호' : '신호 없음')
const rankText = (r) => (r.defer ? '보류' : (r.tied ? '공동 ' : '') + r.rank + '위')
const priority = (r) => -r.display_score
function priorityCard() {
  const ranked = S.rankBy === 'manual'
  const rows = view().sort(
    (a, b) =>
      (ranked ? priority(a) - priority(b) : Number(b.simple) - Number(a.simple)) ||
      a.site_id.localeCompare(b.site_id, 'ko'),
  )
  const gap = rows.every((r) => r.defer)
  const same = rows.filter((r) => r.tied && r.rank === 1).length
  const different = rows.filter((r) => r.simple !== r.rise).length
  const note = gap
    ? '세 지점 모두 보류 · 공식 공지는 계속 확인합니다.'
    : ranked
      ? same
        ? `${same}곳 공동 1위 · 동점은 이름순입니다.`
        : '두 신호가 겹치면 먼저 표시합니다.'
      : different
        ? `모델과 상향 신호가 다른 지점 ${different}곳`
        : '모델과 규칙의 상향 신호가 모두 같습니다.'
  return `<section class="card priority"><div class="card-title"><h2>${ranked ? '점검 순서' : '상향 비교'}</h2><div class="push">${segment(
    [
      ['manual', '모델 순위'],
      ['rule', '단순 규칙'],
    ],
    S.rankBy,
    'rankMode',
    '순서와 규칙 비교',
  )}</div></div>
 <div class="prio-list">${rows
   .map(
     (r) => `<button ${act('detail', keyOf(r))} data-hover="${r.site_id}">
 ${ranked ? `<span class="ordinal ${!r.defer && r.tied ? 'joint' : ''}">${r.defer ? '—' : r.tied ? rankText(r) : r.rank}</span>` : dot(r.simple ? 'red' : r.defer ? 'gray' : 'blue')}
 <strong>${r.site_id}</strong>
 <span class="prio-note">${ranked ? (r.defer ? r.cells_age_days + '일 경과' : r.rise && r.high ? '신호 2건' : stateNames[r.state_asof]) : r.defer ? '보류' : num(r.cells_last) + ' 세포/mL'}</span>
 ${ranked ? statusMark(r) : mark(ruleText(r), r.defer ? 'gray' : r.simple ? 'red' : 'blue')}${icon('chevron-right', 17)}</button>`,
   )
   .join('')}</div>
 <p class="rank-note">${note}</p></section>`
}
A.rankMode = (v) => {
  S.rankBy = v
  $('.priority').outerHTML = priorityCard()
  $(`[data-act=rankMode][data-v="${v}"]`).focus({ preventScroll: true })
}
function mapDetails(r) {
  if (S.map === 'official') return [stateNames[r.state_asof], stateColors[r.state_asof]]
  if (S.map === 'observed') {
    const n = r.cells_last
    return r.defer ? ['자료 보류', 'gray'] : [num(n), bandColors[n < 1000 ? 0 : n < 10000 ? 1 : 2]]
  }
  return [actionInfo[r.action][0], tags[r.action]]
}
const mapModes = [
  ['action', '점검 상태'],
  ['official', '공식 단계'],
  ['observed', '최근 세포수'],
]
function mapPanel(expanded = false) {
  const rows = view()
  const legend =
    S.map === 'official'
      ? stateNames.map((t, k) => [t, stateColors[k]])
      : S.map === 'observed'
        ? [...ranges, '보류'].map((t, k) => [t, bandColors[k]])
        : Object.keys(tags).map((k) => [actionInfo[k][0], tags[k]])
  const attribution = `${link('OpenFreeMap', 'https://openfreemap.org/')} · ${link('© OpenMapTiles', 'https://openmaptiles.org/')} · ${link('© OpenStreetMap', 'https://www.openstreetmap.org/copyright')}`
  return `<section class="map-panel ${expanded ? 'expanded' : 'card'}">
 <div class="card-title">${expanded ? '' : `<h2>대청호 지점 현황</h2>`}
 ${segment(mapModes, S.map, 'mode', '지도 표시 기준')}</div>
 <div class="map-window" role="region" tabindex="0" aria-label="대청호 지도. 방향키로 이동하고 더하기, 빼기로 확대하거나 축소하세요.">
 <svg class="basemap" aria-hidden="true" viewBox="-1245 -500 2490 1000" preserveAspectRatio="none"><use href="#map-layer"/></svg>
 <div class="labels">${D.places.map(([name, x, y, kind]) => `<span class="place ${kind}" data-x="${x}" data-y="${y}">${name}</span>`).join('')}</div>
 <div class="markers">${rows
   .map((r) => {
     const [name, color] = mapDetails(r),
       { x, y } = siteInfo(r.site_id)
     return `<button class="station ${color} ${r.site_id === '추동' ? 'left' : ''}" ${act('detail', keyOf(r))} data-hover="${r.site_id}" data-x="${x}" data-y="${y}" aria-label="${r.site_id} 지점 · ${name} 상세"><i></i><span><b>${r.site_id}</b><em>${name}</em></span></button>`
   })
   .join('')}</div>
 <div class="map-tools"><div>${ib('plus', '지도 확대', 'zoom', '1')}${ib('minus', '지도 축소', 'zoom', '-1')}</div>${ib('locate-fixed', '지도 위치 초기화', 'zoom', '0')}${!expanded ? ib('maximize', '큰 지도 보기', 'expand') : ''}</div>
 <div class="map-north" aria-hidden="true"><b>N</b><svg viewBox="0 0 22 25"><path fill="currentColor" d="M11 0 21 24 11 18 1 24Z"/><path fill="var(--surface)" d="M11 4V16L4 21Z"/></svg></div>
 <span class="scale"></span>
 <div class="attribution">${attribution}</div></div>
 <div class="map-legend">${legend.map(([n, c]) => `<span>${dot(c)}${n}</span>`).join('')}${S.map === 'observed' ? '<small>세포/mL</small>' : ''}</div></section>`
}
function initMap(el) {
  if (!el) return
  let zoom = 1,
    x = 0,
    y = 0,
    drag
  const pan = (dx, dy) => {
    x += dx
    y += dy
    update()
  }
  function update() {
    const h = el.clientHeight,
      w = el.clientWidth,
      size = Math.max(h, w / 2.49) * zoom,
      width = size * 2.49
    const bx = Math.max(0, (width - w) / 2),
      by = Math.max(0, (size - h) / 2)
    x = Math.min(bx, Math.max(-bx, x))
    y = Math.min(by, Math.max(-by, y))
    const bg = $('.basemap', el)
    Object.assign(bg.style, {
      width: width + 'px',
      height: size + 'px',
      left: (w - width) / 2 + x + 'px',
      top: (h - size) / 2 + y + 'px',
    })
    for (const item of $$('[data-x]', el)) {
      const px = w / 2 + x + (Number(item.dataset.x) * size) / 1000,
        py = h / 2 + y + (Number(item.dataset.y) * size) / 1000
      item.style.left = px + 'px'
      item.style.top = py + 'px'
      if (item.classList.contains('station')) {
        item.classList.toggle('edge', px > w - 115)
        item.classList.toggle('near', px < 105)
        item.inert = px < 0 || py < 0 || px > w || py > h
      }
    }
    // Drop partial or overlapping labels. Site buttons have priority at every zoom.
    const frame = el.getBoundingClientRect()
    const used = $$('.station span,.station i,.map-tools,.map-north,.attribution', el).map((d) =>
      d.getBoundingClientRect(),
    )
    for (const item of $$('.place', el)) {
      const rect = item.getBoundingClientRect()
      const hidden =
        rect.left < frame.left + 7 ||
        rect.right > frame.right - 7 ||
        rect.top < frame.top + 6 ||
        rect.bottom > frame.bottom - 10 ||
        used.some(
          (r) =>
            rect.left < r.right + 7 &&
            rect.right > r.left - 7 &&
            rect.top < r.bottom + 6 &&
            rect.bottom > r.top - 6,
        )
      item.hidden = false
      item.style.visibility = hidden ? 'hidden' : 'visible'
      if (!hidden) used.push(rect)
    }
    const km = zoom >= 2 ? 1 : 2
    const scale = $('.scale', el)
    scale.style.width = (km * size) / D.heightKm + 'px'
    scale.textContent = km + ' km'
    $('[data-v="-1"]', el).disabled = zoom <= 1
    $('[data-v="1"]', el).disabled = zoom >= 3.6
  }
  el.adjust = (diff) => {
    const z = diff === 0 ? 1 : Math.max(1, Math.min(3.6, zoom * (diff > 0 ? 1.35 : 1 / 1.35)))
    x = diff === 0 ? 0 : (x * z) / zoom
    y = diff === 0 ? 0 : (y * z) / zoom
    zoom = z
    update()
  }
  el.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button,a') || e.button !== 0) return
    drag = [e.clientX, e.clientY, x, y]
    el.setPointerCapture(e.pointerId)
    el.classList.add('panning')
  })
  el.addEventListener('pointermove', (e) => {
    if (drag) {
      x = drag[2] + e.clientX - drag[0]
      y = drag[3] + e.clientY - drag[1]
      update()
    }
  })
  el.addEventListener('lostpointercapture', () => {
    drag = null
    el.classList.remove('panning')
  })
  el.addEventListener('keydown', (e) => {
    const k = e.key
    if (k === '+' || k === '=' || k === '-') el.adjust(k === '-' ? -1 : 1)
    else if (k.startsWith('Arrow'))
      pan(
        k === 'ArrowLeft' ? 54 : k === 'ArrowRight' ? -54 : 0,
        k === 'ArrowUp' ? 54 : k === 'ArrowDown' ? -54 : 0,
      )
    else return
    e.preventDefault()
  })
  const observer = new ResizeObserver(() => (el.isConnected ? update() : observer.disconnect()))
  observer.observe(el)
  update()
}
function filteredRows() {
  const test = filterSet.find((f) => f[0] === S.filter)?.[2] || (() => true)
  const field = {
    priority: priority,
    count: (r) => (r.defer ? 1 : -r.cells_last),
    score: (r) => (r.defer ? 1 : -r.rise_score),
    age: (r) => r.cells_age_days,
  }[S.sort]
  return view()
    .filter(test)
    .sort((a, b) => (field ? field(a) - field(b) : a.site_id.localeCompare(b.site_id, 'ko')))
}
function tableContents() {
  const rows = filteredRows()
  const names = [
    '지점',
    '공식 단계',
    '공개 세포수/mL',
    '채수 경과',
    '약 7일 뒤 채수',
    '상향 점수',
    '점검 상태',
    '단순 규칙',
  ]
  return `<div class="card-title"><h2>지점별 점검 현황</h2><span class="number-tag">${rows.length}</span><div class="tools push">
 ${selectBox(
   '점검 대상',
   'filter',
   filterSet.map(([v, l]) => [v, l]),
   S.filter,
 )}
 ${selectBox(
   '지점 정렬',
   'sort',
   [
     ['priority', '점검 순서'],
     ['score', '상향 점수순'],
     ['count', '세포수순'],
     ['age', '최신 채수순'],
     ['site', '지점명순'],
   ],
   S.sort,
 )}
 ${btn('CSV', 'download', 'exportWeek', '', 'secondary', rows.length ? '' : 'disabled')}</div></div>
 ${
   rows.length
     ? `<div class="table-frame"><table class="records"><thead><tr>${names.map((n) => `<th>${n}</th>`).join('')}</tr></thead>
 <tbody>${rows
   .map((r) => {
     const tds = [
       `<button class="text-link" ${act('detail', keyOf(r))} aria-label="${r.site_id} 상세">${r.site_id}${icon('chevron-right', 15)}</button>`,
       stageMark(r.state_asof),
       r.defer ? '보류' : num(r.cells_last),
       r.cells_age_days + '일',
       r.defer
         ? '보류'
         : ranges[r.cells] +
           (r.disagree
             ? ` <span role="img" class="conflict-flag" title="고농도 분류와 회귀 환산값이 다릅니다" aria-label="분류와 회귀 차이 있음">${icon('circle-alert', 15)}</span>`
             : ''),
       r.defer ? '—' : r.state_asof === 2 ? '상향 불가' : dec(r.rise_score, 3),
       statusMark(r),
       `<span class="rule-val ${r.simple !== r.rise ? 'diff' : ''}">${ruleText(r)}</span>`,
     ]
     return `<tr ${act('detail', keyOf(r))} data-hover="${r.site_id}">${tds.map((v, j) => `<td data-label="${names[j]}">${v}</td>`).join('')}</tr>`
   })
   .join('')}</tbody></table></div>`
     : empty('이 조건에 해당하는 지점이 없습니다.') +
       btn('필터 초기화', 'rotate-ccw', 'filter', 'all', 'small center')
 }
 <p class="caption table-note">상향 점수는 0~1 사이의 모델 출력입니다. 0.20 이상을 점검 신호로 표시합니다. 단순 규칙은 최근 14일 이내 공개 농도 구간이 현재 공식 단계보다 높을 때 신호를 냅니다. ${rows.some((r) => r.disagree) ? '주황색 느낌표는 고농도 분류와 로그 회귀의 차이를 표시합니다.' : ''}</p>`
}
function overview() {
  return (
    stats() +
    `<div class="overview">${mapPanel()}${donut()}${priorityCard()}</div>
 <section id="summary-table" class="card table-card">${tableContents()}</section>
 <section class="demo-line">${icon('mouse-pointer-click', 20)}<b>사례 재생</b>${scenarioChips()}<a class="btn small" href="trial.html" target="_blank" rel="noopener">${icon('eye-off', 16)}결과 가림 시연</a></section>`
  )
}
function refreshTable() {
  $('#summary-table').innerHTML = tableContents()
}
Object.assign(A, {
  zoom: (v, b) => b.closest('.map-window').adjust(+v),
  mode: (v, b) => {
    S.map = v
    const root = b.closest('.map-panel')
    root.outerHTML = mapPanel(layer.open)
    const el = layer.open ? layer : $('#main')
    initMap($('.map-window', el))
    $(`[data-act="mode"][data-v="${v}"]`, el).focus({ preventScroll: true })
  },
  expand: () => {
    modal('대청호 지점 현황', mapPanel(true), 'large-map')
    initMap($('.map-window', layer))
  },
  filter: (v) => {
    S.filter = v
    refreshTable()
    $('#summary-table').scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  },
  exportWeek: () => {
    const rows = filteredRows()
    csv('AQUA-I_지점점검_' + S.day, [
      [
        '발행 기준 KST',
        '목표일',
        '지점',
        '공식 단계',
        '채수일',
        '자료 경과일',
        '공개 세포수/mL',
        '약 7일 뒤 채수 구간(세포/mL)',
        '상향 점수(확률 아님)',
        '대표 점검',
        '모델 점검 순위',
        '단순 상향 규칙',
        '분류·회귀 차이',
        'K02 공지번호',
        '자료 구분',
      ],
      ...rows.map((r) => [
        r.issue_at + ' 00:00',
        r.target,
        r.site_id,
        stateNames[r.state_asof],
        r.sample_date,
        r.cells_age_days,
        r.defer ? '보류' : r.cells_last,
        r.defer ? '보류' : rangeLong[r.cells],
        r.defer ? '보류' : dec(r.rise_score),
        actionInfo[r.action][0],
        rankText(r),
        ruleText(r),
        r.defer ? '보류' : r.disagree ? '있음' : '없음',
        r.source_id,
        D.status,
      ]),
    ])
  },
})
