"""Metrics are defined on site-weeks, with dates kept together in resampling."""
from learn import *
from sklearn.metrics import average_precision_score

def ratio(a,b):
    return float(a/b) if b else np.nan
def mf1(a,b,k):
    cm=np.bincount(a*k+b,minlength=k*k).reshape(k,k)
    if np.any(cm.sum(axis=1)==0):return np.nan
    return np.mean(2*cm.diagonal()/(cm.sum(axis=0)+cm.sum(axis=1)))
def event_scores(y,f):
    tp=int((y&f).sum());fn=int((y&~f).sum());fp=int((~y&f).sum());tn=int((~y&~f).sum())
    return {'positive':tp+fn,'tp':tp,'fn':fn,'fp':fp,'tn':tn,'recall':ratio(tp,tp+fn),
            'precision':ratio(tp,tp+fp),'fpr':ratio(fp,fp+tn),'F2':ratio(5*tp,5*tp+4*fn+fp)}
def flags(df,task):
    if task=='stage':return df.truth.gt(df.state_asof),df.pred.gt(df.state_asof)
    if task=='cells':return df.truth.eq(2),df.pred.eq(2)
    if task=='up':return df.truth.eq(1),df.pred.eq(1)
    raise ValueError(task)
def choose_labels(d,task,threshold):
    q=d.copy()
    if task=='up':q['pred']=q.p1.ge(threshold).astype(int)
    return q
def score(d,task):
    d=d[d.truth.notna()].copy()
    check(len(d)>0,'평가 표본 없음')
    ans=dict(n=len(d),weeks=d.issue_at.nunique())
    a,b=d.truth.to_numpy(),d.pred.to_numpy()
    if task in REG:
        e=a-b
        return dict(ans,mae=float(np.abs(e).mean()),rmse=float(np.sqrt(np.mean(e**2))),bias=float(-e.mean()))
    a,b=a.astype(int),b.astype(int)
    k=2 if task=='up' else 3
    index=d.site_id.to_numpy()
    site=[mf1(a[index==s],b[index==s],k) for s in SITES]
    ans.update(accuracy=(a==b).mean(),site_macro=np.mean(site),pooled_macro=mf1(a,b,k))
    y,f=flags(d,task)
    ans.update(event_scores(y.to_numpy(),f.to_numpy()))
    if task=='up':p=d.p1
    elif task=='cells':p=d.p2
    else:p=(d.state_asof.eq(0)*d.p1)+(d.state_asof.lt(2)*d.p2)
    top=d.entry if task=='cells' else (y&d.state_asof.eq(1))
    ans.update(event_n=int(top.sum()),event_hit=int((top&f).sum()),brier=np.mean((p-y.astype(float))**2),
        ap=average_precision_score(y,p) if y.nunique()==2 else np.nan)
    return ans
def compare(preds):
    rows=[]
    for (task,model),q in preds.groupby(['task','model'],sort=False):
        for t in (CFG['grid_up'] if task=='up' and model!='hold' else [.5]):
            d=choose_labels(q,task,t)
            stats=score(d,task)
            viable=task not in ('cells','up') or stats['fpr']<=CFG['max_high_fpr' if task=='cells' else 'max_up_fpr']
            rows.append(dict(task=task,model=model,threshold=t if task=='up' else np.nan,within_limit=viable,**stats))
    return pd.DataFrame(rows)
def rank_options(tbl,task):
    opts=tbl.query("task == @task").copy()
    by={'stage':['site_macro','recall','fp'],'up':['F2','recall','fp'],'cells':['site_macro','event_hit','fp'],
        'count':['mae','rmse'],'chla':['mae','rmse']}[task]
    if by[0]=='site_macro' and not opts.site_macro.notna().any():by=['pooled_macro',*by[1:]]
    if not opts.within_limit.any():by=['fpr',*by]
    by=['within_limit',*by]
    return opts.sort_values(by,ascending=[c in ('fpr','fp','mae','rmse') for c in by],kind='stable')
def winner(tbl,task):
    r=rank_options(tbl,task).iloc[0]
    spec=next(z for z in configurations(task) if z['name']==r.model).copy()
    return dict(spec,threshold=float(r.threshold) if task=='up' else None,within_limit=bool(r.within_limit))
def subset(q,task,spec):
    return choose_labels(q[q.task.eq(task)&q.model.eq(spec['name'])],task,spec['threshold'])
def compare_folds(preds,selected):
    rows=[]
    for t,s in selected.items():
        for model in dict.fromkeys([s['name'],'hold']):
            d=subset(preds,t,{**s,'name':model})
            for key in ['year','site_id','quality']:
                for val,z in d.groupby(key):
                    if z.truth.notna().any():
                        rows.append({'task':t,'model':model,'axis':key,'group':str(val),**score(z,t)})
    return pd.DataFrame(rows)
def summary(df):
    ans=[]
    for t in LABELS:
        for row in df[df.task.eq(t)].itertuples():
            if t in REG:
                ans.append([t,row.model,row.n,f'MAE {row.mae:.3f}',f'RMSE {row.rmse:.3f}',''])
            else:
                qual=row.F2 if t=='up' else row.site_macro
                q='F2' if t=='up' else 'F1'
                if pd.isna(qual):q='전체 F1';qual=row.pooled_macro
                ans.append([t,row.model,row.n,f'{q} {qual:.3f}' if pd.notna(qual) else '산출 불가',f'{row.tp:.0f}/{row.positive:.0f}',f'{row.fp:.0f}'])
    return md(pd.DataFrame(ans,columns=['과제','모델','표본','주 지표','적중/실제 또는 오차','오탐']))

