"""Fixed forecast audit, paired resampling, and local explanations."""
from explain import explain
from uncertainty import audits, uncertainty
from review import *


def diagrams(q, plans, out, effects):
    plt = style()
    fig, axes = plt.subplots(2, 2, figsize=(12.4,7.8))
    for i,(t, title) in enumerate([('up','공식 단계 상향'),('cells','다음 채수 1만 이상')]):
        z = subset(q,t,plans[t]).dropna(subset='truth')
        y, f = flags(z, t)
        cm = event_scores(y.to_numpy(),f.to_numpy())
        ax = axes[0,i]
        ax.grid(False)
        for j, (key,label) in enumerate([('tp','적중'),('fn','놓침'),('fp','오탐'),('tn','음성 적중')]):
            x, h = (j%2,1-j//2)
            ax.add_patch(plt.Rectangle((x+.01,h+.02),.98,.96,color=['#dbf5ea','#feeae2','#fff1d7','#e9f0ff'][j]))
            ax.text(x+.5,h+.7,label,ha='center',va='center',size=11)
            ax.text(x+.5,h+.35,str(cm[key]),ha='center',va='center',size=21,weight='bold')
        ax.set(xlim=(0,2),ylim=(0,2),xticks=[],yticks=[])
        ax.set_title(f'{title}  ·  {len(z)}개 지점·주',loc='left')
        ax = axes[1,i]
        e = effects[effects.task.eq(t)].sort_values('mean_abs')
        ax.barh(e.label,e.mean_abs,color='#3669dc',height=.5)
        for pos,val in enumerate(e.mean_abs):
            ax.text(val + e.mean_abs.max()*.03,pos,f'{val:.3f}',va='center')
        ax.set_xlim(0, e.mean_abs.max()*1.30)
        ax.grid(False)
        ax.set_title('모델 점수에 미친 평균 절대 기여량',loc='left',size=12)
    figure(plt,fig,out/'validation.png','2026년 후향 평가  ·  위는 정답이 있는 표본, 아래는 정답 유무와 무관하게 147행에 계산한 그룹 SHAP  ·  시드 1729, 학습 배경 24행')
    fig,ax = plt.subplots(3,1,figsize=(13.5,6.3),sharex=True)
    u = subset(q,'up',plans['up'])
    for i,site in enumerate(SITES):
        a = u[u.site_id.eq(site)].sort_values('issue_at')
        a = a[a.issue_at.dt.month.ge(7)].reset_index(drop=True)
        for k,r in a.iterrows():
            if r.quality!='recent':
                ax[i].axvspan(k-.49,k+.49,color='#eef2f8',lw=0)
        ax[i].axhline(plans['up']['threshold'],ls='--',lw=1.2,color='#7a8b9f',label='개발 임계값 0.20')
        ax[i].plot(a.index,a.p1,lw=1.8,color='#3163d7',marker='o',ms=4,label='상향 점수')
        for key,cond,color,marker,label in [
             ('hit',(a.truth==1)&(a.pred==1),'#119979','o','적중'),
             ('miss',(a.truth==1)&(a.pred==0),'#d54346','X','놓침'),
             ('false',(a.truth==0)&(a.pred==1),'#df8b08','s','오탐')]:
            ax[i].scatter(a.index[cond],a.loc[cond,'p1'],marker=marker,s=65,color=color,zorder=5,label=label)
        ax[i].set(ylim=(-.08,1.08),xlim=(-.5,len(a)-.5),yticks=[0,.5,1])
        ax[i].set_ylabel(site,rotation=0,labelpad=22,va='center',weight='bold')
        ax[i].set_xticks(a.index[::2], a.issue_at.dt.strftime('%m.%d')[::2])
    ax[0].legend(ncol=5,loc='lower center',bbox_to_anchor=(.5,1.03),fontsize=10)
    figure(plt,fig,out/'signals.png','2026년 7~12월 월요일 발행분  ·  회색은 채수 14일 초과  ·  1~6월은 상향·신호 모두 0건  ·  점수는 보정 전 모델 출력')


def run(out):
    q, plans, snapshot = frozen()
    totals = evaluate(q)
    table(totals,out/'test_scores.csv')
    check(crosscheck(q,plans,totals),'오류 재검토')
    coverage = audits(q,plans,out)
    ci = uncertainty(q,plans,out)
    effects,error = explain(q, plans, out)
    redone = past_only_review(out)
    diagrams(q,plans,out,effects)
    def row(t):
        return totals[totals.task.eq(t)&totals.model.eq(plans[t]['name'])].iloc[0]
    u, c = row('up'),row('cells')
    check(coverage.query('policy=="all"').n.sum() == totals.n.sum(), '민감도 분모')
    a = ci[(ci.block_weeks==8)&ci.method.eq('selected_minus_hold')].copy()
    a = a[((a.task=='up')&(a.metric=='F2'))|((a.task=='cells')&(a.metric=='site_macro'))|a.metric.eq('mae')]
    a = a[['task','metric','estimate','low','high','valid']].round(3)
    a.columns = ['과제','지표','선정−유지','하한','상한','유효 반복']
    b = redone[['task','method','n','tp','fn','fp','F2']].copy().round(3)
    b.columns = ['과제','비교 설정','분모','적중','놓침','오탐','F2']
    export = dict(issued_at=snapshot['issued_at'], selection=snapshot['selection'],
                  predictions=snapshot['files']['predictions.csv'], rows=len(q), test_year=YEAR,
                  up_budget_met=bool(u.within_limit), cells_budget_met=bool(c.within_limit),
                  evaluation_reused=True, diagnostics_only=True)
    dump(out/'evaluation.json',export)
    write(out/'README.md',f"""# 07 · 2026년에는 상향 5건 중 4건을 포착했지만 오탐이 14건이었다

**자동 통보를 보류한다.** 개발 단계에서 정한 오탐 한도를 두 과제 모두 넘었다. 발행은 1월 5일~12월 7일 월요일 00시 KST, 목표는 다음 월요일 직전이다. 49주에 3지점을 곱한 147건 중 다음 채수 정답이 있는 경우는 72건이다. 시료는 69건이 7일 뒤, 3건이 8일 뒤다. 미관측 75건은 실측 성능에서 제외했다.

{summary(totals)}

F1은 세 등급을 같은 비중으로 평균한 뒤 세 지점에 같은 가중치를 줬다. F2는 상향 탐지에서 재현율을 더 크게 반영한다. 적중은 stage·up에서 현재보다 높은 단계, cells에서 1만 세포/mL 이상을 잡은 수다. count는 ln(1+세포/mL), chla는 mg/m³ 단위다. [전체 성능](test_scores.csv)과 [등급별 혼동행렬](confusion.csv)에 분모와 소수점 이하 원값을 남겼다.

## 실제 활용을 막는 세 가지 문제

1. **발효까지 시간이 짧다.** 공식 단계 유지의 정확도는 {row('stage').accuracy:.1%}였지만 상향은 한 건도 잡지 못했다. 별도 랜덤 포레스트는 18회 신호 중 4회 적중했다. 상향은 4개 월요일에 5개 지점·주에서 발생했고 모두 발행 당일 18시 발효였다. [한 주 전 신호](event_lead.csv)가 있었던 경우는 1/5건이다. 이는 앞 주의 다른 목표에 낸 신호를 돌이켜 본 수치다. 이번 결과로 7일 전 경고 능력을 주장할 수 없다.
2. **‘관심’에서 오류가 집중됐다.** 전체 상향 오탐률은 14/142 = {u.fpr:.1%}로 개발 한도 5%를 넘었다. [발행 당시 단계별 표](test_groups.csv)에서 미발령은 실제 3건을 모두 포착하고 오탐이 없었다. 관심 단계는 2건 중 1건 포착, 비상향 24건 중 14건 오탐이다. 경계 상태 26건은 상향을 0으로 처리했다. 10월 12일 문의의 미탐 당시 최신 공개 시료는 14일 전 것이었다.
3. **실측 신규 진입에 약하다.** LightGBM은 지점 평균 F1을 높였지만 고농도 21건 중 13건을 잡아 최근값 유지의 15건에 못 미쳤다. 오탐률은 6/51 = {c.fpr:.1%}로 개발 한도 8%를 넘었다. 실측 고농도 신규 진입은 3건 중 1건만 잡았다. 7월 6일 회남은 최근 공개 72세포/mL에서 다음 실측 54,187세포/mL로 뛴 사례를 놓쳤다.

![상향 시계열](signals.png)

## 재검토와 불확실성

- 원래 정답의 공식 단계와 세포수를 기준으로 오탐·미탐을 다시 집계했다. 모델 출력에서 계산한 혼동행렬과 일치했다. 고정한 [선정표](../06_models/selection.json)와 [예측 해시](evaluation.json)를 확인하고 같은 예측만 재사용했다.
- [경과일 점검](coverage.csv)에서 14일 이내 최근 관측은 60/147건이다. 이를 넘긴 87건을 보류해도 상향 오탐 수는 그대로다. 최근 관측군 비상향 55건 중 14건이 오탐이다. 나머지 87건에는 다음 채수 정답 21건과 고농도 5건이 포함된다. 자료가 오래되면 보류하고 관측 확보 대상으로 따로 관리해야 한다.
- [점수 구간별 실제 비율](reliability.csv)에서 상향 점수 0.4 이상 0.6 미만 7건의 실현은 0건이다. 상향 Brier 점수는 {u.brier:.4f}, 항상 비상향인 기준선은 {totals.query("task=='up' and model=='hold'").brier.iloc[0]:.4f}다. 이는 사건 여부와 출력 점수의 평균 제곱 오차로 낮을수록 좋다. 가중치가 적용된 점수를 발생 확률로 제시하지 않는다.

{md(a)}

같은 월요일의 세 지점을 함께 뽑고 연말에서 연초로 이어 붙인 달력에서 8주씩 1,500회 복원추출했다. 선정 모델과 기준선에 같은 표본을 적용했다. 양끝은 차이의 2.5·97.5백분위다. 필요한 실제 등급이나 정답이 없는 반복은 제외했다. [4주와 8주 비교](block_intervals.csv)에서 유효 반복도 확인할 수 있다. 고정한 한 해 예측의 변동이며 모델을 다시 훈련한 범위나 미래 성능 보증은 아니다. 특히 지점 평균 F1 차이의 범위에 0이 포함된다.

### 개발 연도에서만 대안을 다시 시험한 결과

{md(b)}

2023~2025년 각 연도보다 앞선 개발 검증에서만 모델과 기준을 골랐다. planned는 원래 선택 절차, conditional은 상향 판단을 미발령·관심으로 나눠 각각 오탐 한도 안에서 F2가 높은 컷을 사용한 경우다. 농도는 최고 등급으로 분류해도 별도의 고농도 점수 컷에 못 미치면 차상위 점수의 등급을 썼다. [연도별 재점검](development_recheck.csv)에서 상향 오탐은 늘고 농도 적중은 줄었다. 대안을 채택하지 않았고 2026년 점수도 다시 내지 않았다. 한도 초과 원인을 조사하는 사후 탐색으로만 본다.

## 예측 근거

![혼동행렬과 설명값](validation.png)

유지는 현재 단계와 같은 값을 내는 규칙이다. 나머지 4개 예측기는 학습 표본 24행을 배경으로 변수 묶음의 가능한 모든 부분집합을 계산해 그룹 SHAP 값을 구했다. 상향은 최상위 단계의 0점 처리까지 포함하고, 농도는 고농도 점수를 설명한다. 회귀는 각 출력 단위를 사용한다. 147행에서 기준값과 기여합을 더한 결과의 최대 절대오차는 {error:.2g}다.

두 배경 표본으로 반복했을 때 상향은 계절의 평균 절대 기여가 가장 컸다. 농도는 세포수·경과일과 계절의 순서가 바뀌었다. [배경별 차이](shap_summary.csv)와 [합계 검산](shap_check.csv)을 함께 본다. 서로 연관된 변수 묶음을 바꿔 끼우면 실제로 드문 조합도 생긴다. 개별 변수의 인과효과로 읽지 않는다.

출처는 02단계 정답과 입력, K07 발효 공지에서 복원한 alert_events, 05단계 시점 변수, 06단계 설정이다. [금강청 회남 발효 공지](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1878650&boardMasterId=237&condition.hideCate=1&menuId=2290)와 로컬의 해당 주별 대조표를 참조했다. 과거의 공표 시점 전체가 확인된 것은 아니며 이전 분석에서 2026년 분포 일부가 알려져 있었다.
""")
    return dict(weeks=int(row('stage').weeks), sites=len(SITES), measured=int(c.n), up_hits=int(u.tp),
                up_positives=int(u.positive), up_fp=int(u.fp), high_fp=int(c.fp), max_shap_error=error,
                reviewed=True, automatic_release='HOLD')
