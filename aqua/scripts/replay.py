"""Open the test split once, store dated predictions, never select using its scores."""
from metrics import *

LOCK = DIRS[6] / 'selection.json'
YEAR = CFG['test_year']


def locked_models():
    verify(6)
    lock = load(LOCK)
    check(sha(RULES) == lock['protocol'] and lock['max_issue'] < str(YEAR), '선정 기간 또는 설정')
    for key, digest in lock['code'].items():
        check(sha(ROOT / 'scripts' / key) == digest, '모델 선정 코드 변경 ' + key)
    check(sha(private(6) / 'all_oof.csv') == lock['oof'], '개발 성능 자료 변경')
    check(all(a['within_limit'] for a in lock['selected'].values()), '개발 오탐 한도 미충족')
    return lock['selected']


def frozen():
    plans = locked_models()
    dest = private(7)
    snap = dest / 'test_snapshot.json'
    results = dest / 'predictions.csv'
    models = dest / 'estimators'
    if not snap.exists():
        check(not results.exists(), '잠금 파일 없는 기존 예측. 원인 확인 필요')
        models.mkdir(parents=True, exist_ok=True)
        w = ready(True)
        tasks = [(t, YEAR, v['algorithm']) for t, v in plans.items() if v['algorithm'] in NN]
        rnn_batch(w, tasks, models, final=True)
        records = []
        for t, spec in plans.items():
            keep = configurations(t)[0]
            for item in ([spec] if spec['name'] == 'hold' else [spec, keep]):
                x = fit_predict(w, t, YEAR, item, models, final=True)
                records.append(choose_labels(x, t, item.get('threshold') or .5))
        q = pd.concat(records, ignore_index=True)
        check(q.groupby(['task','model']).size().eq(w.year.eq(YEAR).sum()).all(), '최종 예측 행 수')
        check(not q.duplicated(KEY + ['model', 'task']).any(), '예측 중복')
        check(q.groupby(KEY + ['task']).truth.nunique(dropna=False).eq(1).all(), '정답 불일치')
        tmp = results.with_suffix('.tmp')
        q.to_csv(tmp, index=False, encoding='utf-8-sig', float_format='%.17g')
        tmp.replace(results)
        files = [results, *sorted(models.glob('*'))]
        dump(snap, dict(issued_at=now(), selection=sha(LOCK), script=sha(__file__),
                        protocol=sha(RULES), rows=len(q),
                        files={str(f.relative_to(dest)): sha(f) for f in files}))
    snapshot = load(snap)
    check(snapshot['selection'] == sha(LOCK) and snapshot['protocol'] == sha(RULES), '최종본 설정 변경')
    for f, digest in snapshot['files'].items():
        check(sha(dest / f) == digest, '고정 평가 파일 변경 ' + f)
    return readpanel(results), plans, snapshot


def evaluate(q):
    records = []
    for (t, model), z in q.groupby(['task','model'], sort=False):
        metrics = score(z,t)
        limit = {'up':CFG['max_up_fpr'], 'cells':CFG['max_high_fpr']}.get(t)
        records.append(dict(task=t, model=model, limit=limit,
                            within_limit=(metrics['fpr'] <= limit if limit else None), **metrics))
    return pd.DataFrame(records)


if __name__ == '__main__':
    for stage in range(7):
        verify(stage)
    predictions, _, snapshot = frozen()
    print(snapshot['issued_at'], snapshot['rows'])
    print(evaluate(predictions).round(4).to_string(index=False))
    print(weekly('test').query('up==1')[KEY+['change_date','notice_days','notice_hours','state_asof','state_t7','cells_age_days','board_id']].to_string(index=False))
