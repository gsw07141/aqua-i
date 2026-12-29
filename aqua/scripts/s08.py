"""Quantify review workload. No prescription, public notification or unmeasured saving."""
from operations import *


def run(out):
    q, plans, snapshot = frozen()
    w = weekly('test')
    f = queue(w[PRESENT],q,plans)
    flags_only = q.drop(columns=['truth','entry','notice_days','lead_days'])
    blind = queue(w[PRESENT],flags_only,plans)
    pd.testing.assert_frame_equal(f,blind)
    numbers = workloads(f, out)
    table(f,private(8)/'queue.csv')
    policy = pd.DataFrame(ACTIONS,columns=['key','화면 표시','담당 역할 제안','확인 절차','조건과 한계'])
    table(policy,out/'actions.csv')
    data = pack(f,w,plans)
    for r in data['rows']:
        check(set(r).isdisjoint({'truth','target_cells','target_band','change_date','state_t7','entry'}),
              '발행 화면에 사후 정보가 섞임')
        check(r['action'] in policy.key.values, '조치 코드 누락')
        if r['defer']:
            check(not r['rise'] and not r['high'] and r['action']=='gap','보류 시 신호 차단')
    check(data['validation']['predictions']==snapshot['files']['predictions.csv'], '선정 표 대조')
    check(len(data['rows'])==len(data['outcomes'])==len(data['weeks'])*len(SITES),'시연 대상 대조')
    dump(private(8)/'demo.json',data)
    dump(out/'controls.json',dict(automatic_release=False, manual_checks=STEPS, input_age_days=CFG['age_warning_days'],
         review='fresh AND (rise OR high)', active_alerts='always retain', outcome_independent=True,
         source_mapping=sha(META/'site_mapping.csv'), data_digest=sha(private(8)/'demo.json')))
    workload = numbers.copy()
    workload.columns = ['확인 조건','지점·주','전체','발생 주','주간 최대','미발령 중','발령 중']
    a = int(f.review.sum())
    b = int((f.review&f.official).sum())
    cases = [
        ('2026-07-20','회남','포착','공개 세포수와 두 신호를 보고 원문을 대조한다. 당일 18시 경계가 발효됐다.'),
        ('2026-08-03','문의','포착','상향 신호와 중간 농도 예측이 함께 표시된다. 당일 18시 관심이 발효됐다.'),
        ('2026-09-21','문의','오탐','공식 관심이 지속됐다. 고농도도 예측했지만 다음 실측은 중간 구간이다.'),
        ('2026-10-12','문의','미탐','상향 신호 없이 당일 18시 경계가 발효됐다. 통상 확인이 필요한 이유다.'),
        ('2026-01-05','추동','보류','이전 해 채수값을 겨울철 최근값으로 사용하지 않는다. 다음 실측도 비어 있다.')
    ]
    records = []
    for date, site, event, reason in cases:
        key = (f.issue_at.eq(date)&f.site_id.eq(site))
        nowrow = f.loc[key].iloc[0]
        obs = w.loc[w.issue_at.eq(date)&w.site_id.eq(site)].iloc[0]
        actual = ('보류' if nowrow.defer else '포착' if nowrow.rise and obs.up else '오탐' if nowrow.rise
                  else '미탐' if obs.up else '비상향')
        check(event==actual,'사례 대조 '+site+date)
        records.append([date,site,event,reason])
    case_table = pd.DataFrame(records,columns=['발행일','지점','상향 판정','원문과 대조할 항목'])
    table(case_table,out/'cases.csv')
    write(out/'README.md',f"""# 08 · 신호를 담당자의 주간 점검 순서에 반영하는 방법

**권고는 사후 시연과 비공개 병행 검토까지다.** 미발령·관심·경계의 공식 단계, 실측 세포수 구간, 모델의 상향 신호를 분리한다. 상향 오탐 14건과 놓친 상향 1건이 있어 공식 통보나 시설 운전으로 자동 연결하지 않는다. 담당자는 [금강청 발령문](https://mcee.go.kr/gg/web/board/list.do?boardMasterId=237&menuId=2290)과 [현황표](https://mcee.go.kr/gg/web/board/list.do?boardMasterId=715&menuId=10141)를 먼저 확인한다.

## 담당자가 확인하는 순서

1. **발효 기록**을 확인한다. 모델이 조용해도 공식 발령 중인 지점은 기존 절차에 따라 계속 확인한다. 원문과 복원 단계가 다르면 원문 확인이 끝날 때까지 판단을 보류한다.
2. **관측 시점**을 확인한다. 최근 공개 시료의 채수일이 14일을 넘으면 시연에서 예측을 숨긴다. 발표일·채수일이 일치하는지, 정정문이 있는지 확인하고 공백을 기록한다. 14일은 분석용 가정이다.
3. **추가 신호**를 대조한다. 상향 점수 0.20 이상이거나 실측 구간 예측이 1만 세포/mL 이상이면 추가 확인 후보로 분류한다. 같은 지점, 같은 주는 한 번만 센다. 상향 점수의 임계값과 실측 구간 경계가 뜻하는 바는 다르다.
4. **확인 기록**을 남긴다. 점검표에 지점, 발행일, 채수일·게시일, 원문 확인 결과와 다음 확인 대상을 남긴다. 담당자가 이력을 검토한다. 미확인 항목은 보류 사유를 적고 다음 회차에 다시 살펴본다.

{md(policy.drop(columns='key'))}

역할은 시연용 제안이다. 화면에는 위에서 먼저 해당하는 대표 문구를 표시하고 나머지 신호와 발령 상태도 남긴다. [세부 규칙](actions.csv)과 [조치 분포](queue_counts.csv)에서 확인할 수 있다.

## 실제 주간 기록에 적용하면

{md(workload)}

한 건은 한 지점의 월요일 검토 한 번이다. 여러 조건에 해당하므로 행끼리 더하지 않는다. [2026년 49주 후향 계산](workload.csv)에서 두 신호를 합친 {a}건 중 {b}건은 이미 공식 단계가 발효 중이다. 발령 중인 지점만 확인하는 경우에 비해 {a-b}건이 추가된다. 20건의 고농도 예측 중 1건에는 다음 실측 정답이 없어 [07 성능표](../07_validation/test_scores.csv)의 고농도 예측 분모는 19건이다. 자료 보류와 공식 발령이 겹치는 9건은 두 가지를 모두 확인한다.

위 수는 실제 인력·시간·비용 측정치와 구별한다. 발령 중인 지점만 점검하는 방안은 비교를 위한 가정이다. 현행 업무 절차로 단정하지 않는다.

## 시연에서 함께 확인할 사례

{md(case_table)}

발행 당시 공개값과 [사후 대조](cases.csv)를 분리했다. 전체 147행에서 정답·신규 진입·발효까지 남은 시간 열을 제거한 뒤 점검표를 다시 계산해 같은 결과를 확인했다. [검증 보고서](../07_validation/README.md)의 2026년 결과를 보고 모델 또는 임계값을 다시 고르지 않았다.

## 실증으로 넘어가기 위한 조건

| 과제 | 확보할 근거 | 판정 |
| --- | --- | --- |
| 공지 공백과 공개 지연 | 원문 최초 게시 시각·정정 시각·실제 발효 시각을 변경 이력과 함께 저장한다. 공백과 무발령을 구별한다. | 시점이 불명확하면 보류하고 원자료를 대조한다. |
| 상향과 고농도 | 새 기간에 현재 설정으로 기록한다. 발령 전 확보 시간, 신규 진입, 관심 단계 오탐, 보류 중 사건을 각각 집계한다. | 현재는 두 오탐 한도 초과다. 현장 수용 기준과 최소 준비 시간을 먼저 합의하고, 별도 기간으로 검증할 때까지 자동화를 보류한다. |
| 처리장 연계 | 취수구 대응표, 원수 탁도·유량, 시설별 처리 이력과 결과·비용 및 배출계수의 시점 자료를 요청한다. | 실제 조정량·약품비·슬러지·탄소 절감량은 산출하지 않는다. |
| 지속가능성 평가 | 목표는 지역 상수원 모니터링 공백을 줄이는 것이다. 월별 최근 관측 포함률, 지점별 누락, 추가 확인 건수, 실제 검토 소요시간을 누적한다. | 현재 확인 가능한 지표는 자료 포함률과 점검 후보 수다. 환경 효과와 업무 절감은 후속 실증 대상이다. |

근거는 [수행 목표](../00_plan/README.md), [자료 한계](../01_inventory/README.md), [2026년 오류와 발효 시차](../07_validation/README.md), [운영 매뉴얼](https://www.water.or.kr/upload/board/2026/04/20260416110044_1.pdf)이다. 주관기관의 공식 절차와 시설별 기준이 우선한다.
""")
    return dict(weeks=len(data['weeks']), records=len(f), review=a, already_active=b,
                extra=a-b, deferred=int(f.defer.sum()), blind_replay_equal=True, auto_release=False)
