"""Rank within task using fixed development splits. No test labels are read here."""
from development import *
def run(out):
    check(not (private(7)/'test_snapshot.json').exists(),'최종 평가 잠금. 재평가용 설정 변경 금지')
    pred=candidate_outputs()
    check(pred.year.max()<CFG['test_year'] and not pred.duplicated(KEY+['task','model']).any(),'모델 선택 자료 경계')
    table(pred,private(6)/'all_oof.csv')
    configs={t:configurations(t) for t in LABELS}
    dump(out/'candidates.json',configs)
    selection=compare(pred)
    table(selection,out/'all_scores.csv')
    selected={t:winner(selection,t) for t in LABELS}
    best=pd.concat([rank_options(selection,t).drop_duplicates('model') for t in LABELS])
    table(best,out/'leaderboard.csv')
    table(compare_folds(pred,selected),out/'by_group.csv')
    groups=[]; chosen=[]
    for t,s in selected.items():
        z=best.query('task==@t')
        check('hold' in z.model.tolist() and {'GRU','LSTM'}.issubset(set(z.model)),'필수 비교 방법')
        check(z.n.nunique()==1 and z.model.nunique()==len(configs[t]),'과제별 동일 분모')
        chosen.append(subset(pred,t,s))
        groups.append(z[z.model.isin([s['name'],'hold'])])
    table(pd.concat(chosen),private(6)/'chosen_oof.csv')
    short=pd.concat(groups)
    table(short,out/'selected_and_baseline.csv')
    # Nested forward check: choose a configuration only from earlier OOF years.
    nested=[]
    for y in CFG['dev_years'][1:]:
        fit=compare(pred[pred.year<y])
        for t in LABELS:
            sp=winner(fit,t)
            a=subset(pred[pred.year==y],t,sp)
            nested.append(dict(year=y,task=t,chosen=sp['name'],threshold=sp['threshold'],**score(a,t)))
    table(pd.DataFrame(nested),out/'earlier_year_selection.csv')
    signatures={p.name:sha(p) for p in (ROOT/'scripts').glob('*.py') if p.name in ['features.py','metrics.py','learn.py','neural.py','panel.py','development.py','s06.py','prepare_nn.py']}
    lock={'at':now(),'development_years':CFG['dev_years'],'max_issue':str(pred.issue_at.max().date()),'protocol':sha(RULES),
          'code':signatures,'selected':selected,'oof':sha(private(6)/'all_oof.csv'),'seed':SEED,'test_opened':False}
    dump(out/'selection.json',lock)
    plt=style()
    fig,axes=plt.subplots(1,3,figsize=(14,5.2))
    for ax,t,title,field in zip(axes,['stage','up','cells'],['공식 단계 · 지점 평균 F1','상향 · F2','실측 구간 · 지점 평균 F1'],['site_macro','F2','site_macro']):
        sub=best[best.task.eq(t)]
        keep=sub[sub.within_limit].head(4).model.tolist()+['hold','GRU','LSTM']
        g=sub[sub.model.isin(keep)].sort_values(field)
        names=g.model.str.replace('_bal','*',regex=False)
        ax.barh(names,g[field],color=['#3262db' if m==selected[t]['name'] else '#a7c0ec' if m!='hold' else '#7c8da4' for m in g.model],height=.56)
        for i,v in enumerate(g[field]):ax.text(v+.014,i,f'{v:.3f}',va='center',fontsize=9)
        ax.set_xlim(0,1.1);ax.grid(False);ax.set_title(title,loc='left',fontsize=12)
        ax.tick_params(axis='y',labelsize=9)
    figure(plt,fig,out/'development.png','2022~2025 순차 평가 · 진한 파랑은 선정 모델 · 회색은 유지 · *는 학습 클래스 가중치 · 각 과제의 한도 이내 상위 후보와 순환망, 기준선 표시')
    n=sum(map(len,configs.values()))
    write(out/'README.md',f"""# 06 · 개발 자료에서 고른 과제별 모델

{summary(short)}

분류 표의 F1은 세 등급 F1을 각 지점에서 평균하고 지점별로 다시 평균한 값이다. 공식 단계와 상향에서 적중·오탐은 현재보다 높아질지의 이진 판정으로 계산했다. 실측에서는 1만 세포/mL 이상이 양성이다. 회귀 단위는 count가 ln(1+세포/mL), chla가 mg/m³다. MAE와 RMSE는 낮을수록 좋다.

![개발 비교](development.png)

## 선택 절차

- 과제별 입력과 모형 조합을 합해 {n}개, 4개 평가 연도에서 {n*4}개 조합·연도를 비교했다. 임계값 조합까지 포함한 [선정표](all_scores.csv)는 {len(selection)}행이다. 같은 과제에서 모든 후보가 같은 지점·주의 같은 정답을 사용했다. 훈련 횟수와 후보 수는 구별한다.
- 2017년부터 직전 연도까지 누적했다. 결측 대체와 표준화, 가중치 계산은 각 훈련 집합에서 수행했다. 연속값은 선형 릿지, 분류는 로지스틱 회귀를 사용했다. RF·ExtraTrees는 120개 트리와 최대 깊이 6, XGBoost·LightGBM은 깊이 3으로 60회 부스팅했다. [모델과 변수 조합](candidates.json)과 [구현](../scripts/learn.py)에서 확인할 수 있다.
- LSTM·GRU는 각 과제에 대해 달력 4주, 은닉 16, 48회 갱신, 시드 3개의 평균을 썼다. 결측 표시와 행 존재 여부를 포함했다. 2026년 실험에도 같은 설정을 쓴다. CPU 단일 스레드로 실행했다. 열 이름의 bal은 훈련 클래스 빈도의 역수 가중치다.
- [개발 순위](leaderboard.csv)에서 공식 단계는 지점 평균 F1, 상향은 비상향 중 오탐 5% 이내에서 F2, 실측 구간은 고농도 오탐 8% 이내에서 지점 평균 F1로 정했다. 상향 컷은 {selected['up']['threshold']:.2f}다. 모델 점수는 보정된 현장 확률로 해석하지 않는다. 유지 방식이 이기면 그 방식도 채택한다.
- [연도·지점·자료 경과일](by_group.csv)과 [이전 검증 연도만으로 고른 후보의 다음 해 성능](earlier_year_selection.csv)을 함께 남겼다. 표본이 드문 등급이 없어 평균을 구할 수 없는 칸은 비어 있다. 후보가 많아 개발 최고점에는 선택 낙관성이 있다. 2026년을 여기서 쓰지 않았다.

[고정 기록](selection.json)은 2026년 평가 전 설정과 코드, 검증 예측 파일의 해시를 담는다. 이 기록 이후에 시험 연도를 개봉한다. 출처는 02·05단계 표와 로컬 private/all_oof.csv다.
""")
    return {'task_configurations':n,'year_configurations':n*4,'oof_rows':len(pred),'best':{t:a['name'] for t,a in selected.items()},'test_used':False}

