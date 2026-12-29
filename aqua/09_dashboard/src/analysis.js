const chartDefs = {
  cells: [
    '유해남조류',
    '세포/mL',
    (r) => (r.defer ? null : r.cells_last),
    '세포수는 1을 더한 로그 눈금입니다. 점선은 실측 구간 경계입니다.',
  ],
  temp: [
    '현장 수온',
    '℃',
    (r) => (r.water_temp_age_days <= 14 ? r.water_temp_last : null),
    '수온에 해당하는 채수일로 최근 관측 여부를 구분합니다.',
  ],
  chla: [
    '클로로필-a',
    'mg/m³',
    (r) => (r.chla_age_days <= 14 ? r.chla_last : null),
    '클로로필-a에 해당하는 공개 시료를 사용합니다.',
  ],
  risk: [
    '상향 점수',
    '점수',
    (r) => (r.defer ? null : r.rise_score),
    '0.20 이상은 점검 신호입니다. 이미 경계인 경우는 0입니다.',
  ],
}
const chartColors = ['#3569f3', '#0bb398', '#ea8c38']
const spanWeeks = () =>
  weeks.slice(S.span === 'all' ? 0 : Math.max(0, current() + 1 - Number(S.span)), current() + 1)
const chartRows = () =>
  spanWeeks()
    .map((d) => at(S.site, d))
    .reverse()
    .filter(
      (r) =>
        S.rowsMode === 'all' ||
        (S.rowsMode === 'signal' ? r.review : S.rowsMode === 'defer' ? r.defer : !r.defer),
    )
const trendsColumns = [
  '발행일',
  '채수일',
  '세포수/mL',
  '수온(℃)',
  '클로로필-a(mg/m³)',
  '공식 단계',
  '상향 점수',
  '점검 상태',
]
const trendsCells = (r) => [
  dots(r.issue_at),
  dots(r.sample_date),
  r.defer ? '보류' : num(r.cells_last),
  r.water_temp_age_days > 14 ? '보류' : num(r.water_temp_last),
  r.chla_age_days > 14 ? '보류' : num(r.chla_last),
  stateNames[r.state_asof],
  r.defer ? '보류' : dec(r.rise_score),
  actionInfo[r.action][0],
]
function trendTable() {
  const items = chartRows()
  return `<div class="card-title"><h2>${S.site} 주간 기록</h2><span class="number-tag">${items.length}</span>
 <div class="tools push">${selectBox(
   '기록 조건',
   'rowsMode',
   [
     ['all', '전체 주차'],
     ['recent', '최근 관측'],
     ['signal', '추가 점검'],
     ['defer', '자료 보류'],
   ],
   S.rowsMode,
 )}
 ${btn('CSV', 'download', 'exportTrend', '', '', items.length ? '' : 'disabled')}</div></div>
 ${
   items.length
     ? `<div class="table-frame"><table class="records trend-table"><thead><tr>${trendsColumns.map((l) => `<th>${l}</th>`).join('')}</tr></thead><tbody>${items
         .map(
           (r) =>
             `<tr ${act('detail', keyOf(r))}>${trendsCells(r)
               .map(
                 (v, i) =>
                   `<td data-label="${trendsColumns[i]}">${i === 0 ? `<button class="text-link" ${act('detail', keyOf(r))}>${v}</button>` : i === 7 ? statusMark(r) : v}</td>`,
               )
               .join('')}</tr>`,
         )
         .join('')}</tbody></table></div>`
     : empty('이 기간에 해당하는 기록이 없습니다.')
 }`
}
function trend() {
  const t = chartDefs[S.chart],
    dates = spanWeeks()
  const r = at()
  return `<section class="card chart-card"><div class="card-title"><h2>세 지점 비교</h2>
 <span class="caption">${md(dates[0])} ~ ${md(dates.at(-1))}</span>
 <div class="tools push">
 ${selectBox(
   '관측 지표',
   'chart',
   Object.entries(chartDefs).map(([k, item]) => [k, item[0]]),
   S.chart,
 )}
 ${segment(
   [
     ['12', '12주'],
     ['24', '24주'],
     ['all', '올해 누적'],
   ],
   S.span,
   'span',
   '관측 기간',
 )}
 </div></div>
 <div class="chart-key">${sites.map((s, i) => `<button ${act('site', s)} aria-pressed="${s === S.site}"><i style="background:${chartColors[i]}"></i>${s}</button>`).join('')}<span class="caption push">${t[0]} (${t[1]})</span></div>
 <div id="plot" role="group" aria-label="지점별 ${t[0]} 추이"></div>
 <p class="caption">${t[3]} 같은 시료가 여러 주에 표시될 수 있습니다. 지점명으로 강조할 선을 바꾸세요. 점을 누르거나 방향키로 이동한 뒤 Enter를 누르면 상세가 열립니다.</p>
 </section>
 <section class="card site-strip"><div><div class="row"><h2>${r.site_id} 지점</h2>${statusMark(r)}</div><p class="caption">${dots(S.day)} 기준 · 최근 채수 ${r.cells_age_days}일 전</p></div>
 <div class="tools push">${segment(
   sites.map((s) => [s, s]),
   S.site,
   'site',
   '기준 지점',
 )}${btn('지점 상세', 'map-pin', 'detail', keyOf(r))}${btn('점검표 작성', 'file-pen-line', 'page', 'write', 'primary')}</div></section>
 <section class="card table-card" id="trend-table">${trendTable()}</section>`
}
function initChart() {
  const el = $('#plot')
  const days = spanWeeks()
  const [, unit, get] = chartDefs[S.chart]
  const vals = sites.map((s) => days.map((day) => get(at(s, day))))
  const valid = vals.flat().filter((v) => v != null)
  if (!valid.length) {
    el.innerHTML =
      empty('기간 내 최근 관측이 없어 표시할 값이 없습니다.') +
      btn('8월 3일 보기', 'calendar-days', 'date', defaultDay, 'center')
    return
  }
  function draw() {
    const max = Math.max(...valid)
    let marks = [0, 100, 1000, 10000, 100000]
    const trans = (n) => (S.chart === 'cells' ? Math.log10(n + 1) : n)
    if (S.chart === 'cells' && max > 100000) marks.push(1000000)
    if (S.chart === 'risk') marks = [0, 0.2, 0.4, 0.6, 0.8, 1]
    if (['temp', 'chla'].includes(S.chart)) {
      const step = Math.max(5, Math.ceil(max / 5 / 5) * 5)
      marks = Array.from({ length: 6 }, (_, i) => step * i)
    }
    const w = el.clientWidth,
      h = w < 500 ? 245 : 285
    const l = S.chart === 'cells' ? 61 : 39,
      rw = 20,
      top = 12,
      end = h - 33
    const x = (i) => (days.length === 1 ? (w + l - rw) / 2 : l + ((w - l - rw) * i) / (days.length - 1))
    const y = (n) => end - ((end - top) * trans(n)) / trans(marks.at(-1))
    const gap = Math.ceil(days.length / Math.max(2, Math.floor((w - l - rw) / 64)))
    const grid = marks
      .map(
        (v) =>
          `<line x1="${l}" y1="${y(v)}" x2="${w - rw}" y2="${y(v)}" class="${(S.chart === 'cells' && [1000, 10000].includes(v)) || (S.chart === 'risk' && v === 0.2) ? 'cut' : ''}"/><text x="${l - 10}" y="${y(v) + 4}" text-anchor="end">${num(v)}</text>`,
      )
      .join('')
    const ticks = days
      .map((d, i) =>
        (days.length - 1 - i) % gap === 0
          ? `<text x="${x(i)}" y="${h - 9}" text-anchor="middle">${md(d)}</text>`
          : '',
      )
      .join('')
    const curves = sites
      .map((s, j) => {
        const data = vals[j]
        const path = data
          .map((v, i) => (v == null ? '' : (data[i - 1] == null ? 'M' : 'L') + x(i) + ' ' + y(v)))
          .join(' ')
        const on = s === S.site
        return {
          on,
          html: `<g stroke="${chartColors[j]}" opacity="${on ? 1 : 0.56}"><path d="${path}" stroke-width="${on ? 2.9 : 2}" fill="none"/>
    ${data.map((v, i) => (v == null ? '' : `<circle class="point" role="button" tabindex="-1" data-series="${j}" cx="${x(i)}" cy="${y(v)}" r="${on ? 4.6 : 3.6}" fill="${chartColors[j]}" stroke="var(--surface)" stroke-width="1.7" ${act('detail', s + days[i])} aria-label="${s} ${md(days[i])} ${num(v)} ${unit}" data-i="${i}"/>`)).join('')}</g>`,
        }
      })
      .sort((a, b) => Number(a.on) - Number(b.on))
      .map((o) => o.html)
      .join('')
    el.innerHTML = `<svg class="chart-svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">${grid}${ticks}${curves}<line id="cursor" x1="0" y1="${top}" x2="0" y2="${end}" opacity="0"/></svg><div id="tip" hidden></div>`
    const points = $$('.point', el)
    const first = points.find((p) => sites[Number(p.dataset.series)] === S.site) ?? points[0]
    if (first) first.setAttribute('tabindex', '0')
    el.onkeydown = (e) => {
      if (!e.target.classList.contains('point')) return
      const target = e.target,
        key = e.key
      if (key === 'Enter' || key === ' ') {
        e.preventDefault()
        detail(target.dataset.v)
        return
      }
      if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'].includes(key)) return
      e.preventDefault()
      const j = Number(target.dataset.series),
        n = Number(target.dataset.i)
      let next
      const group = points.filter((p) => Number(p.dataset.series) === j)
      if (key === 'ArrowUp' || key === 'ArrowDown') {
        const delta = key === 'ArrowUp' ? -1 : 1
        const row = points.filter(
          (p) => Number(p.dataset.series) === (j + delta + sites.length) % sites.length,
        )
        next = row.sort((a, b) => Math.abs(a.dataset.i - n) - Math.abs(b.dataset.i - n))[0]
      } else {
        next =
          group[
            key === 'Home'
              ? 0
              : key === 'End'
                ? group.length - 1
                : group.indexOf(target) + (key === 'ArrowRight' ? 1 : -1)
          ]
      }
      if (next) {
        points.forEach((p) => p.setAttribute('tabindex', '-1'))
        next.setAttribute('tabindex', '0')
        next.focus()
      }
    }
    const tip = $('#tip'),
      line = $('#cursor')
    el.onpointermove = (e) => {
      const ix =
        days.length === 1
          ? 0
          : Math.max(
              0,
              Math.min(
                days.length - 1,
                Math.round(
                  ((e.clientX - el.getBoundingClientRect().left - l) * (days.length - 1)) /
                    (w - l - rw),
                ),
              ),
            )
      tip.innerHTML =
        `<b>${dots(days[ix])} 기준</b>` +
        sites
          .map(
            (s, j) =>
              `<p><span><i style="background:${chartColors[j]}"></i>${s}</span><strong>${vals[j][ix] == null ? '공백' : (S.chart === 'risk' ? dec(vals[j][ix]) : num(vals[j][ix])) + ' ' + unit}</strong></p>`,
          )
          .join('')
      tip.hidden = false
      tip.style.left = Math.max(0, Math.min(w - 179, x(ix) + (x(ix) > w / 2 ? -187 : 13))) + 'px'
      line.setAttribute('x1', x(ix))
      line.setAttribute('x2', x(ix))
      line.setAttribute('opacity', 1)
    }
    el.onpointerleave = () => {
      tip.hidden = true
      line.setAttribute('opacity', 0)
    }
  }
  const observer = new ResizeObserver(() => (el.isConnected ? draw() : observer.disconnect()))
  observer.observe(el)
  draw()
}
Object.assign(A, {
  span: (v) => {
    S.span = v
    paint()
  },
  exportTrend: () =>
    csv(`AQUA-I_${S.site}_${S.day}`, [
      ['지점', ...trendsColumns, 'K02 번호', '유형'],
      ...chartRows().map((r) => [r.site_id, ...trendsCells(r), r.source_id, D.status]),
    ]),
})
const headline = (t) =>
  ({
    stage: '지점 평균 F1',
    up: '상향 F2',
    cells: '지점 평균 F1',
    count: 'MAE · ln(1+세포/mL)',
    chla: 'MAE · mg/m³',
  })[t]
const primaryScore = (r) => (r.task === 'up' ? r.F2 : (r.site_macro ?? r.mae))
function validation() {
  const t = S.modelTab,
    model = D.models[t].name
  const sel = (tbl, m) => tbl.find((r) => r.task === t && r.model === m)
  const dev = sel(D.development, model),
    score = sel(D.scores, model),
    base = sel(D.scores, 'hold')
  const regression = t === 'count' || t === 'chla'
  const cases = D.outcomes.filter((d) => {
    const r = byKey[keyOf(d)]
    return t === 'cells' ? d.entry : d.state_t7 > r.state_asof
  })
  const rowItems = D.groups.filter((r) => r.model === model && r.task === t)
  const metricCard = (label, val, desc) =>
    `<div><span>${label}</span><strong>${val}</strong><small>${desc}</small></div>`
  const scoreNote = {
    up: '상향 점수 0.20 이상을 신호로 정했습니다. 경계 단계는 추가 상향이 없습니다.',
    stage:
      '세 등급 F1을 지점별로 평균한 뒤 지점에 같은 가중치를 줬습니다. 현재 단계 유지가 개발 기간에서 가장 높았습니다.',
    cells:
      '월요일 발행 5~9일 뒤의 채수 결과로 세 구간을 확인했습니다. 고농도 판정은 1만 세포/mL 이상입니다.',
    count: '실측 세포수에 1을 더하고 자연로그를 취했습니다. 평균 절대 오차는 작을수록 좋습니다.',
    chla: '다음 시료의 클로로필-a 예측값과 실측값 차이의 절댓값을 평균했습니다. 작을수록 좋습니다.',
  }[t]
  const cols = [
    '지점',
    '평가 수',
    ...(regression ? ['MAE', 'RMSE', '평균 편향'] : ['적중 / 사건', '오탐', '미탐', '오탐률']),
  ]
  const metrics = regression
    ? `<dl class="facts">${pair('선정 모델의 MAE', dec(score.mae))}${pair('유지 기준의 MAE', dec(base.mae))}${pair('선정 모델의 RMSE', dec(score.rmse))}${pair('평균 편향', dec(score.bias))}</dl><p class="caption">모두 ${taskUnits[t]} 단위입니다. 편향은 예측에서 실제를 뺀 값의 평균입니다.</p>`
    : `<div class="matrix">${[
        ['적중', score.tp, 'green'],
        ['미탐', score.fn, 'red'],
        ['오탐', score.fp, 'orange'],
        ['비사건 적중', score.tn, 'blue'],
      ]
        .map(([n, v, c]) => `<div class="${c}"><span>${n}</span><b>${v}</b></div>`)
        .join('')}</div>
 <dl>${pair('실제 사건 중 적중', score.tp + ' / ' + score.positive + ' · ' + per(score.recall))}${pair('신호 중 적중', score.tp + score.fp === 0 ? '신호 없음' : score.tp + ' / ' + (score.tp + score.fp) + ' · ' + per(score.precision))}
 ${pair('비사건 중 오탐', score.fp + ' / ' + (score.fp + score.tn) + ' · ' + per(score.fpr))}</dl>`
  const warning = {
    stage: [
      '변화를 놓치는 기준선',
      '147개 지점·주 중 136건의 단계를 맞혔지만 상향 5건은 모두 놓쳤습니다. 별도의 상향 점수를 함께 확인합니다.',
    ],
    up: [
      '자동 통보 보류 · 오탐률 9.9%',
      '개발 기준 5%를 넘었습니다. 오탐 14건 모두 관심 단계에서 나왔습니다. 실제 상향 5건은 모두 발행 당일 18시 발효였습니다.',
    ],
    cells: [
      '고농도 오탐률 11.8%',
      '개발 기준 8%를 넘었습니다. 고농도 21건 중 13건을 맞혔고 최근값 유지는 15건을 맞혔습니다. 고농도 신규 진입은 3건 중 1건을 포착했습니다.',
    ],
    count: [
      '단위에 주의하세요.',
      '로그 오차는 세포 수의 절대 차이와 다릅니다. 급증 구간의 큰 오차와 관측 공백을 함께 확인합니다.',
    ],
    chla: [
      '보조 지표로만 활용합니다.',
      '정답이 있는 72건으로 계산했습니다. 약품 투입량, 비용 또는 환경 효과는 이 자료로 판단할 수 없습니다.',
    ],
  }[t]
  return `<section class="card verify-card">
 <div class="card-title"><h2>과제별 성능</h2>${segment(Object.entries(taskNames), t, 'validationTab', '평가 과제')}</div>
 <div class="metric-grid">
 ${metricCard('선정 방식', modelNames[t], model)}
 ${metricCard('개발 · 2022~2025', dec(primaryScore(dev)), headline(t) + ' · ' + dev.n + '건')}
 ${metricCard('평가 · 2026', dec(primaryScore(score)), headline(t) + ' · ' + score.n + '건')}
 ${metricCard('2026 유지 기준', dec(primaryScore(base)), t === 'up' ? '항상 비상향' : t === 'stage' ? '현재 단계 유지' : '최근 공개값 유지')}
 </div><p class="caption">${scoreNote}</p></section>
 <div class="compare-grid"><section class="card"><div class="card-title"><h2>${regression ? '오차 크기' : t === 'cells' ? '고농도 판정' : '상향 판정'}</h2><span class="caption push">2026년 · ${score.n}건</span></div>${metrics}</section>
 <section class="card"><h2>지점별 결과</h2><div class="table-frame"><table class="verify-table"><thead><tr>${cols.map((n) => `<th>${n}</th>`).join('')}</tr></thead><tbody>${rowItems.map((r) => `<tr>${[r.group, r.n, ...(regression ? [dec(r.mae), dec(r.rmse), dec(r.bias)] : [r.tp + ' / ' + r.positive, r.fp, r.fn, per(r.fpr)])].map((v) => `<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
 ${banner(...warning, 'orange')}<p class="caption">전체 고정 예측을 평가했습니다. 시연의 보류 조건을 적용하기 전 수치입니다. 정답이 없는 행은 과제별로 제외합니다.</p></section></div>
 ${
   regression
     ? ''
     : `<section class="card event-card"><h2>${t === 'cells' ? '실측 고농도 신규 진입' : '실제 상향'} 사례</h2><p class="caption">각 사례를 눌러 발행 당시 예측과 사후 결과를 비교하세요.</p><div class="row chips">${cases
         .map((d) => {
           const r = byKey[keyOf(d)],
             hit = t === 'up' ? r.up === 1 : t === 'cells' ? r.cells === 2 : r.stage > r.state_asof
           return btn(
             md(d.issue_at) + ' ' + d.site_id + ' ' + (hit ? '적중' : '미탐'),
             hit ? 'circle-check' : 'circle-alert',
             'actualCase',
             keyOf(d),
             'small',
           )
         })
         .join('')}</div></section>`
 }
 <section class="card methods"><h2>비교와 검증 원칙</h2><p>2017년부터 직전 해까지 학습하고 2022~2025년을 해마다 순서대로 검증했습니다. 과제별 모델과 입력 조합을 합쳐 167개를 비교했습니다. 랜덤 포레스트, 부스팅, 선형 모델, LSTM·GRU 등을 포함했습니다.</p>
 <p>개발 기간의 오탐 한도 안에서 상향은 재현율에 더 큰 비중을 둔 F2를, 농도 구간은 지점 평균 F1을 비교했습니다. 모델과 임계값을 고정한 후 2026년을 평가했습니다. 사건이 5개 지점·주에 불과해 미래 성능을 보장할 수 없습니다.</p>
 <div class="tools">${btn('후보 비교', 'chart-column', 'research', 'models', 'primary')}${btn('관측 공백과 상관', 'chart-spline', 'research', 'stats')}${btn('점검 업무량 비교', 'clipboard-list', 'research', 'workload')}${btn('성능표 CSV', 'download', 'exportScores')}${btn('기준 및 출처', 'circle-help', 'guide')}</div></section>`
}
Object.assign(A, {
  validationTab: (v) => {
    S.modelTab = v
    paint()
  },
  actualCase: (id) => detail(id, 'after'),
  exportScores: () =>
    csv('AQUA-I_모델검증', [
      [
        '기간',
        '과제',
        '모델',
        '분모',
        '주 지표',
        '점수',
        '실제 양성',
        '적중',
        '오탐',
        '미탐',
        '오탐률',
      ],
      ...['개발', '2026'].flatMap((p, i) =>
        (i ? D.scores : D.development).map((r) => [
          p,
          taskNames[r.task],
          r.model,
          r.n,
          headline(r.task),
          dec(primaryScore(r)),
          r.positive,
          r.tp,
          r.fp,
          r.fn,
          r.fpr,
        ]),
      ),
    ]),
})
