"""Independently reassemble as-of inputs, never forward-fill labels."""
from core import *
import numpy as np
import pandas as pd
ONE=pd.Timedelta(days=1)
def make_history():
    raw=pd.read_csv(PRO/'samples.csv',parse_dates=['date','published','available_at','cells_dispute','water_temp_dispute','chla_dispute'])
    check(not raw.duplicated(['site','date']).any() and (raw.date<=raw.published).all(),'관측 중복/발표시차')
    check((raw.available_at==raw.published+ONE-pd.Timedelta(seconds=1)).all(),'게시일 말 기준')
    cal=pd.date_range(CFG['first_issue'],pd.Timestamp(CFG['last_target'])-7*ONE,freq='W-MON')
    a=pd.read_csv(PRO/'alerts_daily.csv',parse_dates=['date'])
    check(not a.duplicated(['site','date']).any(),'일별 단계 중복')
    areas=pd.read_csv(DATA/'interim/alert_periods.csv',parse_dates=['start','end'])
    events=pd.read_csv(DATA/'interim/alert_events.csv',parse_dates=['effective'])
    fields=['cells','water_temp','chla']
    rows=[]
    for site in SITES:
        s=raw.loc[raw.site.eq(site)].sort_values('date').reset_index(drop=True)
        h=a[a.site.eq(site)].set_index('date').stage.sort_index()
        ref=pd.Series(0,index=h.index)
        for z in areas[areas.site.eq(site)].itertuples():
            ref.loc[z.start:z.end]=z.stage
        for z in events[events.site.eq(site)].sort_values('effective').itertuples():
            ref.loc[z.effective:]=z.stage
        check((ref==h).all(),'발령 일별 재구축 '+site)
        def stage(t):
            if t.year<2025 and h[t-ONE]!=h[t]:return np.nan
            return h[t-ONE]
        dates=s.date.to_numpy(dtype='datetime64[ns]')
        pubs=s.available_at.to_numpy(dtype='datetime64[ns]')
        values={c:s[c].to_numpy(float) for c in fields}
        disputes={c:s[c+'_dispute'].to_numpy(dtype='datetime64[ns]') for c in fields}
        for t in cal:
            target=t+7*ONE
            r={'site_id':site,'issue_at':t,'target_date':target,'state_asof':stage(t),'state_t7':stage(target)}
            at=t.to_datetime64()
            days=(t.to_datetime64()-dates)/np.timedelta64(1,'D')
            for c in fields:
                ix=np.flatnonzero((pubs<at)&(days>0)&np.isfinite(values[c])&(np.isnat(disputes[c])|(at<=disputes[c])))
                if len(ix):
                    j=ix[-1]
                    r[c+'_last']=values[c][j]
                    r[c+'_age_days']=int(days[j])
                    r[c+'_available_at']=pd.Timestamp(pubs[j])
                    if c=='cells':
                        r['sample_date']=pd.Timestamp(dates[j])
                        r['source_file']=s.file.iat[j]
                    if len(ix)>1:
                        k=ix[-2]
                        r[c+'_prev']=values[c][k]
                        r[c+'_gap']=int(days[k]-days[j])
            lo,hi=CFG['cell_window_days']
            ok=(-days>=lo)&(-days<=hi)&np.isfinite(values['cells'])&np.isnat(disputes['cells'])
            ix=np.flatnonzero(ok)
            if len(ix):
                j=ix[np.argmin(abs(days[ix]+7))]
                r.update(target_sample_date=pd.Timestamp(dates[j]),lead_days=int(-days[j]),
                         target_available_at=pd.Timestamp(pubs[j]),target_cells=values['cells'][j],
                         target_chla=values['chla'][j] if np.isnat(disputes['chla'][j]) else np.nan)
            if np.isfinite(r['state_asof']) and np.isfinite(r['state_t7']):
                r['up']=int(r['state_t7']>r['state_asof'])
                if r['up']:
                    day=next(t+i*ONE for i in range(7) if h[t+i*ONE]>r['state_asof'])
                    r['change_date']=day
                    r['notice_days']=(day-t).days
                    e=events[events.site.eq(site)&events.effective.eq(day)]
                    if not e.empty:
                        r['notice_hours']=24*r['notice_days']+int(e.hour_kst.iloc[0])
                        r['board_id']=int(e.board_id.iloc[0])
            rows.append(r)
    w=pd.DataFrame(rows).sort_values(KEY)
    for name,col in [('target_band','target_cells'),('last_band','cells_last')]:
        w[name]=pd.cut(w[col],[0,*CFG['cell_cutpoints'],np.inf],labels=False,right=False)
    w['last_actual']=w.groupby('site_id').target_band.shift(1)
    w['year']=w.issue_at.dt.year
    w['month']=w.issue_at.dt.month
    w['split']=np.select([w.year.ne(w.target_date.dt.year),w.year.eq(CFG['test_year']),w.year.ge(CFG['dev_years'][0])],['boundary','final','development'],default='history')
    w['fresh']=w.cells_age_days.le(CFG['age_warning_days'])
    w['quality']=np.select([w.cells_last.isna(),~w.fresh],['missing','stale'],default='recent')
    return w,raw
def run(out):
    for z in pd.read_csv(DIRS[1]/'processed_snapshot.csv').itertuples():
        check(sha(DATA/z.file)==z.sha256,'판본 변경 '+z.file)
    w,s=make_history()
    check(w.groupby('issue_at').size().eq(3).all() and not w.duplicated(KEY).any(),'주간 키')
    check(w.issue_at.dt.weekday.eq(0).all() and w.groupby('site_id').issue_at.diff().dropna().eq(7*ONE).all(),'달력')
    old=readpanel(PRO/'weekly_integrated.csv')
    compare=['state_asof','state_t7','cells_last','water_temp_last','chla_last','target_band','target_cells','cells_age_days','lead_days']
    joined=w.merge(old[KEY+compare],on=KEY,suffixes=('','_old'),validate='1:1')
    check(len(joined)==len(w),'주간 키 대조')
    results=[]
    for col in compare:
        diff=int((~np.isclose(joined[col],joined[col+'_old'],equal_nan=True)).sum())
        results.append([col,len(w),diff])
    table(pd.DataFrame(results,columns=['field','calendar_rows','mismatches']),out/'reconstruction.csv')
    check(sum(r[2] for r in results)==0,'기존 표와 독립 재구축값 차이')
    for c in ['cells','water_temp','chla']:
        tm=w[c+'_available_at']
        check(tm.notna().eq(w[c+'_last'].notna()).all() and (tm.isna()|(tm<w.issue_at)).all(),'공개시각 위반 '+c)
    check(not w.dropna(subset=['target_cells']).duplicated(['site_id','target_sample_date']).any(),'정답 중복')
    check((w.target_sample_date.dropna()<=pd.Timestamp(CFG['last_target'])).all(),'자료 마감')
    ext=['air_temp_7d','inflow_7d','inflow_7d_prev','level_last','storage_pct_7d','wind_7d','dam_rain_7d','outflow_7d','sunshine_7d']
    w=w.merge(old[KEY+ext],on=KEY,validate='1:1')
    rev=readpanel(AN/'weekly_targets_review.csv')
    w=w.merge(rev[KEY+['review_band','retro_only']],on=KEY,validate='1:1')
    check(w.loc[w.target_band.notna(),'target_band'].eq(w.loc[w.target_band.notna(),'review_band']).all(),'연차 대조')
    truth=['target_date','target_cells','target_band','target_chla','last_actual','target_sample_date','target_available_at','state_t7','change_date','notice_days','notice_hours','up','lead_days','review_band','retro_only','board_id']
    inputs=[k for k in w if k not in truth+ext]
    for name,part in [('development',w[w.year.lt(CFG['test_year'])&w.split.ne('boundary')]),('test',w[w.split.eq('final')])]:
        table(part[inputs],private(2)/(name+'_inputs.csv'))
        table(part[KEY+truth],private(2)/(name+'_labels.csv'))
        table(part[KEY+ext],private(2)/(name+'_context.csv'))
    table(w[w.split=='boundary'][KEY+['target_date']],out/'boundary.csv')
    table(pd.DataFrame([[v,('사후 정답' if v in truth else '탐색 전용' if v in ext else '시점 정보 또는 입력 후보')] for v in w],columns=['field','role']),out/'roles.csv')
    qc=pd.read_csv(DATA/'interim/reports_all.csv')
    counts={'calendar':len(w),'unique_samples':len(s),'duplicates':int(w.duplicated(KEY).sum()),'temporal_errors':0,
            'cross_year_excluded':int(w.split.eq('boundary').sum()),'unverified_states':int(w.up.isna().sum()),
            'bad_dates_raw':int(qc.bad_date.sum()),'sample_conflicts':int(s.cells_dispute.notna().sum())}
    dump(out/'quality.json',counts)
    write(out/'README.md',f"""# 02 · 관측 시각과 예측 시각을 분리한 주간 자료

{len(qc):,}개 공지 속 관측 행에서 최초 판본으로 정리된 {len(s)}개 지점·채수일을 읽었다. 원행 중 날짜 모순 {counts['bad_dates_raw']}건과 세포수 판본 충돌 {counts['sample_conflicts']}개 지점·일을 구분했다. 정정된 날부터 해당 값은 다음 입력에 쓰지 않았고 충돌한 시료는 정답에서도 제외했다. 뒤늦은 정정으로 과거 입력을 덮어쓰지 않았다.

- 2017년 1월 2일~2026년 12월 7일 발행 기준, {w.issue_at.nunique()}개 월요일 × 3지점 = {len(w):,}행이다. 발행일과 목표일의 연도가 갈리는 {counts['cross_year_excluded']}행은 [분할 경계 목록](boundary.csv)에 남겼다. 주간 상태 한쪽이 불명확한 {counts['unverified_states']}행은 해당 경보 평가에서 뺐다.
- 채수일과 게시일을 모두 검사했다. 공지가 게시된 날의 마지막 초를 가용 시각으로 두고 월요일 00시보다 이른 관측만 허용했다. 최근값과 바로 앞선 서로 다른 채수값의 간격도 구했다. 14일이 지난 관측은 표시를 남겼다.
- 발행 5~9일 후 채수 기록에서 7일에 가장 가까운 정답을 고른다. 클로로필-a는 그 시료에 값이 있고 판본이 합치하는 경우만 평가한다. 미관측과 저농도는 다르게 처리했다.
- 공식 이력은 2024년까지 매뉴얼의 기간, 이후는 공지의 발효일을 적용했다. 공지 누락 가능성이 있고 과거 최초 공표시각 전부를 확인할 수 없어 당시 단계가 알려져 있었다고 가정한다. 전환일을 포함한 이력은 [연차 대조의 불일치 기록](../../02_data_analysis/annual_review/review.md)과 함께 해석한다.
- [재구축 대조표](reconstruction.csv)의 9개 항목이 기존 주간 표와 모두 일치했다. [열별 사용 범위](roles.csv)와 [품질 집계](quality.json)를 확인할 수 있다. 입력, 정답, 외부 자료는 개발·최종 기간별로 각각 분리해 로컬 private 폴더에만 보관했다.

출처는 01단계 가공 파일 목록의 samples, alert_periods, alert_events, alerts_daily, weekly_integrated, weekly_targets_review다.
""")
    return counts

