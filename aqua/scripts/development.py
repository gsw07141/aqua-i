"""Fit only on the development snapshot. Persist checkpoints with code and input identity."""
from prepare_nn import prepare
from metrics import *
def candidate_outputs():
    w=ready()
    check(w.year.max()<2026 and w.issue_at.max()<pd.Timestamp('2026-01-01'),'개발 자료 연도')
    d=prepare(w)
    sig=[sha(p) for p in [Path(__file__), ROOT/'scripts/learn.py', ROOT/'scripts/features.py',
                        d/'snapshot.json',DIRS[5]/'gate.json',DIRS[2]/'gate.json',RULES]]
    stamp=hashlib.sha256(''.join(sig).encode()).hexdigest()[:12]
    out=CACHE/('oof_'+stamp)
    out.mkdir(exist_ok=True)
    chunks=[]
    for task in LABELS:
        specs=configurations(task)
        for year in CFG['dev_years']:
            file=out/f'{task}_{year}.csv'
            if file.is_file() and file.with_suffix('.sha').exists() and sha(file)==file.with_suffix('.sha').read_text().strip():
                block=readpanel(file)
            else:
                block=pd.concat([fit_predict(w,task,year,s,d) for s in specs],ignore_index=True)
                table(block,file)
                write(file.with_suffix('.sha'),sha(file))
                block=readpanel(file)
            _,te=masks(w,task,year)
            check(len(block)==int(te.sum())*len(specs) and not block.duplicated([*KEY,'model']).any(),'평가 행 수')
            check(block.groupby(KEY).model.nunique().eq(len(specs)).all(),'모델별 평가 공통행')
            check(block.truth.notna().all() and block.groupby(KEY).truth.nunique().eq(1).all(),'정답 동일성')
            print(task,year,len(specs),'models |',te.sum(),'site-weeks',flush=True)
            chunks.append(block)
    return pd.concat(chunks,ignore_index=True)
if __name__=='__main__':candidate_outputs()
