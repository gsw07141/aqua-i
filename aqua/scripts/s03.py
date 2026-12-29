from panel import *
def summaries(df,fields):
    g=df.groupby(fields,as_index=False,observed=True).agg(calendar=('issue_at','size'),valid_state=('up','count'),up=('warn','sum'),measured=('target_band','count'),usable=('eligible','sum'),recent_pair=('freshpair','sum'),strict7=('correct7','sum'),high=('above','sum'),onset=('entry','sum'),age_median=('cells_age_days','median'))
    g['coverage']=g.measured/g.calendar
    g['observed_high_rate']=g.high/g.measured.replace(0,np.nan)
    check(g.calendar.sum()==len(df) and g.measured.sum()==df.target_band.count(),'분모 검산')
    return g
def run(out):
    w=weekly()
    v=w[w.split.eq('development')].copy()
    for frame,tag in [(w,'all'),(v,'validation')]:
        for keys in [['year'],['month'],['site_id'],['year','month'],['year','site_id'],['quality']]:
            table(summaries(frame,keys),out/(tag+'_'+'_'.join(keys)+'.csv'))
    table(w[['target_cells','target_chla','cells_age_days','water_temp_last']].describe(percentiles=[.1,.25,.5,.75,.9,.95]).rename_axis('stat').reset_index(),out/'distribution.csv')
    shifts=v.groupby(['state_asof','state_t7'],as_index=False).size()
    check(shifts['size'].sum()==v.up.count(),'전환 수')
    table(shifts,out/'transition_matrix.csv')
    table(v[v.warn].groupby(['notice_days','state_asof','state_t7'],as_index=False).size(),out/'effective_lag.csv')
    events=v[v.entry|v.warn]
    table(events[KEY+['state_asof','state_t7','cells_age_days','last_actual','target_band','entry','warn','notice_days','change_date']],private(3)/'casebook.csv')
    pair=v[v.eligible]
    edges=pd.crosstab(pair.target_band,pair.state_t7).reindex(index=[0,1,2],columns=[0,1,2],fill_value=0)
    table(edges.rename_axis('band').reset_index(),out/'target_vs_stage.csv')
    seasons=summaries(w,['year','month']).pivot(index='year',columns='month',values='coverage')*100
    plt=style()
    fig,ax=plt.subplots(figsize=(11,5.8))
    ax.grid(False)
    h=ax.imshow(seasons,cmap='Blues',vmin=0,vmax=100,aspect='auto')
    ax.set_xticks(np.arange(12),[f'{m}월' for m in seasons.columns])
    ax.set_yticks(np.arange(len(seasons)),seasons.index)
    for (i,j),val in np.ndenumerate(seasons.to_numpy()):
        ax.text(j,i,f'{val:.0f}',ha='center',va='center',color='white' if val>55 else '#243c59',fontsize=10)
    ax.set_title('발행 월별 다음 채수 정답 확보율 (%)',loc='left')
    figure(plt,fig,out/'coverage.png','금강청 현황표 · 2017~2025년 · 각 연월의 유효 목표 채수 건수 ÷ 해당 지점·주 수 × 100 · 연도 경계 제외')
    fig,axes=plt.subplots(3,1,figsize=(12,7.3),sharex=True,sharey=True)
    for ax,(site,color) in zip(axes,zip(SITES,['#2c64de','#009f97','#8055d9'])):
        q=v[v.site_id.eq(site)]
        ax.plot(q.issue_at,np.log10(q.target_cells+1),lw=1.75,color=color,marker='o',ms=3)
        ax.axhline(np.log10(10001),color='#e9684e',ls='--',lw=1)
        ax.plot(q.loc[q.entry,'issue_at'],np.log10(1+q.loc[q.entry,'target_cells']),'o',mec='#da633a',mew=2,mfc='white',ms=7)
        ax.set_ylabel(site)
        ax.set_yticks([0,2,3,4,5],['0','99','999','9,999','99,999'],fontsize=9)
    axes[0].set_title('다음 채수의 유해남조류 세포수와 신규 진입',loc='left')
    axes[-1].set_xticks(pd.date_range('2022-01-01','2026-01-01',freq='6MS'),[d.strftime('%Y.%m') for d in pd.date_range('2022-01-01','2026-01-01',freq='6MS')])
    figure(plt,fig,out/'series.png','금강청 현황표 · 가로축은 발행일, 세로축은 세포/mL (1을 더한 로그 눈금) · 빈 구간은 미관측 · 주황색 원은 1만 이상 신규 진입')
    table(v.groupby(['site_id','quality'],as_index=False).agg(rows=('issue_at','size'),up=('warn','sum'),events=('entry','sum')),out/'age_by_site.csv')
    ttl=int(v.warn.sum()); onset=int(v.entry.sum()); overlap=int((v.warn&v.entry).sum())
    check(edges.values.sum()==len(pair) and overlap<=min(ttl,onset),'실측 및 공식 단계 대조')
    by=summaries(v,['site_id'])[['site_id','calendar','up','usable','high','onset']]
    by.columns=['지점','발행 건수','공식 상향','농도 평가 가능','고농도','신규 진입']
    lag=v.loc[v.warn,'notice_days'].astype(int).value_counts().sort_index()
    write(out/'README.md',f"""# 03 · 계절별 관측 공백과 전환 사건

![발행월별 확보율](coverage.png)

2017~2025년 연도 경계를 뺀 {len(w):,}개 지점·주 중 {w.target_band.count()}건에 다음 채수 정답이 있다. 확보율은 {w.target_band.notna().mean():.1%}다. 1~3월은 {w.loc[w.month.le(3),'target_band'].count()}건이다. 채수 표본에 나타난 비율을 연중 발생률로 확대할 수 없다.

## 개발 평가 기간에 무엇을 놓칠 수 있나

{md(by)}

- 2022~2025년 발행분 중 다음 월요일도 같은 연도인 {len(v)}개 지점·주를 사용했다. 공식 상향 {ttl}건은 {v.loc[v.warn,'issue_at'].nunique()}개 월요일에 걸쳐 있다. 고농도 신규 진입은 {onset}건, 같은 주에 두 사건이 겹친 경우는 {overlap}건이다. 신규 진입은 이전 주와 이번 주 정답이 모두 있고 1만 미만에서 이상으로 바뀐 경우다.
- 다음 실측과 최근 공개 입력이 모두 있는 {len(pair)}건에서 농도와 공식 단계의 등급 번호가 다른 경우가 {int((pair.target_band!=pair.state_t7).sum())}건이다. 실측은 채수 결과, 공식 단계는 복원한 발효 이력을 사용한다. 과제별로 성능표를 나눈 이유다.
- 발행일부터 실제 단계 상승일까지의 일자 차이는 {', '.join(f'{k}일 {n}건' for k,n in lag.items())}이다. 월요일 기준 7일 뒤 상태가 목표이므로 발령을 7일 전에 모두 예고했다고 해석할 수 없다.
- 최근 채수 14일 이내인 주는 {v.fresh.sum()}/{len(v)}건이다. 기존 관측값을 길게 유지하면 계절이 바뀐 뒤에도 과거 값이 남는다. 2025년 추동의 경우 최장 {int(v[v.site_id.eq('추동')&v.year.eq(2025)].cells_age_days.max())}일이다. 07에서 예측을 보류한 수와 보류 중 사건 수를 별도로 보고한다.

![채수 시계열](series.png)

출처는 [02 자료 사전](../02_processing/roles.csv), [지점별 수치](validation_site_id.csv), [월별 수치](validation_month.csv), [단계 전환](transition_matrix.csv), [발효 시차](effective_lag.csv)와 [농도·단계 교차표](target_vs_stage.csv)다. 단위는 지점·주이며 시간대는 KST다. 이전 브랜치의 624행 중 연도 경계 9행을 제외한 비교다.
""")
    return {'development_calendar':len(v),'paired':len(pair),'up':ttl,'onsets':onset,'both':overlap}

