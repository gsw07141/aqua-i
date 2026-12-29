const candidateNames = (code) => {
  const [alg, pack, bal] = code.split('_')
  const family =
    {
      hold: '최근값 유지',
      linear: '선형 모델',
      rf: '랜덤 포레스트',
      extra: 'ExtraTrees',
      xgb: 'XGBoost',
      lgb: 'LightGBM',
    }[alg] || alg
  const input = {
    recent: '최근 관측',
    season: '계절',
    history: '전체 이력',
    water: '수질',
    full: '통합 변수',
  }[pack]
  return [family, input, bal ? '가중' : ''].filter(Boolean).join(' · ')
}
function rankTable(t, show = 'short') {
  const all = D.leaders.filter((r) => r.task === t)
  const rows = all.filter((r, k) => show === 'all' || k < 4 || ['GRU', 'LSTM', 'hold'].includes(r.model))
  const reg = ['count', 'chla'].includes(t)
  const metric = reg ? 'MAE' : t === 'up' ? 'F2' : 'F1'
  return `<div class="row rank-top">${selectBox('비교할 과제', 'checkTask', Object.entries(taskNames), t)}
 ${segment(
   [
     ['short', '주요 후보'],
     ['all', '전체 ' + all.length + '개'],
   ],
   show,
   'showRank',
   '모델 표시',
 )}</div>
 <p class="caption">2022~2025년 과거 순차 검증 · 공통 표본 ${all[0].n}건 · ${headline(t)} ${reg ? '낮은 순' : '높은 순'} · 개발 한도 충족 우선</p>
 <div class="rank-table">${rows
   .map((r) => {
     const chosen = r.model === D.models[t].name
     const f = primaryScore(r)
     return `<div class="model-row ${chosen ? 'chosen' : ''}" title="${r.model}"><div><div><b>${candidateNames(r.model)}</b> ${chosen ? mark('선정') : r.within_limit ? '' : mark('한도 초과', 'orange')}</div>
   <small>${reg ? r.model : t === 'up' ? '임계값 ' + dec(r.threshold, 2) + ' · 적중 ' + r.tp + ' · 오탐 ' + r.fp : '적중 ' + r.tp + ' · 오탐 ' + r.fp + ' · 오탐률 ' + per(r.fpr)}</small></div>
   <div class="track"><i style="width:${per(f / (reg ? Math.max(...all.map(primaryScore)) : 1), 3)}"></i></div>
   <strong><small>${metric}</small> ${dec(f)}</strong></div>`
   })
   .join('')}</div>
 <p class="caption">같은 과제에서 변수 묶음과 모델을 바꿔 비교했습니다. 적중은 상향 또는 1만 이상 세포/mL 판정입니다. 가중은 학습 당시 드문 등급에 더 큰 비중을 둔 설정입니다. LSTM과 GRU는 주간 입력 4개와 시드 3개를 사용했습니다.</p>`
}
let rankMode = 'short',
  rankTask = 'up'
function showMethods(section) {
  const tabs = [
    ['models', '후보 비교'],
    ['stats', '자료 분석'],
    ['workload', '점검 업무량'],
  ]
  const body = {
    models: () => rankTable(rankTask, rankMode),
    stats: researchStats,
    workload: impactPanel,
  }
  modal(
    '분석 근거',
    `${segment(tabs, section, 'researchArea', '근거 영역')}<div id="research-body" class="${section}">${body[section]()}</div>`,
    'research',
  )
  if (section === 'workload') impactResult()
}
function researchStats() {
  return `<h3>월별 약 7일 뒤 채수 정답 확보율</h3><p class="caption">2022~2025년 · 발행 615건 중 실측 정답 296건 · 월을 누르면 분모와 사건 수가 표시됩니다.</p>
 <div class="month-bars">${D.coverage.map((o) => `<button ${act('monthInfo', o.month)} aria-pressed="${o.month === 8}"><b>${per(o.coverage, 0)}</b><span><i style="height:${per(o.coverage, 3)}"></i></span>${o.month}월</button>`).join('')}</div>
 <div id="month-info">${monthInfo(8)}</div>
 <h3>약 7일 뒤 채수 세포수와의 순위상관</h3>
 <p class="caption">2017~2025년 · 최근 관측이 있는 공통 567건에서 지점·연도·월 차이를 보정했습니다.</p>
 <div class="table-frame"><table class="verify-table"><thead><tr><th>입력</th><th>단순</th><th>보정</th><th>8주 블록 범위</th></tr></thead><tbody>
 ${D.rank.map((c) => `<tr><td>${c.label}</td><td>${dec(c.spearman)}</td><td><strong>${dec(c.adjusted)}</strong></td><td>${dec(c.low8)} ~ ${dec(c.high8)}</td></tr>`).join('')}</tbody></table></div>
 <p class="caption">같은 주 세 지점을 묶어 달력 8주씩 1,500회 복원추출한 2.5~97.5백분위입니다. 기온·유입량은 최초 공개시각이 불명확해 모델 입력에서 제외했습니다. 상관으로 인과관계를 판단할 수 없습니다.</p>`
}
function monthInfo(month) {
  const m = D.coverage[month - 1]
  return banner(
    month + '월 · ' + m.measured + ' / ' + m.calendar + '건 확보',
    `공식 상향 ${m.up}건 · ${m.measured ? '실측 1만 이상 ' + m.high + '건' : '채수 결과 미확보'}`,
  )
}
function impactPanel() {
  return `<h3>확인 항목을 고르면 점검 건수가 어떻게 달라질까요?</h3>
 <p class="caption">2026년 49주 기록에서 같은 지점·같은 주를 한 번만 셉니다. 아래 조건은 비교용이며 실제 점검표를 바꾸지 않습니다.</p>
 <div id="policies" class="row">${[
   ['official', '기존 발령'],
   ['rise', '상향 신호'],
   ['high', '고농도 예측'],
   ['simple', '단순 규칙'],
   ['defer', '자료 보류'],
 ]
   .map(
     ([id, label]) =>
       `<label><input type="checkbox" value="${id}" ${['defer', 'simple'].includes(id) ? '' : 'checked'}>${label}</label>`,
   )
   .join('')}</div>
 <div id="job-result" aria-live="polite"></div>
 ${banner('같은 점검 대상을 고른 두 방법', '기존 발령 52건에 모델 신호 또는 단순 규칙을 더하면 각각 55건입니다. 지점·날짜가 다른 건은 0건입니다. 자료 보류까지 모두 확인하면 133건입니다.')}
 ${banner('운영 판단의 한계', '건수는 점검 후보를 계산한 값입니다. 실제 소요 시간과 비용, 약품비, 탄소 절감량을 뜻하지 않습니다. 자료를 보류한 경우에도 공식 공지를 우선 확인합니다.', 'orange')}`
}
function impactResult() {
  const selected = $$('#policies input:checked').map((x) => x.value)
  const included = D.rows.filter((r) => selected.some((k) => r[k]))
  const total = included.length
  const weeksWith = new Set(included.map((r) => r.issue_at)).size
  const extra = count(included, (r) => !r.official)
  $('#job-result').innerHTML =
    `<div class="score-formula"><div>확인 후보<b>${total}건</b></div><div>해당 주차<b>${weeksWith}주</b></div><div>미발령 중<b>${extra}건</b></div></div>
 <div class="jobs">${sites
   .map((s, k) => {
     const n = count(included, (r) => r.site_id === s)
     return `<div class="bar-line"><span>${s}</span><div class="track"><i style="background:${chartColors[k]};width:${per(n / 49, 3)}"></i></div><b>${n} / 49</b></div>`
   })
   .join('')}</div>
 <p>선택한 조건을 만족하는 ${total}건 중 ${total - extra}건은 이미 관심 또는 경계가 발효 중입니다.</p>`
}
document.addEventListener('change', (e) => {
  if (e.target.id === 'checkTask') {
    rankTask = e.target.value
    $('#research-body').innerHTML = rankTable(rankTask, rankMode)
    $('#checkTask').focus()
  }
  if (e.target.closest('#policies')) impactResult()
})
Object.assign(A, {
  research: (v) => {
    rankTask = S.modelTab
    rankMode = 'short'
    showMethods(v)
  },
  researchArea: showMethods,
  showRank: (v) => {
    rankMode = v
    $('#research-body').innerHTML = rankTable(rankTask, v)
  },
  monthInfo: (v) => {
    $('#month-info').innerHTML = monthInfo(Number(v))
    $$('.month-bars button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === v))
  },
})
