"""Diagnostic only. Revisit alert burden using earlier development years exclusively."""
from replay import *


def rate_threshold(train, task, limit):
    if task == 'up':
        options = CFG['grid_up'] + [1.01]
    else:
        options = [0.] + CFG['grid_up'] + [1.01]
    if train.empty:
        return 1.01
    results = []
    for threshold in options:
        pred = apply_threshold(train, task, threshold)
        y, flag = (x.to_numpy() for x in flags(pred, task))
        cm = event_scores(y,flag)
        if np.isnan(cm['fpr']) or cm['fpr'] > limit:
            continue
        results.append((cm['F2'] if cm['positive'] else 0., -cm['fp'], -threshold))
    return -max(results)[-1] if results else 1.01


def apply_threshold(d, task, threshold):
    z = d.copy()
    if task == 'up':
        z['pred'] = z.p1.ge(threshold).astype(int)
    else:
        z.loc[z.pred.eq(2)&z.p2.lt(threshold),'pred'] = z.p1.gt(z.p0).astype(int)
    return z


def past_only_review(out):
    # Exact same earlier-year winner on both sides. Try stricter *conditional* budgets.
    d = readpanel(private(6)/'all_oof.csv')
    earlier = pd.read_csv(DIRS[6]/'earlier_year_selection.csv')
    check(d.year.max() < YEAR and earlier.year.max() < YEAR,'재검토용 연도')
    rows = []
    for t in ['up','cells']:
        strict, original = [], []
        for info in earlier[earlier.task.eq(t)].itertuples():
            cand = d[d.task.eq(t)&d.model.eq(info.chosen)]
            a = cand[cand.year.lt(info.year)]
            b = choose_labels(cand[cand.year.eq(info.year)],t,info.threshold)
            check(a.issue_at.max() < b.issue_at.min(),'대안 검토 기간 겹침')
            if t == 'up':
                cuts = [rate_threshold(a[a.state_asof.eq(i)], t, CFG['max_up_fpr']) for i in (0,1)]
                revised = pd.concat([apply_threshold(b[b.state_asof.eq(i)],t,cut)
                                     for i,cut in enumerate([*cuts,1.01])])
            else:
                cuts = [rate_threshold(a,t,CFG['max_high_fpr'])]
                revised = apply_threshold(b,t,cuts[0])
            check(set(map(tuple,b[KEY].values)) == set(map(tuple,revised[KEY].values)), '검토 표본 일치')
            for tag, x in [('planned',b),('conditional',revised)]:
                rows.append(dict(year=str(info.year), task=t, method=tag, model=info.chosen,
                                 cutoffs=' / '.join(f'{c:.2f}' for c in cuts) if tag=='conditional' else '',
                                 **score(x,t)))
            strict.append(revised)
            original.append(b)
        for tag, arrays in [('conditional',strict),('planned',original)]:
            rows.append(dict(year='2023–2025', task=t, method=tag, model='earlier_years',
                             **score(pd.concat(arrays),t)))
    note = pd.DataFrame(rows)
    table(note,out/'development_recheck.csv')
    return note[note.year.eq('2023–2025')]


def crosscheck(q, plans, summary_table):
    # Independent count based on the raw target columns, including the unscored slots.
    y = weekly('test')
    for t in ['up','cells']:
        z = y.merge(subset(q,t,plans[t])[KEY+['pred','p1','p2','p0']],on=KEY,validate='1:1')
        if t=='up':
            truth = z.state_t7.gt(z.state_asof)
            signal = z.p1.ge(plans[t]['threshold']) & z.state_asof.ne(2)
            known = z.state_t7.notna()&z.state_asof.notna()
        else:
            truth = z.target_cells.ge(CFG['cell_cutpoints'][1])
            signal = z.p2.gt(z[['p0','p1']].max(axis=1))
            known = z.target_cells.notna()
        tab = pd.crosstab(truth.loc[known],signal.loc[known]).reindex(index=[False,True],columns=[False,True],fill_value=0)
        stats = summary_table.loc[summary_table.task.eq(t)&summary_table.model.eq(plans[t]['name'])].iloc[0]
        check(np.array_equal(tab.values.ravel(), [stats.tn, stats.fp, stats.fn, stats.tp]),'오탐 한도 판정 교차 확인')
        check(signal.eq(z.pred.eq(1 if t=='up' else 2)).all(),'신호 재계산')
    return True
