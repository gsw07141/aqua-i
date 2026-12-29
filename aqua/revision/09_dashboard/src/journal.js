function noteDefault(r) {
  return {
    kind: r.defer ? 'pending' : 'checked',
    memo: '',
    text: '',
    tasks: [false, false, false],
    confirm: false,
  }
}
const noteId = (r) => 'draft-' + keyOf(r)
function draftFor(r) {
  const a = saved(noteId(r), null)
  return a && typeof a.text === 'string' && Array.isArray(a.tasks)
    ? { ...noteDefault(r), ...a }
    : noteDefault(r)
}
function archive() {
  const all = saved('history', [])
  return Array.isArray(all)
    ? all.filter(
        (z) =>
          z &&
          byKey[z.key] &&
          typeof z.text === 'string' &&
          typeof z.id === 'string' &&
          Array.isArray(z.tasks),
      )
    : []
}
function noteBody(r, a) {
  const [status, owner, action] = actionInfo[r.action]
  const prediction = r.defer
    ? '예측을 보류했습니다.'
    : `약 7일 뒤 채수 예측은 ${rangeLong[r.cells]} 세포/mL 구간입니다. ${r.state_asof === 2 ? '이미 경계 단계입니다.' : '상향 점수는 ' + dec(r.rise_score) + '입니다.'}`
  return [
    `대청호 ${r.site_id} 주간 점검표 · ${dots(r.issue_at)} 기준`,
    '연구 시연용 · 과거 시점 재생',
    '',
    `공식 단계는 ${stateNames[r.state_asof]}입니다. ${dots(r.sample_date)} 시료는 ${dots(r.cells_available_at)}에 게시됐습니다.`,
    `발행 시점에 채수 후 ${r.cells_age_days}일이 지났습니다. ${prediction}`,
    '',
    `단순 상향 규칙 · ${ruleText(r)} / 모델 · ${modelText(r)}`,
    r.defer ? '관측 공백을 정상으로 처리하지 않습니다.' : `연구용 점검 순위 · ${rankText(r)}`,
    ...(r.disagree ? ['고농도 분류와 로그 회귀의 방향이 다릅니다. 별도로 해석하세요.'] : []),
    `${owner} 확인 사항 · ${status}`,
    action,
    ...(r.official ? ['발령 중인 지점이므로 공식 공지를 우선 확인합니다.'] : []),
    '',
    a.memo.trim() || '확인 내용과 다음 점검 계획을 기록해 주세요.',
    '',
    `출처 · 금강유역환경청 현황표 ${r.source_id} / AQUA-I 후향 분석`,
  ].join('\n')
}
function writePage() {
  const r = at(),
    a = draftFor(r)
  return `<section class="card site-strip"><div class="row"><h2>대상 지점</h2>${segment(
    sites.map((s) => [s, s]),
    S.site,
    'site',
    '점검할 지점',
  )}</div>
 <div class="tools push">${statusMark(r)}${btn('발행 근거 보기', 'scan-search', 'detail', keyOf(r))}</div></section>
 <div class="journal-grid"><div class="stack">
 <section class="card"><div class="card-title"><h2>${r.site_id} 공개 기록</h2><span class="caption push">${siteInfo(r.site_id).g_code}</span></div>
 ${currentFacts(r)}<p class="source">${sourceLink(r)}</p>
 ${banner(actionInfo[r.action][1] + ' · ' + actionInfo[r.action][0], actionInfo[r.action][2], tags[r.action])}</section>
 <section class="card"><h2>확인 항목 <span class="number-tag" id="done-count"></span></h2>
 <div class="checks">${D.checks.map((label, j) => `<label><input class="task-check" type="checkbox" value="${j}"${checked(a.tasks[j])}>${label}</label>`).join('')}</div>
 <p class="caption">확인하지 못한 항목이 있으면 보류를 선택하고 사유를 기록하세요.</p></section>
 </div>
 <section class="card journal"><div class="card-title"><h2>점검 기록</h2><span class="caption push" id="draft-status">브라우저에 임시 저장</span></div>
 <div id="note-fields"><div class="row"><b>기록 상태</b>${selectBox(
   '기록 상태',
   'kind',
   [
     ['checked', '검토 완료'],
     ['pending', '보류'],
   ],
   a.kind,
 )}</div>
 <label for="memo">확인 내용 또는 보류 사유 <small>필수</small></label>
 <textarea id="memo" maxlength="800" rows="3" placeholder="점검 근거와 다음 확인 항목을 적어 주세요. 개인정보는 입력하지 마세요.">${esc(a.memo)}</textarea>
 <div class="row"><label for="draft">점검표 문안</label><div class="tools push">${btn('기록으로 초안 만들기', 'file-text', 'draft', '', 'small')}</div></div>
 <textarea rows="11" id="draft" maxlength="3500" placeholder="초안을 만들거나 직접 입력한 후, 왼쪽 공개 기록과 대조해 주세요.">${esc(a.text)}</textarea>
 <label class="confirmation"><input type="checkbox" id="confirm"${checked(a.confirm)}>지점과 날짜, 문안을 검토했고 연구용 기록으로 저장합니다.</label></div>
 <p class="caption" id="note-error" role="status"></p>
 <div class="row journal-actions">${btn('TXT 저장', 'file-down', 'draftDownload', '', '', 'id="draft-download"')}${btn('이력에 저장', 'save', 'saveNote', '', 'primary', 'id="save-note"')}</div>
 <p class="caption">이 브라우저에서만 보관합니다. 외부 기관에 전송하지 않습니다.</p></section></div>`
}
function formNote() {
  return {
    memo: $('#memo').value,
    text: $('#draft').value,
    kind: $('#kind').value,
    tasks: $$('.task-check').map((e) => e.checked),
    confirm: $('#confirm').checked,
  }
}
function updateNote(edited = false) {
  if (edited) $('#confirm').checked = false
  const a = formNote()
  const savedOK = persist(noteId(at()), a)
  $('#draft-status').textContent = savedOK ? '이 브라우저에 임시 저장' : '저장소 제한 · 이 탭에서만 유지'
  const n = a.tasks.filter(Boolean).length
  $('#done-count').textContent = n + ' / 3'
  const message = !a.memo.trim()
    ? '확인 내용이나 보류 사유를 먼저 입력하세요.'
    : !a.text.trim()
      ? '저장할 문안을 작성하세요.'
      : a.kind === 'checked' && n < 3
        ? '검토를 완료하려면 세 항목을 확인하세요.'
        : !a.confirm
          ? '문안을 대조하고 검토 확인란을 선택하세요.'
          : '저장할 준비가 됐습니다.'
  $('#note-error').textContent = message
  $('#save-note').disabled = !(
    a.memo.trim() &&
    a.text.trim() &&
    a.confirm &&
    (a.kind === 'pending' || n === 3)
  )
  $('#draft-download').disabled = !a.text.trim()
}
function initNote() {
  for (const el of $$('#memo,#draft,#confirm,#kind,.task-check')) {
    el.addEventListener('input', () => updateNote(el.id !== 'confirm'))
  }
  updateNote()
}
function applyDraft() {
  $('#draft').value = noteBody(at(), formNote())
  updateNote(true)
  dismiss()
  toast('공개 기록과 메모를 문안에 반영했습니다.')
}
function saveNote() {
  if ($('#save-note').disabled) return
  const a = formNote(),
    key = keyOf(at())
  const previous = archive()
  if (
    previous.some(
      (z) =>
        z.key === key &&
        z.text === a.text &&
        z.memo === a.memo &&
        z.kind === a.kind &&
        String(z.tasks) === String(a.tasks),
    )
  ) {
    toast('같은 내용의 이력이 이미 있습니다.')
    return
  }
  const entry = { ...a, key, id: Date.now().toString(36), stamp: new Date().toISOString() }
  const ok = persist('history', [entry, ...previous])
  persist(noteId(at()), { ...a, confirm: false })
  go('history', { historySite: 'all', historyPeriod: 'all', historyKind: 'all' })
  toast(ok ? '점검 이력에 저장했습니다.' : '저장소 제한으로 이 탭에만 보관합니다. TXT로 내려받으세요.')
}
function historyRows() {
  return archive().filter((e) => {
    const r = byKey[e.key]
    return (
      (S.historySite === 'all' || S.historySite === r.site_id) &&
      (S.historyPeriod === 'all' || r.issue_at === S.historyPeriod) &&
      (S.historyKind === 'all' || e.kind === S.historyKind)
    )
  })
}
const noteLabel = (a) => (a.kind === 'checked' ? '검토 완료' : '보류')
const noteBadge = (a) => mark(noteLabel(a), a.kind === 'checked' ? 'green' : 'orange')
const koreaTime = (v) =>
  new Date(v).toLocaleString('ko-KR', {
    timeZone: 'Asia/Seoul',
    hour12: false,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
function historyPage() {
  const list = historyRows(),
    all = archive()
  const periods = Array.from(new Set(all.map((e) => byKey[e.key].issue_at)))
    .sort()
    .reverse()
  return `<section class="card history-page">
 <div class="card-title"><h2>저장한 기록</h2><span class="number-tag">${list.length}</span>
 <div class="tools push">
 ${selectBox('이력 지점', 'historySite', [['all', '전체 지점'], ...sites.map((s) => [s, s])], S.historySite)}
 ${selectBox('발행 주차', 'historyPeriod', [['all', '전체 주차'], ...periods.map((w) => [w, dots(w)])], S.historyPeriod)}
 ${selectBox(
   '검토 상태',
   'historyKind',
   [
     ['all', '전체 상태'],
     ['checked', '검토 완료'],
     ['pending', '보류'],
   ],
   S.historyKind,
 )}
 ${btn('CSV', 'download', 'exportNotes', '', '', list.length ? '' : 'disabled')}</div></div>
 ${
   list.length
     ? `<div class="entry-list">${list
         .map((e) => {
           const r = byKey[e.key]
           return `<button class="entry" ${act('entry', e.id)}><div class="row">${noteBadge(e)}<b>${r.site_id}</b><span>${dots(r.issue_at)} 발행</span></div><p>${esc(e.memo)}</p><small>${esc(koreaTime(e.stamp))} 저장</small>${icon('chevron-right')}</button>`
         })
         .join('')}</div>`
     : empty(all.length ? '해당 조건의 기록이 없습니다.' : '아직 저장한 점검표가 없습니다.') +
       btn(
         all.length ? '조건 초기화' : '첫 점검표 작성',
         all.length ? 'rotate-ccw' : 'file-pen-line',
         all.length ? 'resetHistory' : 'page',
         all.length ? '' : 'write',
         'center primary',
       )
 }
 </section>${banner('브라우저 저장 범위', canSave ? '같은 브라우저와 주소에서 기록을 확인할 수 있습니다. 시연을 옮기거나 창을 닫기 전 필요한 기록은 CSV 또는 TXT로 저장하세요.' : '브라우저가 저장소 사용을 제한하고 있습니다. 탭을 닫기 전 TXT 또는 CSV를 내려받으세요.', canSave ? 'blue' : 'orange')}`
}
function recordDetail(id) {
  const e = archive().find((z) => z.id === id)
  if (!e) return
  const r = byKey[e.key]
  modal(
    `${r.site_id} · ${dots(r.issue_at)} 점검표`,
    `<div class="row">${noteBadge(e)}<span class="caption">${esc(koreaTime(e.stamp))} KST 저장</span></div>
 <div class="record-tasks">${D.checks.map((s, k) => `<p>${icon(e.tasks[k] ? 'circle-check' : 'circle-dashed', 17)}${s}</p>`).join('')}</div>
 <h3>확인 내용 또는 보류 사유</h3><p class="memo-text">${esc(e.memo)}</p><h3>저장한 문안</h3><pre>${esc(e.text)}</pre>
 <div class="modal-actions">${btn('발행 근거', 'search', 'detail', e.key)}${btn('TXT 저장', 'download', 'entryDownload', e.id, 'primary')}</div>`,
    'record-view',
  )
}
function exportTXT(r, e, suffix) {
  const checks = D.checks.map((s, i) => '[' + (e.tasks[i] ? '확인' : '미확인') + '] ' + s).join('\n')
  const text = [
    D.status,
    '대상 · ' + r.site_id + ' / ' + r.issue_at + ' 00시 KST',
    suffix === '임시' ? '임시 문안 · 검토 전' : noteLabel(e) + ' · ' + koreaTime(e.stamp) + ' 저장',
    checks,
    '확인 내용 또는 보류 사유',
    e.memo,
    '점검 문안',
    e.text,
  ].join('\n\n')
  download(`AQUA-I_${r.site_id}_${r.issue_at}_${suffix}.txt`, text, 'text/plain;charset=utf-8')
}
Object.assign(A, {
  draft: () => {
    if (!$('#draft').value.trim()) return applyDraft()
    modal(
      '문안을 다시 작성할까요?',
      `<p>직접 입력한 문안이 현재 메모와 공개 기록으로 바뀝니다. 이미 저장한 이력은 유지됩니다.</p><div class="modal-actions">${btn('취소', '', 'close')}${btn('문안 바꾸기', 'file-text', 'replaceDraft', '', 'primary')}</div>`,
      'small-dialog',
    )
  },
  replaceDraft: applyDraft,
  saveNote,
  entry: recordDetail,
  draftDownload: () => exportTXT(at(), formNote(), '임시'),
  entryDownload: (id) => {
    const e = archive().find((z) => z.id === id)
    if (e) exportTXT(byKey[e.key], e, '점검표')
  },
  resetHistory: () => {
    S.historySite = S.historyKind = S.historyPeriod = 'all'
    paint()
  },
  exportNotes: () =>
    csv('AQUA-I_점검이력', [
      ['발행일', '지점', '상태', '저장시각 KST', ...D.checks, '메모', '문안'],
      ...historyRows().map((e) => [
        byKey[e.key].issue_at,
        byKey[e.key].site_id,
        noteLabel(e),
        koreaTime(e.stamp),
        ...e.tasks.map((b) => (b ? '확인' : '미확인')),
        e.memo,
        e.text,
      ]),
    ]),
})
