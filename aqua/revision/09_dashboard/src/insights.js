// The issue panel uses only issue-time fields. Retrospective material lives under outcome().
function decisionComparison(r) {
  const threshold =
    r.state_asof === 2
      ? '현재 경계라 추가 상향을 설정하지 않습니다.'
      : `현재 ${stateNames[r.state_asof]} 단계의 점검 기준은 ${r.state_asof === 0 ? '1,000' : '10,000'}세포/mL 이상입니다.`
  const note = r.defer
    ? '14일이 지난 기록으로는 두 방법 모두 판단을 보류합니다. 공식 공지는 계속 확인합니다.'
    : threshold + ' 단순 규칙은 한 번의 최근 관측을 비교하며 공식 발령 요건과 구분합니다.'
  const warning = r.disagree
    ? banner(
        '분류와 회귀의 결과가 다릅니다',
        `가중 분류는 고농도를 선택했습니다. 로그 회귀의 단순 환산값은 약 ${num(Math.round(Math.expm1(r.count)))}세포/mL로 1만 미만입니다. 회귀는 로그 오차를 줄이는 별도 과제입니다. 환산값을 원단위 평균으로 보거나 두 출력을 하나의 경보로 합치지 마세요.`,
        'orange',
      )
    : ''
  return `<section class="decision"><div class="decision-top"><h3>상향 신호 비교</h3>${mark(r.defer ? '판단 보류' : r.rise === r.simple ? '판단 일치' : '판단 다름', r.defer ? 'gray' : r.rise === r.simple ? 'blue' : 'orange')}</div>
 <div class="signal-pair"><div><small>단순 규칙 · 최근 농도</small><b>${ruleText(r)}</b></div><div><small>모델 · 랜덤 포레스트</small><b>${modelText(r)}</b></div><div><small>점검 순서</small><b>${rankText(r)}</b></div></div>
 <p class="caption">${note}${r.tied && !r.defer ? ' 같은 점수의 지점은 공동 순위이며 이름순으로 표시합니다.' : ''}</p></section>${warning}`
}
function caseEvidence(r, d) {
  const parts = []
  if (d.board_id === 1899320) {
    parts.push(
      banner(
        '공동 1위였지만 두 방법 모두 상향을 놓쳤습니다',
        '세 지점의 점수가 같아 이름순으로 문의가 먼저 표시됐습니다. 10월 6일과 12일의 고농도 관측은 10월 14일에 등록된 발령문에서 확인했습니다. 당시 현황표에 없어 예측 입력과 고정 평가에서 제외했습니다.',
        'red',
      ),
    )
  }
  if (d.press_board) {
    parts.push(
      banner(
        '발령문에서만 확인한 시료',
        `${dots(d.press_sample)} 채수 · ${num(d.press_cells)}세포/mL. ${dots(d.press_registered)}에 등록된 ${link('금강청 발령문', boardURL(d.press_board, 237))}에서 확인했습니다. 이 주의 고정 예측은 중간 구간이어서 고농도를 놓쳤습니다. 이 값은 민감도 분석에만 따로 넣었습니다.`,
        'orange',
      ),
    )
  } else if (d.target_cells == null) {
    parts.push(
      banner(
        '현재 자료에서 확인 불가',
        '해당 기간의 현황표에 유효한 채수 정답이 없습니다. 미채수 여부는 확인되지 않았습니다. 0세포/mL로 처리하지 않습니다.',
        'gray',
      ),
    )
  }
  if (d.press_disagree) {
    const refs = d.other_editions.map(
      (a) =>
        link(dots(a.registered) + ' 발령문', boardURL(a.board_id, 237)) +
        ' ' +
        num(a.press_cells) +
        '세포/mL',
    )
    parts.push(
      banner(
        '원문 숫자가 서로 다릅니다',
        `현황표는 ${num(d.target_cells)}세포/mL입니다. ${refs.join(' · ')}. 등급은 같아 기준 판본을 유지하고 수치 충돌은 따로 표시했습니다.`,
        'orange',
      ),
    )
  }
  if (d.earlier_day) {
    parts.push(
      banner(
        '채수일 선택 근거',
        `발행 뒤 더 이른 시료가 있습니다. ${dots(d.earlier_day)}에는 ${num(d.earlier_value)}세포/mL였고, 7일에 더 가까운 ${dots(d.target_sample_date)} 시료를 평가했습니다.${d.earlier_diff_high ? ' 두 날짜의 고농도 판정은 다릅니다.' : ''}`,
      ),
    )
  }
  if (d.run)
    parts.push(
      banner(
        '반복 오탐 · ' + d.run.length + '주 연속',
        `${r.site_id} 지점에서 ${md(d.run.start)}부터 ${md(d.run.end)}까지 모델이 매주 상향 신호를 냈지만 공식 단계는 유지됐습니다. 이번 주 단순 규칙은 ${r.simple ? '신호를 냈습니다.' : '신호가 없었습니다.'}`,
        'orange',
      ),
    )
  if (d.kind === 'entry')
    parts.push(
      banner(
        '고농도 신규 진입',
        '전주와 이번 주 목표 시료를 모두 확인했습니다. 1만 세포/mL 미만에서 이상으로 바뀐 사례입니다.',
      ),
    )
  if (r.defer && d.target_band === 2)
    parts.push(
      banner(
        '보류한 주에도 고농도가 확인됐습니다',
        '보류는 입력이 오래됐다는 뜻입니다. 담당자가 관측 공백과 공식 발표를 따로 확인해야 합니다.',
        'orange',
      ),
    )
  return parts.join('')
}
const scopeLabel = {
  all: '전체',
  shown: '표시',
  deferred_raw: '보류한 주',
  possible: '상향 가능',
  attention: '관심',
}
const methodLabel = { model: '모델', rule14: '단순 규칙', hold: '최근값 유지' }
function scopePanel(task) {
  if (task === 'stage')
    return `<section class="card review-summary"><h2>상태와 발효 시각은 다릅니다</h2><p>다음 월요일 직전의 상태를 유지로 예측해 136/147건을 맞혔습니다. 실제 상향 5건은 한 건도 잡지 못했습니다. 별도 상향 모델이 적중한 4건도 모두 당일 18시에 발효됐습니다.</p>${btn('상향 신호 비교', 'arrow-right', 'validationTab', 'up', 'small')}</section>`
  if (['count', 'chla'].includes(task)) {
    const reg = D.recheck.regression.filter((r) => r.task === task)
    const labels = [
      ['all', '전체'],
      ['shown', '표시'],
      ['deferred_raw', '보류한 주'],
      ['high', '실제 고농도'],
    ]
    return `<section class="card review-summary"><div class="card-title"><h2>회귀 오차와 계절 기준</h2>${mark('사후 비교')}</div>
 <p class="caption">평균 절대 오차 · ${taskUnits[task]} · 낮을수록 좋습니다. 중앙값은 과거 학습 기간의 같은 지점과 발행 월에서 구했습니다.</p>
 <div class="table-frame" role="region" aria-label="회귀 오차 비교" tabindex="0"><table><thead><tr><th>범위</th><th>실측</th><th>모델</th><th>최근값 유지</th><th>지점·월 중앙값</th></tr></thead>
 <tbody>${labels
   .map(([code, name]) => {
     const data = reg.filter((r) => r.scope === code)
     return `<tr><td>${name}</td><td>${data[0].n}건</td>${['pred', 'hold', 'median'].map((m) => `<td>${dec(data.find((r) => r.method === m).mae)}</td>`).join('')}</tr>`
   })
   .join('')}</tbody></table></div>
 ${task === 'count' ? banner('실제 고농도 21건을 모두 낮게 예측했습니다', '이 구간의 로그 오차는 릿지 2.364, 최근값 유지 1.404입니다. 표시된 고농도 분류 20건 중 15건은 로그 회귀를 단순 환산하면 1만 미만입니다.', 'orange') : banner('표시 표본에서 중앙값이 더 낮았습니다', '표시 51건에서 모델과 중앙값의 MAE 차이는 +0.116mg/m³입니다. 8주 단위 짝비교 1,500회의 2.5~97.5백분위는 −0.827~0.718로 0을 포함합니다.')}
 <p class="caption">실제 고농도는 실측 1만 세포/mL 이상으로 고른 하위집단입니다. 보류한 주에는 예측을 노출하지 않았습니다.</p></section>`
  }
  const up = task === 'up'
  const groups = up
    ? ['all', 'shown', 'possible', 'attention', 'deferred_raw']
    : ['all', 'shown', 'deferred_raw']
  const data = D.recheck.classification.filter((r) => r.task === task)
  const baseline = up ? 'rule14' : 'hold'
  const row = (scope, method = 'model') => data.find((r) => r.scope === scope && r.method === method)
  const stat = (r) => `${r.fp}/${r.negatives} · ${per(r.fpr)}`
  const entry = (
    r,
    style,
  ) => `<div class="fraction ${style}"><div class="overline">${style === 'visible' ? '표시·평가 가능' : '전체 평가'} · ${r.n}건</div><div class="fraction-value"><strong>${per(r.fpr)}</strong><span>오탐 ${r.fp} / 비사건 ${r.negatives}</span></div>
 <div class="fraction-track"><span style="width:${per(r.fpr, 4)}"></span></div>
 <div class="fraction-ref"><span>${methodLabel[baseline]}</span><b>${stat(row(r.scope, baseline))}</b></div></div>`
  return `<section class="card review-summary">
 <div class="card-title"><h2>${up ? '상향' : '고농도'} 오탐률</h2><div class="push">${btn('분모별 CSV', 'download', 'exportScope', task, 'small')}</div></div>
 <p class="caption">실제 사건이 없었던 지점·주 중 신호가 뜬 비율입니다. 표시 대상은 기준일 전에 공개된 최근 시료의 채수일이 14일 이내인 곳입니다.</p>
 <div class="denoms">${entry(row('all'), 'overall')}${entry(row('shown'), 'visible')}</div>
 ${up ? banner('두 방법 모두 같은 4건을 포착했습니다', '상향 5건 중 놓친 1건도 같습니다. 모델의 신호 18건 중 4건, 단순 규칙 5건 중 4건이 적중했습니다. 모델에만 있던 13건은 전부 오탐입니다.', 'orange') : banner('표시 표본에서 3구간 정답 차이는 1건입니다', '모델 34/51건, 최근값 유지 33/51건입니다. 모델이 고농도 2건을 더 맞히고 오탐도 3건 더 냈습니다. 지점마다 세 등급이 모두 관측되지 않아 표시 표본의 지점 평균 F1은 계산하지 않았습니다.', 'orange')}
 <details class="denom-more"><summary>세부 분모와 보류한 주 보기</summary>
 <div class="table-frame" role="region" aria-label="평가 범위별 오탐률" tabindex="0"><table><thead><tr><th>범위</th><th>실측·확인</th><th>모델 포착</th><th>모델 오탐</th><th>${methodLabel[baseline]} 오탐</th></tr></thead><tbody>
 ${groups
   .map((s) => {
     const r = row(s)
     return `<tr><td>${scopeLabel[s]}</td><td>${r.n} / ${r.total}</td><td>${r.positive ? r.tp + ' / ' + r.positive : '사건 없음'}</td><td>${stat(r)}</td><td>${stat(row(s, baseline))}</td></tr>`
   })
   .join('')}</tbody></table></div>
 <p class="caption">범위가 서로 겹치므로 합산하지 않습니다. 보류한 주는 숨긴 출력을 사후에 검산한 결과입니다. ${up ? '표시 60건 중 경계 17건을 빼면 43건이 상향 가능한 단계입니다. 단순 규칙은 보류 시 항상 신호를 끕니다.' : '숨긴 87건 중 21건에서 실측을 확인했고 그중 5건이 고농도였습니다. 전체 고농도 21건은 신규 3건, 지속 15건, 전주 미상 3건입니다.'}</p></details>
 <p class="caption">${up ? '단순 규칙은 결과를 본 뒤 추가한 비교입니다. 14일 이내 농도 구간이 공식 단계보다 높으면 점검합니다.' : '10월 문의 발령문의 시료 2건을 사후에만 추가하면 고농도 포착은 13/21에서 13/23, 신규는 1/3에서 1/4이 됩니다.'}</p>
 </section>`
}
A.exportScope = (task) => {
  const header = [
    '범위',
    '방법',
    '지점·주',
    '정답 수',
    '실제 사건',
    '적중',
    '미탐',
    '비사건',
    '오탐',
    '오탐률',
    '분류 정답 수',
  ]
  csv('AQUA-I_2026_분모별_' + task, [
    header,
    ...D.recheck.classification
      .filter((r) => r.task === task)
      .map((r) => [
        scopeLabel[r.scope] || r.scope + ' 표시',
        methodLabel[r.method],
        r.total,
        r.n,
        r.positive,
        r.tp,
        r.fn,
        r.negatives,
        r.fp,
        per(r.fpr),
        r.correct,
      ]),
  ])
}
function priorityReview() {
  const rows = D.recheck.priority.filter((x) => x.k === Number(S.slots) && x.task === S.goal)
  const r = rows[0],
    high = S.goal === 'cells'
  const methods = {
    display: '기존 점검 순서',
    rule: '단순 상향 규칙',
    latest: '최근 세포수순',
    model_up: '모델 상향 점수순',
    model_high: '모델 고농도 점수순',
  }
  const range = (a, b) => (a === b ? String(a) : a + '~' + b)
  return `<section id="capacity" class="card review-summary"><div class="card-title"><h2>주당 몇 곳을 확인할 수 있나요?</h2>${mark('가정별 비교')}</div>
 <div class="capacity-tools">${segment(
   [
     ['up', '공식 상향'],
     ['cells', '실측 고농도'],
   ],
   S.goal,
   'goal',
   '확인할 목표',
 )}
 ${segment(
   [
     ['1', '주 1곳'],
     ['2', '주 2곳'],
   ],
   S.slots,
   'slots',
   '주당 점검 한도',
 )}</div>
 <p class="caption">2026년 ${r.weeks}주 · 실제 ${r.positive}건 · 확인 ${r.jobs}건. 세 지점 모두 표시되고 결과를 확인한 주만 포함했습니다.</p>
 <div class="capacity-bars">${rows.map((m) => `<div><span>${methods[m.method]}</span><i class="budget-bar"><i style="width:${per(m.hits_max / m.positive, 5)}"></i><b style="width:${per(m.hits_min / m.positive, 5)}"></b></i><strong>${range(m.hits_min, m.hits_max)} / ${r.positive}건</strong></div>`).join('')}</div>
 <p class="caption">짙은 막대는 동점에서 가능한 최소 적중, 옅은 부분은 최대 적중입니다. 같은 조건에서 주당 정해진 수만큼 고른 모의 결과입니다. 실제 점검 시간은 측정하지 않았습니다.</p>
 ${high ? banner('고농도 점검에는 최근 세포수 순서도 비교하세요.', '자료 공백 주는 제외했습니다. 실제 고농도 지점이 여럿인 주에는 적중한 지점을 각각 셉니다.') : banner('공동 1위가 20주 중 7주였습니다.', '10월 12일에 문의가 목록 앞에 있었지만 세 지점이 동점이었습니다. 이를 상향 신호 적중으로 세지 않습니다.')}
 <div class="tools">${btn('10월 공동 순위 보기', 'list-ordered', 'actualReview', '문의2026-10-12', 'small')}${btn('대상 비교', 'clipboard-list', 'reviewJobs', '', 'small')}</div></section>`
}
for (const k of ['goal', 'slots'])
  A[k] = (v) => {
    S[k] = v
    $('#capacity').outerHTML = priorityReview()
    $(`#capacity [data-act="${k}"][data-v="${v}"]`).focus({ preventScroll: true })
  }
A.reviewJobs = () => A.research('workload')
A.actualReview = (id) => detail(id, 'after')
function choiceReview(task) {
  if (task === 'stage') return ''
  const note = {
    up: '상향 18건에서 전체 개발 성적으로 고른 RF가 17건을 포착했습니다. 해마다 직전까지의 성적으로 모델과 임계값을 고르면 6건으로 줄었습니다.',
    cells:
      '고농도 점수를 이진 판단으로 따로 비교했습니다. 이전 연도에서 선택한 모델은 47건 중 23건 포착·오탐 10건, 14일 이내 최근값 유지는 20건 포착·오탐 11건입니다.',
    count:
      '등급만 같고 숫자나 날짜가 달랐던 행을 학습과 평가에서 제외하자 RF와 릿지의 순서가 바뀌었습니다. 같은 290건에서 MAE는 RF 1.593, 릿지 1.602입니다. 차이의 8주 재표집 구간은 −0.120~0.095입니다.',
    chla: '채수 날짜가 충돌한 시료를 학습과 평가에서 뺐습니다. 개발 기간 295건 중 292건이 남았습니다. 연차 부록에 엽록소 열이 없는 시기는 원자료 간 일치 여부를 확인할 수 없습니다.',
  }[task]
  return `<section class="card review-summary"><div class="card-title"><h2>선정 결과 다시 보기</h2>${mark('개발 기간')}</div>
 <p>${note}</p>
 ${
   task === 'up'
     ? `<div class="table-frame" role="region" aria-label="상향 모델 선정 절차 비교" tabindex="0"><table><thead><tr><th>2023~2025년 · 462건</th><th>적중</th><th>미탐</th><th>오탐</th><th>F2</th></tr></thead><tbody>
 ${D.recheck.stability.map((m) => `<tr><td>${m.label}</td><td>${m.tp}/${m.positive}</td><td>${m.fn}</td><td>${m.fp}</td><td>${dec(m.F2)}</td></tr>`).join('')}</tbody></table></div>`
     : ''
 }
 <p class="caption">${['up', 'cells'].includes(task) ? '두 후보 비교는 이전 연도에서 모델·채수 경과일·임계값을 함께 골랐습니다. ' : '2022~2025년 개발 검증입니다. '}사후 진단은 2026년 고정 평가에 반영하지 않았습니다.</p></section>`
}
