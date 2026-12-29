"""Form a review queue from the issue-time record only. Outcomes are separate."""
from explain import FAMILIES
from replay import *

ACTIONS = [
    ('gap', '자료 보류', '관측 담당', '최근 채수일 또는 게시일을 재확인하고 누락 사유를 기록한다.',
     '최근 14일 이내 공개 시료가 없거나 최신 기록이 상충한다. 공식 공지 확인은 계속한다.'),
    ('rise', '상향 신호', '상황 담당', '원문에서 발효 시각과 현재 단계를 확인하고 최근 관측 이력을 대조한다.',
     '현재가 경계 미만이고 상향 점수가 개발 임계값 이상이다. 담당자가 검토할 후보로 남긴다.'),
    ('high', '고농도 예측', '수질 담당', '최근 시료와 다음 채수 일정, 결과가 공개될 경로를 확인한다.',
     '다음 채수의 예측 구간이 1만 세포/mL 이상이다. 공식 발령 여부는 별도로 확인한다.'),
    ('watch', '발령 확인', '상황 담당', '공식 단계가 유효한지, 다음 발표 일정과 인수인계 기록이 있는지 확인한다.',
     '현재 관심 또는 경계가 발효 중이다. 신호가 없어도 공식 공지를 우선한다.'),
    ('routine', '정기 확인', '관측 담당', '다음 게시 시각을 확인하고 관측 공백과 새 공지를 주기적으로 확인한다.',
     '이번 주 추가 신호가 없다. 급상승을 놓칠 수 있어 통상 확인 절차를 유지한다.')
]
STEPS = ['공식 발령문과 발효 시각 대조', '채수일과 공개일, 지점 코드 대조', '다음 확인 대상과 보류 사유 기록']
PRESENT = ['site_id','issue_at','state_asof','cells_last','cells_age_days','sample_date',
           'cells_available_at','water_temp_last','water_temp_age_days','chla_last','chla_age_days',
           'source_file','quality']


def queue(w, pred, plans):
    check(list(w.columns)==PRESENT, '사후 열을 전달하지 않는다')
    f = w.copy()
    f['source_id'] = f.source_file.str.extract(r'^(\d+)_')[0]
    f = f.drop(columns='source_file')
    for t, spec in plans.items():
        items = subset(pred,t,spec)
        cols = {'pred':t}
        if t == 'up':
            cols['p1'] = 'rise_score'
        if t == 'cells':
            cols.update(p0='band_low',p1='band_mid',p2='band_high')
        f = f.merge(items[KEY+list(cols)].rename(columns=cols),on=KEY,validate='1:1')
    check(len(f)==len(w) and not f.duplicated(KEY).any(), '대상 누락')
    check(f.cells_age_days.notna().all() and f.source_id.notna().all(), '입력 근거 누락')
    check(f.stage.eq(f.state_asof).all(), '유지 방식 대조')
    check(pd.to_datetime(f.cells_available_at).lt(f.issue_at).all(),'알림 근거 공개일')
    f['defer'] = f.quality.ne('recent')
    f['rise'] = f.up.eq(1)&~f.defer
    f['high'] = f.cells.eq(2)&~f.defer
    f['official'] = f.state_asof.gt(0)
    f['review'] = f.rise | f.high
    f['action'] = np.select([f.defer, f.rise, f.high, f.official],
                            ['gap','rise','high','watch'], default='routine')
    check(not (f.review&f.defer).any() and (f.review==f.action.isin(['rise','high'])).all(), '보류 우선')
    f['target'] = f.issue_at+pd.Timedelta(days=7)
    return f


def workloads(f, out):
    rows = []
    alternatives = [
        ('기존 발령 확인', f.official), ('상향 신호만', f.rise),
        ('고농도 예측만', f.high), ('두 신호 중 하나 이상', f.review),
        ('기존 발령 또는 추가 신호', f.official | f.review),
        ('공개 관측 확보 필요', f.defer)
    ]
    for label, flag in alternatives:
        group = flag.groupby(f.issue_at).sum()
        rows.append(dict(policy=label, jobs=int(flag.sum()), total=len(f), weeks=int(group.gt(0).sum()),
                         peak=int(group.max()), added=int((flag&~f.official).sum()),
                         overlap=int((flag&f.official).sum())))
    df = pd.DataFrame(rows)
    table(df, out/'workload.csv')
    counts = f.groupby('action').agg(jobs=('site_id','size'), dates=('issue_at','nunique'),
        in_effect=('official','sum'), additional=('review','sum')).reset_index()
    check(counts.jobs.sum()==len(f), '점검표 합계')
    table(counts,out/'queue_counts.csv')
    return df


def records(frame):
    return json.loads(frame.to_json(orient='records',date_format='iso',force_ascii=False,
                                    date_unit='s', double_precision=10))


def pack(f, truth, plans):
    # Separate hindsight keys. Nothing from truth is used to rank or assign a desk.
    recent = f.sort_values(['issue_at','site_id']).copy()
    actual = truth[KEY+['state_t7','target_sample_date','target_cells','target_band',
                         'target_chla','notice_hours','change_date','board_id','entry']].copy()
    for frame in (recent,actual):
        for c in frame.select_dtypes(include=['datetime']).columns:
            frame[c] = frame[c].dt.strftime('%Y-%m-%d')
    shp = readpanel(private(7)/'contributions.csv')
    labels = {k:v[0] for k,v in FAMILIES.items()}
    attributions = {}
    for r in shp.to_dict('records'):
        key = r['site_id']+r['issue_at'].strftime('%Y-%m-%d')
        values = {labels[k]:round(r[k],8) for k in labels if pd.notna(r[k])}
        attributions.setdefault(key,{})[r['task']] = dict(base=round(r['base'],8), parts=values)
    check(len(attributions)==len(recent) and all(len(v)==4 for v in attributions.values()), '설명 누락')
    scores = pd.read_csv(DIRS[7]/'test_scores.csv')
    first = pd.read_csv(DIRS[6]/'selected_and_baseline.csv')
    sites = pd.read_csv(META/'site_mapping.csv')[['site_id','g_code','lat','lon']]
    check(set(sites.site_id)==set(SITES) and len(sites)==len(SITES),'지점 좌표')
    return dict(rows=records(recent), outcomes=records(actual), explanations=attributions,
                sites=records(sites), actions=ACTIONS, checks=STEPS, models=plans,
                development=records(first), scores=records(scores), age=CFG['age_warning_days'],
                cutoffs=CFG['cell_cutpoints'], status='연구용 · 2026년 과거 재생',
                weeks=sorted(recent.issue_at.unique().tolist()), groups=records(pd.read_csv(DIRS[7]/'test_groups.csv').query('facet=="지점"')),
                validation=load(DIRS[7]/'evaluation.json'))
