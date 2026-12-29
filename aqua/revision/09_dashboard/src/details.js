const boardURL = (id, kind = 715) =>
  `https://www.mcee.go.kr/gg/web/board/read.do?boardId=${Number(id)}&boardMasterId=${kind}&menuId=${kind === 715 ? 10141 : 2290}`
const sourceLink = (r) => link('금강청 현황표 ' + r.source_id, boardURL(r.source_id))
const modelNames = {
  up: '랜덤 포레스트',
  stage: '현재 단계 유지',
  cells: 'LightGBM',
  count: '릿지 회귀',
  chla: 'ExtraTrees',
}
const taskNames = {
  stage: '공식 단계',
  up: '공식 상향',
  cells: '실측 구간',
  count: '로그 세포수',
  chla: '클로로필-a',
}
const taskUnits = { up: '점수', cells: '점수', count: 'ln(1+세포/mL)', chla: 'mg/m³' }
function banner(title, text, tone = 'blue') {
  return `<div class="banner ${tone}">${icon(tone === 'orange' || tone === 'red' ? 'circle-alert' : 'info', 19)}<div><b>${title}</b><p>${text}</p></div></div>`
}
function currentFacts(r) {
  return `<dl class="facts">${pair('공식 단계', stageMark(r.state_asof))}${pair('최근 채수일', dots(r.sample_date) + ' · ' + r.cells_age_days + '일 전')}
 ${pair('현황표 게시일', dots(r.cells_available_at))}
 ${pair('유해남조류', num(r.cells_last) + ' 세포/mL')}
 ${pair('현장 수온', num(r.water_temp_last) + ' ℃ · ' + r.water_temp_age_days + '일 전')}
 ${pair('클로로필-a', num(r.chla_last) + ' mg/m³ · ' + r.chla_age_days + '일 전')}</dl>`
}
function bandBars(r) {
  return `<div class="band-bars">${[r.band_low, r.band_mid, r.band_high].map((n, k) => `<div class="bar-line ${bandColors[k]}">${dot(bandColors[k])}<span>${ranges[k]}</span><div class="track"><i style="width:${per(n, 4)}"></i></div><b>${dec(n)}</b></div>`).join('')}</div>`
}
function issueDetail(r) {
  const [label, owner, action, reason] = actionInfo[r.action]
  return `${r.defer ? banner('예측 보류 · 최근 채수 ' + r.cells_age_days + '일 경과', '아래는 마지막 공개 기록입니다. 현재 상태를 대표할 수 없어 모델 신호와 실측 예측을 숨겼습니다.', 'orange') : ''}
 <div class="detail-grid"><section><h3>발행 당시 공개 기록</h3>${currentFacts(r)}<div class="source">${sourceLink(r)}</div></section>
 <section><h3>${md(r.target)} 00시 직전 목표</h3>
 <dl class="facts">${pair('공식 단계', r.defer ? '보류' : stateNames[r.stage] + ' 유지')}
 ${pair('별도 상향 점수', r.defer ? '보류' : r.state_asof === 2 ? '경계 · 추가 상향 없음' : dec(r.rise_score) + ' / 1')}
 ${pair('약 7일 뒤 채수', r.defer ? '보류' : ranges[r.cells] + ' 세포/mL')}
 ${pair('로그 세포수', r.defer ? '보류' : dec(r.count, 2) + ' ln(1+세포/mL)')}
 ${pair('클로로필-a', r.defer ? '보류' : num(r.chla) + ' mg/m³')}</dl>
 ${r.defer ? '' : `<p class="caption">공식 단계는 유지 기준을 따릅니다. 상향은 별도 모델로 점검합니다.</p>`}</section></div>
 ${decisionComparison(r)}
 ${!r.defer ? `<h3>약 7일 뒤 채수 구간별 점수 <small>세포/mL</small></h3>${bandBars(r)}<p class="caption">발행 5~9일 뒤 채수 중 7일에 가장 가까운 날을 평가합니다. 동률이면 앞선 날짜를 씁니다. 점수는 발생 확률과 다릅니다.</p>` : ''}
 ${banner(owner + ' · ' + label, action + ' ' + reason, tags[r.action])}
 ${r.official ? '<p class="caption">발령 중인 지점입니다. 점검 상태와 관계없이 공식 공지를 우선 확인합니다.</p>' : ''}`
}
function explanation(r, task) {
  if (r.defer)
    return banner(
      '공개 시료가 오래돼 예측과 설명을 보류했습니다.',
      '14일 이내 시료를 확보한 주차를 선택하세요. 공식 단계 기록은 발행 당시 화면에서 볼 수 있습니다.',
      'orange',
    )
  const data = D.explanations[keyOf(r)][task]
  const val = { up: r.rise_score, cells: r.band_high, count: r.count, chla: r.chla }[task]
  const entries = Object.entries(data.parts).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
  const top = Math.max(...entries.map((a) => Math.abs(a[1]))) || 1
  const subtitle = {
    up: '현재보다 공식 단계가 높아질 점수',
    cells: '1만 세포/mL 이상 구간의 점수',
    count: '약 7일 뒤 채수 로그 세포수 예측',
    chla: '약 7일 뒤 채수 클로로필-a 예측',
  }[task]
  const choices = [
    ['up', '상향'],
    ['cells', '고농도'],
    ['count', '세포수'],
    ['chla', '클로로필-a'],
  ]
  return `<div class="row">${segment(choices, task, 'xai', '설명할 예측')}${mark(modelNames[task])}</div>
 ${
   task === 'up' && r.state_asof === 2
     ? banner(
         '현재 단계가 경계입니다.',
         '이번 연구의 세 단계 중 가장 높은 단계여서 상향 점수를 0으로 고정합니다.',
       )
     : `
 <div class="score-formula"><div>학습 배경값<b>${dec(data.base)}</b></div><i>+</i><div>기여 합계<b>${dec(val - data.base)}</b></div><i>=</i><div>모델 출력<b>${dec(val)}</b></div></div>
 <h3>${subtitle} <small>${taskUnits[task]}</small></h3>
 <div class="impact">${entries.map(([k, v]) => `<div class="impact-row ${v >= 0 ? 'orange' : 'blue'}"><span>${k}</span><div><i style="width:${(Math.abs(v) / top) * 48}%;${v < 0 ? 'right' : 'left'}:50%"></i></div><b>${v >= 0 ? '+' : ''}${dec(v, 4)}</b></div>`).join('')}
 <div class="impact-axis"><span>← 낮춤</span><span>높임 →</span></div></div>
 <p class="caption">그룹 SHAP으로 계산했습니다. 2017~2025년 학습 적격 자료에서 시드 1729로 뽑은 24행을 기준으로 각 변수 묶음이 출력을 얼마나 올리거나 낮췄는지 나타냅니다. 표시값은 반올림했습니다.</p>`
 }
 ${banner('설명값을 읽을 때', '고농도 점수의 평균 절대 기여도 1위는 시드 1729에서 세포수·경과일, 1730에서 계절이었습니다. 예측에 미친 영향만 해석하고 실제 수질 변화의 원인으로 단정하지 않습니다.')}`
}
function outcome(r) {
  const d = truth[keyOf(r)]
  const raised = d.state_t7 > r.state_asof
  const flag = r.defer
    ? '자료 보류'
    : raised
      ? r.rise
        ? '상향 적중'
        : '상향 놓침'
      : r.rise
        ? '상향 오탐'
        : '비상향 적중'
  const match =
    d.target_band == null
      ? '정답 없음'
      : r.defer
        ? '보류'
        : r.cells === d.target_band
          ? '구간 일치'
          : '구간 불일치'
  return `${banner('사후 대조 전용', '아래 결과는 해당 월요일의 점검 순서와 예측에 사용하지 않았습니다.', 'blue')}
 <div class="detail-grid"><section><h3>공식 단계 대조</h3><dl class="facts">
 ${pair('발행 당시', stateNames[r.state_asof])}
 ${pair('다음 월요일 직전', stageMark(d.state_t7))}
 ${pair('상향 판정', mark(flag, r.defer ? 'gray' : raised === r.rise ? 'green' : 'red'))}
 ${pair('단순 규칙', r.defer ? '보류' : r.simple === raised ? (raised ? '상향 적중' : '비상향 적중') : raised ? '상향 놓침' : '상향 오탐')}
 ${raised ? pair('발효까지', d.notice_hours + '시간') + pair('실제 발효', dots(d.change_date) + ' ' + d.hour_kst + '시') + pair('문서상 배포', dots(d.distributed)) + pair('게시판 등록', dots(d.registered)) : ''}
 ${d.board_id ? pair('발령문', link('금강청 ' + d.board_id, boardURL(d.board_id, 237))) : ''}
 </dl></section>
 <section><h3>약 7일 뒤 채수 대조</h3><dl class="facts">
 ${pair('채수일', dots(d.target_sample_date))}
 ${pair('현황표 게시', d.target_source ? link(dots(d.published), boardURL(d.target_source)) : '확인 불가')}
 ${pair('세포수', d.target_cells == null ? '확인 불가' : num(d.target_cells) + ' 세포/mL')}
 ${pair('실측 구간', ranges[d.target_band] ?? '확인 불가')}
 ${pair('예측 대조', mark(match, d.target_band == null || r.defer ? 'gray' : d.target_band === r.cells ? 'green' : 'orange'))}
 ${pair('클로로필-a', d.target_chla == null ? '확인 불가' : num(d.target_chla) + ' mg/m³')}
 </dl></section></div>
 ${caseEvidence(r, d)}
 ${d.board_id === 1893050 ? banner('배포일과 발효일이 다른 사례', '추동 경계 발령문은 9월 22일에 배포됐고, 본문에는 9월 21일 18시 발효로 기록돼 있습니다. 발효 시각을 기준으로 대조했습니다.') : ''}
 <p class="caption">현황표에서 확인할 수 없는 시료는 실측 평가에서 제외합니다. 실제 미채수 여부는 원문 근거가 필요합니다. 발효까지의 시간은 발행일 00시부터 해당 발효 시각까지의 차이입니다.</p>`
}
let openCase = '',
  openTab = 'issue'
function detail(id, tab = 'issue', task = 'up') {
  const r = byKey[id]
  if (!r) return
  openCase = id
  openTab = tab
  const tabs = [
    ['issue', '발행 당시'],
    ['why', '예측 근거'],
    ['after', '사후 결과'],
  ]
  const pos = weeks.indexOf(r.issue_at)
  const body = tab === 'issue' ? issueDetail(r) : tab === 'why' ? explanation(r, task) : outcome(r)
  modal(
    `${r.site_id} 지점 <small>${siteInfo(r.site_id).g_code}</small>`,
    `
 <div class="detail-top"><div class="row">${ib('chevron-left', '이 지점 이전 주', 'detailStep', '-1', pos === 0 ? 'disabled' : '')}<b>${dots(r.issue_at)}</b>${ib('chevron-right', '이 지점 다음 주', 'detailStep', '1', pos === weeks.length - 1 ? 'disabled' : '')}</div>${statusMark(r)}</div>
 ${segment(tabs, tab, 'detailTab', '지점 정보')}
 <div class="detail-content">${body}</div>
 <div class="modal-actions">${btn('관측 추이', 'chart-spline', 'related', 'trend')}${btn('점검표 작성', 'file-pen-line', 'related', 'write', 'primary')}</div>`,
    'case',
  )
}
Object.assign(A, {
  detail: (id) => detail(id),
  detailTab: (v) => detail(openCase, v),
  detailStep: (v) => {
    const r = byKey[openCase]
    detail(r.site_id + weeks[weeks.indexOf(r.issue_at) + Number(v)], openTab)
  },
  xai: (v) => detail(openCase, 'why', v),
  related: (page) => {
    const r = byKey[openCase]
    go(page, { site: r.site_id, day: r.issue_at, rowsMode: 'all' })
  },
})
