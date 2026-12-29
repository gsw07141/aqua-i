"""At-issue features. No label, retrospective supplement or external proxy is read here."""
from panel import *
BASE=['site_m','site_c','site_h','sin1','cos1','sin2','cos2']
ST=['current']
LAG=['log_cells','age_log','stale','missing']
WATER=['temp','log_chla','chla_age','temp_age']
TREND=['d_cells','d_temp','d_chla','gap_cells','cross_max','cross_mean','fresh_share']
RAW=['unmasked_cells','age_log','unmasked_temp','unmasked_chla']
PACKS={'season':BASE,'history':BASE+RAW,'recent':BASE+LAG,
       'water':BASE+LAG+WATER,'full':BASE+LAG+WATER+TREND}
LABELS=dict(stage='state_t7',up='up',cells='target_band',count='log_target',chla='target_chla')
NAMES={'site_m':'문의 지점','site_c':'추동 지점','site_h':'회남 지점','sin1':'연중 주기 sin','cos1':'연중 주기 cos','sin2':'반년 주기 sin','cos2':'반년 주기 cos',
'current':'현재 공식 단계','log_cells':'최근 세포수','age_log':'채수 경과일','stale':'14일 초과','missing':'측정 공백','temp':'현장 수온','log_chla':'클로로필-a','chla_age':'엽록소 경과일','temp_age':'수온 경과일','d_cells':'세포수 변화','d_temp':'수온 변화','d_chla':'엽록소 변화','gap_cells':'관측 간격','cross_max':'지점 최대 세포수','cross_mean':'지점 평균 세포수','fresh_share':'최근 관측 지점 비율','unmasked_cells':'최근 세포수(기간 제한 없음)','unmasked_temp':'수온(기간 제한 없음)','unmasked_chla':'엽록소(기간 제한 없음)'}
def columns(pack,task):
    return PACKS[pack]+(ST if task in ['stage','up'] else [])
def build(x):
    x=x.sort_values(KEY).reset_index(drop=True)
    f=x[KEY].copy()
    theta=(x.issue_at.dt.dayofyear-1)*2*np.pi/(365+x.issue_at.dt.is_leap_year.astype(int))
    for k,s in zip(BASE[:3],SITES): f[k]=x.site_id.eq(s).astype(int)
    for h in [1,2]:
        f['sin'+str(h)]=np.sin(theta*h)
        f['cos'+str(h)]=np.cos(theta*h)
    f['current']=x.state_asof
    f['age_log']=np.log1p(x.cells_age_days)
    f['missing']=x.cells_last.isna().astype(int)
    f['stale']=x.cells_age_days.gt(CFG['age_warning_days']).astype(int)
    for col,name,cur in [('cells','cells','log_cells'),('water_temp','temp','temp'),('chla','chla','log_chla')]:
        age,gap=x[col+'_age_days'],x[col+'_gap']
        val,prev=x[col+'_last'],x[col+'_prev']
        if col!='water_temp': val,prev=np.log1p(val),np.log1p(prev)
        valid=age.le(CFG['age_warning_days'])
        f[cur]=val.where(valid)
        f['unmasked_'+name]=val
        if name!='cells':f[name+'_age']=np.log1p(age)
        f['d_'+name]=(val-prev).where(valid&gap.between(1,21))
    f['gap_cells']=x.cells_gap.where(x.cells_gap.le(21)&x.cells_age_days.le(14))
    by=f.groupby('issue_at')['log_cells']
    f['cross_max']=by.transform('max')
    f['cross_mean']=by.transform('mean')
    f['fresh_share']=by.transform('count')/len(SITES)
    check(set(f.columns)==set(KEY+list(NAMES)),'허용 목록')
    return f
def ready(final=False):
    w=weekly()
    f=readpanel(private(5)/'development_features.csv')
    if final:
        w=pd.concat([w,weekly('test')],ignore_index=True)
        f=pd.concat([f,readpanel(private(5)/'test_features.csv')],ignore_index=True)
    w['log_target']=np.log1p(w.target_cells)
    w=w.merge(f,on=KEY,validate='1:1')
    return w.sort_values(KEY).reset_index(drop=True)
def masks(w,task,year):
    first=pd.Timestamp(year,1,1)
    ok=w[LABELS[task]].notna()
    if task in ('cells','count','chla'):
        ok &= w.chla_last.notna() if task=='chla' else w.cells_last.notna()
        tr=ok & (w.issue_at+pd.Timedelta(days=9)<first) & (w.target_available_at<first)
    else:
        ok &= w.state_asof.notna()
        tr=ok & (w.target_date<first)
        if task=='up': tr &= w.state_asof.lt(2)
    te=ok & w.year.eq(year)
    check(tr.sum()>0 and te.sum()>0 and not (tr&te).any(),'분할 '+str(year))
    check(w.loc[tr,'target_date'].max()<w.loc[te,'issue_at'].min(),'목표일 시차')
    check(set(w.loc[tr,'issue_at']).isdisjoint(w.loc[te,'issue_at']),'같은 주 분산')
    return tr,te
def sequences(f,cols,length=4):
    keys=pd.MultiIndex.from_frame(f[KEY])
    x=f[cols].to_numpy(dtype=float)
    blocks=[]
    for j in range(length-1,-1,-1):
        loc=keys.get_indexer(pd.MultiIndex.from_arrays([f.site_id,f.issue_at-pd.Timedelta(weeks=j)]))
        values=x[np.maximum(0,loc)].copy()
        values[loc<0]=np.nan
        blocks.append(np.c_[values, (loc>=0).astype(float)])
    return np.stack(blocks,axis=1)

