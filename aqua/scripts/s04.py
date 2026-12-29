"""Rank-residual association and paired moving-calendar block resampling."""
from panel import *
from scipy.stats import rankdata
VARS=['target_cells','cells_last','water_temp_last','air_temp_7d','inflow_7d','inflow_7d_prev']
NAMES=['최근 세포수','최근 수온','7일 기온','7일 유입량','그 전 7일 유입량']
def corr(y,x):
    r=rankdata(y,axis=0)
    u=r-x@np.linalg.lstsq(x,r,rcond=None)[0]
    return np.corrcoef(u.T)[0,1:]
def design(d):
    return np.c_[np.ones(len(d)),pd.get_dummies(d[['site_id','year','month']].astype(str),drop_first=True,dtype=float).to_numpy()]
def blocks(data,length,reps):
    y=data[VARS].to_numpy()
    x=design(data)
    # Empty calendar weeks stay empty; all sites move together.
    origin=data.issue_at.min()
    idx=((data.issue_at-origin).dt.days//7).to_numpy()
    n=idx.max()+1
    weeks=[np.flatnonzero(idx==i) for i in range(n)]
    rng=np.random.default_rng(SEED+length)
    for _ in range(reps):
        wk=(rng.integers(0,n-length+1,(int(np.ceil(n/length)),1))+np.arange(length)).ravel()[:n]
        loc=np.concatenate([weeks[i] for i in wk])
        yield corr(y[loc],x[loc])
def run(out):
    w=weekly(context=True)
    d=w[w.freshpair].dropna(subset=VARS).copy()
    n=len(d)
    check(d.issue_at.dt.year.max()<CFG['test_year'] and n>=100,'자료 시점과 표본')
    X=design(d)
    partial=corr(d[VARS].to_numpy(),X)
    raw=d[VARS].corr(method='spearman').iloc[0,1:].to_numpy()
    stats=pd.DataFrame({'field':VARS[1:],'label':NAMES,'n':n,'spearman':raw,'adjusted':partial})
    for b in (4,8):
        a=np.asarray(list(blocks(d,b,1500)))
        check(np.isfinite(a).all(),'재표집 실패')
        stats[f'low{b}'],stats[f'high{b}']=np.quantile(a,[.025,.975],axis=0)
    table(stats,out/'rank_associations.csv')
    rows=[]
    for tag,g in [('exact7',d[d.correct7]),*[(f'omit_{i}',d[d.year!=i]) for i in sorted(d.year.unique())],*d.groupby('site_id')]:
        vals=corr(g[VARS].to_numpy(),design(g))
        rows.append([tag,len(g),g.issue_at.nunique(),*vals])
    table(pd.DataFrame(rows,columns=['slice','n','dates']+VARS[1:]),out/'robustness.csv')
    # Pairwise matrices and available sample sizes.
    q=w[w.freshpair][VARS+['wind_7d','sunshine_7d','dam_rain_7d','level_last','storage_pct_7d','outflow_7d']].copy()
    valid=q.notna().astype(int)
    table((valid.T@valid).rename_axis('field').reset_index(),out/'pair_counts.csv')
    table(q.corr(method='spearman').rename_axis('field').reset_index(),out/'spearman.csv')
    q[['target_cells','cells_last']]=np.log1p(q[['target_cells','cells_last']])
    table(q.corr().rename_axis('field').reset_index(),out/'pearson_log.csv')
    # Dependence check uses exact calendar offsets without collapsing gaps.
    pairs=[]
    for k in range(1,9):
        a=w.dropna(subset=['target_cells'])[KEY+['target_cells']]
        z=a.merge(a.assign(issue_at=a.issue_at+pd.Timedelta(weeks=k)),on=KEY,validate='1:1')
        for site,g in z.groupby('site_id'):
            pairs.append([site,k,len(g),g.target_cells_x.corr(g.target_cells_y,method='spearman')])
    table(pd.DataFrame(pairs,columns=['site','weeks','pairs','rho']),out/'calendar_lags.csv')
    plt=style()
    fig,ax=plt.subplots(figsize=(10.3,4.8))
    ax.grid(False);ax.grid(axis='x',color='#dde6f5')
    ypos=np.arange(len(raw))[::-1]
    ax.scatter(raw,ypos+.11,s=55,c='#9aabc5',label='단순 순위상관')
    ax.errorbar(partial,ypos-.11,xerr=[partial-stats.low8,stats.high8-partial],fmt='o',lw=2,capsize=4,color='#255ade',label='보정 순위상관과 8주 블록 구간')
    ax.set_yticks(ypos,NAMES);ax.set_ylim(-.6,4.9);ax.axvline(0,color='#8295a9',lw=1)
    ax.set_title('다음 채수 세포수와의 관계는 지점과 계절을 고려하면 달라진다',loc='left')
    ax.legend(loc='lower right')
    figure(plt,fig,out/'rank.png',f'2017~2025년 · 최근 채수 14일 이내 공통 {n}개 지점·주 · 지점, 연도, 월 고정효과 · 이동블록 1,500회 · 2.5~97.5백분위')
    labels=stats[['label','spearman','adjusted','low8','high8']].round(3)
    labels.columns=['변수','단순','보정','8주 하한','8주 상한']
    write(out/'README.md',f"""# 04 · 계절이 겹쳐 보인 관계를 분리하기

2017~2025년 다음 채수 정답과 14일 이내 공개 관측이 있는 {w.freshpair.sum()}행에서 다섯 변수 중 결측이 있는 행을 제외했다. 같은 {n}개 지점·주, {d.issue_at.nunique()}개 발행일에서 비교했다. 2026년은 포함하지 않았다.

{md(labels)}

![단순 상관과 보정 상관](rank.png)

세포수와 최근 수온의 순위상관은 {raw[1]:.3f}에서 {partial[1]:.3f}로 낮아졌다. 같은 시기에 함께 변하는 성분이 섞여 있다는 신호다. 최근 세포수의 보정 상관은 {partial[0]:.3f}였다. 유입량은 최근 창보다 한 주 앞선 창과의 보정 상관이 컸다. 이는 탐색 결과다. 공표 지연이 미확인인 외부 자료의 예측 효과나 생태학적 인과를 뜻하지 않는다.

## 계산과 재검토

- 목표와 각 변수의 순위에 지점·연도·월 범주별 더미와 상수를 회귀한 뒤 잔차끼리 상관계수를 구했다. 기상·유입량의 최근 창은 발행 8~2일 전, 그 전 창은 15~9일 전이다. 같은 댐 값이 세 지점에 반복된다.
- 달력상 연속한 4주, 8주 블록을 각각 1,500번 복원추출했다. 같은 월요일의 지점을 묶고 공백 주도 포함했다. 매번 순위와 회귀를 다시 구했다. 표의 양끝은 8주 블록 분포의 2.5·97.5백분위다. 여러 변수 중 후보를 탐색하므로 개별 유의성으로 채택을 결정하지 않았다.
- [정확히 7일 뒤, 지점 분리, 연도 하나씩 제외](robustness.csv), [두 블록 길이](rank_associations.csv), [같은 지점에서 달력 1~8주 떨어진 관측 쌍](calendar_lags.csv)을 대조한다. 직전 관측 행을 무조건 직전 주로 처리하지 않았다.
- [Pearson](pearson_log.csv)은 두 세포수 열에 ln(1+x)를 적용했고 [Spearman](spearman.csv)은 원자료 순위를 썼다. 이 두 행렬은 [쌍별 유효 표본 수](pair_counts.csv)를 쓰므로 위 공통 표본 표와 구분한다. 수위와 저수율의 Pearson r은 {q.level_last.corr(q.storage_pct_7d):.3f}다.

출처는 02단계 개발용 입력·정답과 탐색용 K04·K06 일 자료 집계다.
""")
    return {'common_n':n,'dates':int(d.issue_at.nunique()),'bootstrap_each':1500,'blocks':[4,8]}

