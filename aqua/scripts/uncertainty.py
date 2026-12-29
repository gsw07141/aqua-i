"""Paired circular calendar block resampling with every site kept together."""
from replay import *


def divide(a, b):
    return np.divide(a, b, out=np.full_like(a,np.nan,dtype=float), where=b>0)


def resampled_metrics(a, t, weights):
    w = weights[:, a['week'].to_numpy()]
    y = a.truth.to_numpy()
    p = a.pred.to_numpy()
    if t in REG:
        return {'mae':divide(w @ np.abs(p-y), w.sum(axis=1))}
    event, alert = (x.to_numpy() for x in flags(a,t))
    tp = w @ (event & alert)
    fp = w @ (~event & alert)
    positives = w @ event
    negatives = w @ ~event
    series = {'recall':divide(tp,positives), 'fpr':divide(fp,negatives)}
    if t == 'up':
        series['F2'] = np.where(positives>0, divide(5*tp, tp+4*positives+fp), np.nan)
    else:
        def f1(mask):
            parts = []
            for c in range(3):
                support = w @ (mask & (y==c))
                count = w @ (mask & (p==c))
                correct = w @ (mask & (y==c) & (p==c))
                parts.append(np.where(support>0, divide(2*correct,support+count), np.nan))
            return np.mean(parts,axis=0)
        series['site_macro'] = np.mean([f1(a.site_id.eq(site).to_numpy()) for site in SITES],axis=0)
        series['pooled_macro'] = f1(np.ones(len(a),bool))
    return series


def uncertainty(q, plans, out, reps=1500):
    weeks = pd.DatetimeIndex(q.issue_at.unique()).sort_values()
    count = len(weeks)
    check(np.all(weeks[1:] - weeks[:-1] == pd.Timedelta(weeks=1)), '주간 달력 불연속')
    q = q.loc[q.truth.notna()].copy()
    q['week'] = weeks.get_indexer(q.issue_at)
    rng = np.random.default_rng(SEED)
    records = []
    for block in [4,8]:
        starts = rng.integers(0,count,(reps, int(np.ceil(count/block)),1))
        dates = ((starts+np.arange(block)) % count).reshape(reps,-1)[:,:count]
        counts = np.array([np.bincount(ix,minlength=count) for ix in dates])
        w = np.vstack([np.ones(count),counts])
        for t, spec in plans.items():
            model = spec['name']
            reference = q[q.task.eq(t)&q.model.eq('hold')].sort_values(KEY)
            selected = q[q.task.eq(t)&q.model.eq(model)].sort_values(KEY)
            check(np.array_equal(selected[KEY].values,reference[KEY].values), '짝비교 표본')
            a = resampled_metrics(selected,t,w)
            b = resampled_metrics(reference,t,w)
            measured = score(selected, t)
            for metric, v in a.items():
                check(np.isclose(v[0],measured[metric], equal_nan=True),'원표본 재계산 ' + metric)
                for method, z in [('selected',v), ('selected_minus_hold',v-b[metric])]:
                    good = z[1:][np.isfinite(z[1:])]
                    low, high = np.percentile(good,[2.5,97.5]) if len(good) else [np.nan]*2
                    records.append(dict(task=t, model=model, method=method, metric=metric,
                                        block_weeks=block, estimate=z[0], low=low, high=high,
                                        valid=len(good), draws=reps))
    df = pd.DataFrame(records)
    table(df, out / 'block_intervals.csv')
    return df


def audits(q, plans, out):
    groups, matrices, bins, timings, abstain = [], [], [], [], []
    w = weekly('test')
    for (task, model), z in q.groupby(['task','model'],sort=False):
        known = z.loc[z.truth.notna()].copy()
        for field, g in [('지점',known.site_id), ('월', known.issue_at.dt.month),
                         ('단계',known.state_asof),('공개 관측',known.quality),
                         ('발행 후 채수일',known.lead_days if task in REG+('cells',) else None)]:
            if g is None:
                continue
            for category, rows in known.groupby(g):
                groups.append(dict(task=task, model=model, facet=field, group=category, **score(rows,task)))
        for purpose, condition in [('all',np.ones(len(z),bool)), ('recent',z.quality.eq('recent')),
                                    ('defer',z.quality.ne('recent'))]:
            active = z[condition]
            a = score(active,task) if active.truth.notna().any() else {}
            abstain.append(dict(task=task, model=model, policy=purpose, cases=len(active),
                                total=len(z), labeled_total=len(known), **a))
        if task in REG:
            continue
        k = 2 if task=='up' else 3
        for truth in range(k):
            for guess in range(k):
                matrices.append(dict(task=task,model=model,truth=truth,pred=guess,
                                     n=int((known.truth.eq(truth)&known.pred.eq(guess)).sum())))
        if task=='stage' or model=='hold':
            continue
        col = 'p1' if task=='up' else 'p2'
        y, f = flags(known,task)
        known['actual'] = y.astype(int)
        for i in range(5):
            grp = known[np.minimum((known[col]*5).astype(int),4)==i]
            bins.append(dict(task=task,model=model,lower=i/5,upper=(i+1)/5,n=len(grp),
                             positives=grp.actual.sum(),avg_score=grp[col].mean(),event_rate=grp.actual.mean()))
        cases = known.merge(w[KEY+['target_sample_date','change_date','notice_hours','board_id','target_cells',
                                   'cells_last','sample_date','state_t7']],on=KEY,validate='1:1')
        y, f = flags(cases,task)
        cases['result'] = np.select([y&f, y&~f, ~y&f],['TP','FN','FP'],default='TN')
        table(cases,private(7)/f'{task}_audit.csv')
        for offset in (0,1,2):
            prev = z[KEY+['pred']].copy()
            prev['issue_at'] += pd.Timedelta(weeks=offset)
            prev['detected'] = prev.pred.eq(1 if task=='up' else 2)
            hits = cases[cases.actual.eq(1) if task=='up' else cases.entry].merge(
                prev[KEY+['detected']],on=KEY,how='left',validate='1:1')
            dur = hits.notice_hours if task=='up' else 24*hits.lead_days
            timings.append(dict(task=task, offset_weeks=offset, events=len(hits),
                                available=hits.detected.count(), hits=hits.detected.sum(),
                                min_hours=dur.min()+168*offset, max_hours=dur.max()+168*offset))
    table(pd.DataFrame(groups),out/'test_groups.csv')
    table(pd.DataFrame(matrices),out/'confusion.csv')
    table(pd.DataFrame(bins),out/'reliability.csv')
    table(pd.DataFrame(timings),out/'event_lead.csv')
    df = pd.DataFrame(abstain)
    table(df,out/'coverage.csv')
    return df
