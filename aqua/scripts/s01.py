"""Inventory the personal snapshot. Newer material stays outside the fixed test."""
from core import *
import pandas as pd
import zipfile,urllib.request

def run(out):
    release='https://mcee.go.kr/gg/file/readDownloadFile.do?fileId=340498&fileSeq=1'
    expected='86d6ce43ff7b453e3bbfdfc438838f91b323b9d7c23ade0b8b4f139d1c8dfa34'
    latest=CACHE/'1918190.hwpx'
    if not latest.exists():
        with urllib.request.urlopen(release,timeout=30) as resp:
            blob=resp.read()
            check(hashlib.sha256(blob).hexdigest()==expected,'별도 공지 판본 확인 필요')
            latest.write_bytes(blob)
    check(sha(latest)==expected and zipfile.is_zipfile(latest),'추가 공지 대조')
    records=[]
    for name,fn,base,col,sz,n in [
        ('base',META/'download_manifest.csv',SRC,'path','bytes',436),
        ('annual',AN/'manifest.csv',AN/'raw','file','size_bytes',9)]:
        frame=pd.read_csv(fn)
        check(len(frame)==frame[col].nunique()==n,name+' 수집 기록')
        for _,r in frame.iterrows():
            f=base/r[col]
            ok=f.is_file() and f.stat().st_size==r[sz] and sha(f)==r.sha256
            records.append([name,r.get('id','annual'),r[col],r[sz],r.sha256,bool(ok)])
    reg=pd.DataFrame(records,columns=['group','source','path','bytes','sha256','verified'])
    table(reg,out/'verified_sources.csv')
    check(reg.verified.all(),'원본 불일치. verified_sources.csv 확인')
    inputs=['processed/samples.csv','processed/weekly_integrated.csv','processed/alerts_daily.csv',
            'interim/alert_events.csv','interim/alert_periods.csv','interim/weather_daily.csv',
            'interim/dam_daily.csv','interim/reports_all.csv','external/annual/weekly_targets_review.csv',
            'external/annual/alert_days_check.csv','metadata/site_mapping.csv','metadata/bulletins.csv']
    ledger=[]
    for key in inputs:
        f=DATA/key
        df=pd.read_csv(f)
        check(len(df)>0,key+' 파일 없음')
        ledger.append([key,len(df),len(df.columns),sha(f)])
    table(pd.DataFrame(ledger,columns=['file','rows','columns','sha256']),out/'processed_snapshot.csv')
    a=pd.read_csv(META/'data_catalog.csv')[['id','dataset','provider','status','detail','limits']]
    a['role']=a.id.map({'K02':'시점 검증 입력과 채수 정답','K03':'발령 복원','K07':'발령 복원','K04':'보조 분석','K06':'보조 분석','K08':'위치 검토'}).fillna('기타 참고 또는 미확보')
    table(a,out/'catalog.csv')
    check(set(['K02','K03','K04','K06','K07'])<=set(reg.source),'필수 출처 누락')
    posts=pd.read_csv(META/'bulletins.csv')
    by=posts.groupby(posts.published.str[:4].rename('year')).agg(first=('published','min'),last=('published','max'),posts=('published','size')).reset_index()
    table(by,out/'publication_coverage.csv')
    q=reg.groupby('source',as_index=False).agg(files=('path','size'),bytes=('bytes','sum'))
    table(q,out/'source_sizes.csv')
    dump(out/'supplement.json',dict(source='금강유역환경청',board=1918190,published='2026-12-24',url=release,sha256=expected,scope='기준일 이후 공지. 모형 입력과 평가에서 제외'))
    pending=a[~a.id.isin(reg.source)]
    write(out/'README.md',f"""# 01 · 실제 확보 자료와 공백

[원본 대조표](verified_sources.csv)에서 기본 수집본 436개와 연차 대조 자료 9개의 파일 크기와 SHA-256이 모두 일치했다. 총 {reg.bytes.sum():,}바이트다. 이 검사는 보관한 판본과의 동일성을 확인한다. 원자료 내용의 정확성은 다음 단계에서 검토한다.

- [자료 후보 25종](catalog.csv) 중 원본이 있는 종류는 {reg[reg.group=='base'].source.nunique()}개다. [가공표 {len(ledger)}개](processed_snapshot.csv)의 행 수와 해시도 기록했다.
- 금강청 현황표와 발령문, [운영 매뉴얼](https://www.water.or.kr/upload/board/2026/04/20260416110044_1.pdf)을 우선 사용한다. 일별 기상과 댐 자료의 최초 제공 시각은 미확인이다. 설명용으로만 쓰고 최종 예측에는 넣지 않는다.
- [금강청 게시판](https://mcee.go.kr/gg/web/board/list.do?boardMasterId=715&menuId=10141)에서 2026년 12월 29일 최근 게시물 60건을 다시 대조했다. 기존 목록에 없던 [12월 24일 4회차](https://mcee.go.kr/gg/web/board/read.do?boardId=1918190&boardMasterId=715&menuId=10141)는 추가 확보했다. 평가 종료 후 발표라 별도 보존했다.
- [MyWater 게시판](https://www.water.or.kr/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=list)에서 확인한 최신 연차 채수보고서는 2024년판이다. 2025년 별도 파일은 발령 일수만 다룬다. 2025년 현황표의 게시 기간은 6월 18일~9월 25일이다. 관측하지 못한 주를 정상으로 세지 않는다.
- 공급처가 제공한 API 인증 정보가 없어 K15~K17은 대기 중이다. 원본과 행별 자료는 [기존 공유 범위](../../02_data_analysis/data/metadata/licenses.md)에 맞춰 이 작업 트리에서 추적하지 않는다.

## 원본 미확보 또는 대체 경로만 확인한 자료

{md(pending[['id','dataset','status']])}

## 연도별 금강청 현황표 공지

{md(by)}

표의 단위는 공지 건이다. 한 공지에 여러 지점과 지난 조사 결과가 함께 들어 있다. 출처별 분량은 [파일 수와 용량](source_sizes.csv)에 있다.
""")
    return {'verified':int(reg.verified.sum()),'missing_sources':len(pending),'input_tables':len(ledger),'isolated_late_release':1}

