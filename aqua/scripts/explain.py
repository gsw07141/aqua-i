"""Enumerate all subsets of feature families for the frozen prediction functions."""
from math import factorial

from replay import *

FAMILIES = {
    'location': ('지점', BASE[:3]),
    'calendar': ('계절', BASE[3:]),
    'level': ('현재 공식 단계', ST),
    'observation': ('세포수와 경과일', LAG),
    'quality': ('수온과 클로로필', WATER),
    'change': ('변화와 관측 간격', TREND[:4]),
    'network': ('세 지점 요약', TREND[4:])
}


def value(model, t, features, cols):
    pred = forecast(model, t, features)
    if t == 'up':
        return np.where(features[:,cols.index('current')] == 2, 0., pred[:,1])
    if t == 'cells':
        return pred[:,2]
    check(t in REG, '설명 대상 모델 확인')
    return pred


def shapley(model, task, cols, test_x, background):
    # v(S) is the mean prediction on hybrids that keep S from this observation
    # and all remaining families together from one training observation.
    groups = {k:[cols.index(f) for f in names if f in cols]
              for k, (_, names) in FAMILIES.items() if set(names) & set(cols)}
    check(sorted(sum(groups.values(), [])) == list(range(len(cols))), '설명 변수 중복·누락')
    k = len(groups)
    width = 1 << k
    n, p = test_x.shape
    game = np.empty((n, width))
    for mask in range(width):
        x = np.broadcast_to(background, (n, len(background), p)).copy()
        for j, idx in enumerate(groups.values()):
            if mask & (1 << j):
                x[:, :, idx] = test_x[:, None, idx]
        out = value(model, task, x.reshape(-1,p), cols)
        game[:,mask] = out.reshape(n,-1).mean(axis=1)
    phi = {}
    for j, name in enumerate(groups):
        pieces = np.zeros(n)
        for mask in range(width):
            if mask & (1 << j):
                continue
            a = mask.bit_count()
            weight = factorial(a) * factorial(k-a-1) / factorial(k)
            pieces += weight * (game[:,mask | (1 << j)] - game[:,mask])
        phi[name] = pieces
    return game[:,0], game[:,-1], pd.DataFrame(phi)


def explain(q, plans, out):
    w = ready(True)
    test = w[w.year.eq(YEAR)].sort_values(KEY)
    contributions, stats, checks = [], [], []
    for task, spec in plans.items():
        if spec['name'] == 'hold':
            check(task == 'stage', '유지 기준 이외의 직접 설명 필요')
            check(subset(q,task,spec).pred.eq(subset(q,task,spec).state_asof).all(), '유지 설명 불일치')
            continue
        tr, _ = masks(w, task, YEAR)
        model_file = private(7) / 'estimators' / f"{task}_{spec['name']}.joblib"
        bundle = joblib.load(model_file)
        cols = bundle['columns']
        check(cols == columns(spec['pack'], task) and bundle['spec'] == spec,'설명 모형 대조')
        x = test[cols].to_numpy(dtype=float)
        actual = subset(q, task, spec).sort_values(KEY)
        field = {'up':'p1', 'cells':'p2'}.get(task, 'pred')
        target = actual[field].to_numpy()
        for seed in [SEED, SEED+1]:
            bg = w.loc[tr].sample(24, random_state=seed)
            check(bg.issue_at.dt.year.max() < YEAR, '배경 표본 연도')
            base, pred, parts = shapley(bundle['model'], task, cols, x, bg[cols].to_numpy(dtype=float))
            err = float(np.max(np.abs(target - base - parts.sum(axis=1).to_numpy())))
            check(err < 1e-6 and np.allclose(pred, target, atol=1e-6), '기여값 합·고정 예측 대조')
            checks.append(dict(task=task, seed=seed, reference_rows=len(bg), rows=len(pred),
                               subsets=2**len(parts.columns), max_error=err))
            for key in parts:
                stats.append(dict(task=task, output=field, seed=seed, group=key,
                                  label=FAMILIES[key][0], baseline=base.mean(),
                                  mean_abs=parts[key].abs().mean(), mean=parts[key].mean(),
                                  n=len(pred)))
            if seed == SEED:
                a = test[KEY].reset_index(drop=True).assign(task=task, base=base, score=pred)
                contributions.append(pd.concat([a, parts], axis=1))
    z = pd.concat(contributions, ignore_index=True)
    table(z, private(7) / 'contributions.csv')
    stats = pd.DataFrame(stats).sort_values(['task','seed','mean_abs'], ascending=[True,True,False])
    table(stats, out / 'shap_summary.csv')
    table(pd.DataFrame(checks), out / 'shap_check.csv')
    return stats[stats.seed.eq(SEED)], max(v['max_error'] for v in checks)
