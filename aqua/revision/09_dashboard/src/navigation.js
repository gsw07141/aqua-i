const scenarios = [
  ['회남', '2026-07-20', '경계 발효'],
  ['문의', '2026-08-03', '상향 포착'],
  ['추동', '2026-08-03', '상향 포착'],
  ['문의', '2026-08-10', '연속 오탐'],
  ['문의', '2026-09-21', '반복 오탐'],
  ['문의', '2026-10-05', '공개 공백'],
  ['문의', '2026-10-12', '놓친 상향'],
  ['추동', '2026-01-05', '겨울 보류'],
]
function scenarioChips() {
  return scenarios
    .map(([site, day, label]) =>
      btn(`${md(day)} ${site} · ${label}`, '', 'scenario', site + day, 'small'),
    )
    .join('')
}
function showCalendar() {
  const grid = Array.from({ length: 12 }, (_, j) => {
    const month = weeks.filter((w) => Number(w.slice(5, 7)) === j + 1)
    return `<div class="month"><b>${j + 1}월</b>${month.map((w) => `<button ${act('date', w)} aria-pressed="${S.day === w}" aria-label="${dots(w)} 월요일">${Number(w.slice(8))}</button>`).join('')}</div>`
  }).join('')
  modal(
    '2026년 발행일 선택',
    `<p class="caption">월요일 00시 KST 기준 · 1월 5일부터 12월 7일까지 49주</p>
 <div class="calendar-grid">${grid}</div><h3>사례로 이동</h3><div class="row chips">${scenarioChips()}</div>`,
    'calendar',
    '[aria-pressed="true"]',
  )
}
function guide() {
  modal(
    '판정 기준 및 출처',
    `<div class="guide-stack">
 ${banner('2026년 과거 자료를 재생합니다.', '공식 발령과 모델 신호를 구분해 주세요. 실시간 자료나 자동 통보를 제공하지 않습니다.')}
 <section><h3>첫 시연은 이렇게 진행하세요</h3>
 <ol><li>8월 3일 문의의 <b>발행 당시</b> 탭에서 채수일과 게시일을 확인합니다.</li>
 <li><b>예측 근거</b>에서 점수를 높인 변수를 보고 <b>사후 결과</b>에서 실제 발효 시차를 대조합니다.</li>
 <li>오탐·미탐과 자료 보류 사례까지 확인한 뒤 <b>점검표 작성</b>에서 기록을 저장합니다.</li></ol>
 <div class="row chips">${scenarioChips()}</div></section>
 <section><h3>점검 신호와 보류 기준</h3><dl class="guide-list">
 ${pair('공식 단계', '일요일 말에 유효한 미발령·관심·경계를 복원했습니다. 다음 월요일 직전 단계는 현재 단계 유지 방식으로 예측합니다.')}
 ${pair('최근 관측', '발행 이전에 게시됐고 채수 후 14일 이내인 현황표입니다. 이전 시료는 보류로 표시합니다.')}
 ${pair('상향 신호', '랜덤 포레스트의 상향 점수가 0.20 이상이면 표시합니다. 이미 경계인 경우 상향은 없습니다.')}
 ${pair('고농도 예측', '5~9일 뒤 채수에서 1만 세포/mL 이상이 가장 높은 점수를 받은 경우입니다. 한 번의 측정값과 공식 단계는 다릅니다.')}
 ${pair('단순 규칙', '14일 이내 공개 세포수가 미발령 중 1천 이상, 관심 중 1만 이상이면 점검합니다. 연속 관측·독소 등 공식 요건과 구분합니다.')}
 ${pair('확인 불가', '현황표에서 확인되지 않은 값입니다. 발령문으로만 확인한 값은 사후 결과에 따로 표시합니다. 미채수로 단정하지 않습니다.')}
 ${pair('점검 순서', '보류를 별도로 관리하며 두 신호, 상향, 고농도, 발령 확인, 정기 확인으로 정렬합니다. 같은 등급과 점수에는 공동 순위를 표시하고 이름순으로 나열합니다. 공식 발령문이 우선입니다.')}
 </dl></section>
 <section><h3>확인한 한계</h3><p>2026년 상향 5건 중 4건을 포착했고 오탐은 14건이었습니다. 단순 규칙은 같은 4건을 포착하고 1건을 오탐했습니다. 5건 모두 발행 당일 18시 발효였습니다. 7일 전 경고로 해석할 수 없습니다. 과거 공표 시각이 불완전해 발행 당시 공식 단계가 알려져 있었다고 가정했습니다.</p>
 ${btn('검증표 열기', 'chart-no-axes-combined', 'page', 'validation', 'small')}</section>
 <section><h3>자료와 저작권</h3><p>대청호 문의·추동·회남, 2017~2025년 학습 이력과 2026년 후향 평가입니다. 개별 지점 번호와 좌표의 과거 유효기간은 미확인입니다. 원문 링크는 인터넷 연결이 필요합니다.</p>
 <ul><li>${link('금강유역환경청 조류 현황표', 'https://mcee.go.kr/gg/web/board/list.do?boardMasterId=715&menuId=10141')} · ${link('발령문', 'https://mcee.go.kr/gg/web/board/list.do?boardMasterId=237&menuId=2290')}</li>
 <li>${link('조류경보제 운영 매뉴얼', 'https://www.water.or.kr/upload/board/2026/04/20260416110044_1.pdf')} · 2024년까지의 기간과 지점 위치를 대조했습니다.</li>
 <li>${link('OpenFreeMap', 'https://openfreemap.org/')} · ${link('© OpenMapTiles', 'https://openmaptiles.org/')} · ${link('© OpenStreetMap contributors', 'https://www.openstreetmap.org/copyright')} · ODbL 1.0. 2026.12.27 벡터 자료를 잘라 경계를 단순화했습니다.</li>
 <li>아이콘 Lucide · 글꼴 Aqua Review KR은 Pretendard GOV의 일부 글자를 담았습니다.</li>
 <li>${link('화면 구성 참고 저장소', 'https://github.com/junseong00/mujeok-hanbat-02')}</li></ul>
 <details><summary>라이선스 원문</summary><pre>${esc($('#license').textContent)}</pre></details></section>
 <p class="caption">점검 기록은 이 브라우저에만 저장됩니다. 개인정보를 입력하지 마세요. 브라우저 데이터 삭제 또는 파일 위치 변경 시 기록을 찾지 못할 수 있습니다.</p></div>`,
    'guide',
  )
}
let searchRows = [],
  searchIdx = 0
function getSearch(query) {
  const normalize = (s) => s.toLocaleLowerCase('ko').replace(/[.\-/: ]/g, '')
  const parts = query.trim().split(/\s+/).map(normalize).filter(Boolean)
  const data = [
    ...sites.map((site) => [
      site + ' 지점',
      siteInfo(site).g_code + ' · ' + dots(S.day),
      'detail',
      site + S.day,
      'map-pin',
    ]),
    ...pages.map(([id, label, , ico, subtitle]) => [label, subtitle, 'page', id, ico]),
    ...scenarios.map(([site, d, label]) => [
      label + ' 사례',
      site + ' · ' + dots(d),
      'scenario',
      site + d,
      'presentation',
    ]),
    ...D.rows
      .slice()
      .reverse()
      .map((r) => [
        r.site_id + ' · ' + dots(r.issue_at),
        siteInfo(r.site_id).g_code + ' · ' + actionInfo[r.action][0],
        'scenario',
        keyOf(r),
        'calendar-days',
      ]),
  ]
  searchRows = data.filter(([l, m]) => parts.every((w) => normalize(l + m).includes(w))).slice(0, 60)
  searchIdx = 0
  const el = $('#results')
  el.innerHTML = searchRows.length
    ? searchRows
        .map(
          ([l, m, action, v, ico], i) =>
            `<button role="option" id="opt-${i}" data-opt="${i}" ${act(action, v)} aria-selected="${i === 0}">${icon(ico)}<span><b>${esc(l)}</b><small>${esc(m)}</small></span>${icon('chevron-right', 17)}</button>`,
        )
        .join('')
    : empty('일치하는 주차, 지점 또는 메뉴가 없습니다.')
  el.scrollTop = 0
  if (searchRows.length) $('#q').setAttribute('aria-activedescendant', 'opt-0')
  else $('#q').removeAttribute('aria-activedescendant')
}
function find() {
  modal(
    '통합 검색',
    `<label class="search-input">${icon('search', 20)}<input id="q" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="true" aria-autocomplete="list" aria-controls="results" aria-label="검색어" placeholder="지점명, 지점 코드, 날짜, 메뉴 검색"></label>
 <div id="results" role="listbox" aria-label="검색 결과"></div>
 <div class="caption"><kbd>↑</kbd> <kbd>↓</kbd> 이동 &nbsp; <kbd>Enter</kbd> 선택 &nbsp; <kbd>Esc</kbd> 닫기</div>`,
    'searchbox',
    '#q',
  )
  getSearch('')
  $('#q').addEventListener('input', (e) => getSearch(e.target.value))
  $('#q').addEventListener('keydown', (e) => {
    if (e.isComposing || !searchRows.length) return
    if (e.key === 'Enter') {
      $('#opt-' + searchIdx).click()
      e.preventDefault()
      return
    }
    if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return
    e.preventDefault()
    $('#opt-' + searchIdx).setAttribute('aria-selected', 'false')
    searchIdx = (searchIdx + (e.key === 'ArrowDown' ? 1 : -1) + searchRows.length) % searchRows.length
    const target = $('#opt-' + searchIdx)
    target.setAttribute('aria-selected', 'true')
    target.scrollIntoView({ block: 'nearest' })
    $('#q').setAttribute('aria-activedescendant', target.id)
  })
}
Object.assign(A, {
  dates: showCalendar,
  date: changeDay,
  guide,
  find,
  scenario: (id) => {
    const r = byKey[id]
    go('overview', { day: r.issue_at, site: r.site_id, filter: 'all' })
    detail(id)
  },
})
