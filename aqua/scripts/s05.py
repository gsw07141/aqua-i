from features import *
def run(out):
    d=private(5)
    for portion in ['development','test']:
        x=readpanel(private(2)/(portion+'_inputs.csv'))
        f=build(x)
        check(np.isfinite(f[list(NAMES)].fillna(0)).all().all(),'유효 숫자')
        check(f.loc[f.stale.eq(1),'log_cells'].isna().all(),'오래된 값 차단')
        table(f,d/(portion+'_features.csv'))
    audit=[]
    x=readpanel(private(2)/'development_inputs.csv')
    ref=build(x)
    for day in ['2018-03-05','2020-06-01','2022-08-22','2023-05-29','2024-08-19','2025-05-12']:
        t=pd.Timestamp(day)
        altered=x.copy()
        for col in ['state_asof','cells_last','water_temp_last','chla_last','cells_prev','water_temp_prev','chla_prev']:
            altered.loc[x.issue_at.gt(t),col]=1000000
        other=build(altered)
        before=ref.issue_at.le(t)
        pd.testing.assert_frame_equal(ref[before],other[before])
        pd.testing.assert_frame_equal(ref[before].reset_index(drop=True),build(x[x.issue_at.le(t)]))
        audit.append([day,int(before.sum()),'PASS'])
    table(pd.DataFrame(audit,columns=['cut','unchanged_rows','status']),out/'future_perturbation.csv')
    w=ready()
    check(w.year.max()==2025 and not any(n.startswith(('target','review','notice')) for n in NAMES),'시간 분리')
    z=sequences(w,columns('full','up'))
    complete=(z[:,:,-1]==1).all(axis=1)
    fresh=(np.isfinite(z[:,:,columns('full','up').index('log_cells')])).all(axis=1)
    check(np.allclose(z[:,-1,:-1],w[columns('full','up')],equal_nan=True),'시퀀스 종료 시점')
    rows=[]
    for task in LABELS:
        for y in CFG['dev_years']:
            tr,te=masks(w,task,y)
            rows.append([task,y,tr.sum(),te.sum(),w.loc[tr,'target_date'].max().date(),w.loc[te,'issue_at'].min().date(),
                      int(complete[te].sum()),int(fresh[te].sum()),int(w.loc[tr,LABELS[task]].nunique())])
    splits=pd.DataFrame(rows,columns=['task','year','train','valid','last_train_target','first_evaluation','complete4','recent4','classes_or_unique'])
    table(splits,out/'folds.csv')
    table(pd.DataFrame([[k,v,', '.join(q for q,z in PACKS.items() if k in z) if k!='current' else 'stage, up',int(ref[k].isna().sum())] for k,v in NAMES.items()],columns=['field','label','bundle','missing_dev']),out/'features.csv')
    check(not (splits.classes_or_unique<2).any(),'클래스 부족')
    check(splits.loc[splits.task.eq('stage'),'valid'].sum()==w.loc[w.split.eq('development'),'up'].count(),'공식 평가 수')
    tab=splits.groupby('task',as_index=False)[['valid','complete4','recent4']].sum()
    tab.columns=['과제','평가 표본','연속 4주 행','4주 모두 최근 관측']
    write(out/'README.md',f"""# 05 · 예측 시점에 사용 가능한 정보

[입력 목록](features.csv)은 {len(NAMES)}개 열이다. 모든 후보가 전부 사용하지는 않는다. 2026년은 입력 변환만 적용했다. 목표값과 외부 탐색 열은 입력 생성 함수에 전달하지 않는다.

| 묶음 | 내용 |
| --- | --- |
| season | 세 지점 표시와 연·반년 주기 사인 및 코사인 |
| history | 관측값의 경과일을 표시하되 기간을 제한하지 않은 비교용 |
| recent | 최근 14일의 ln(1+세포수), 경과일의 ln(1+x), 장기 공백 및 결측 표시 |
| water | recent와 최근 수온, ln(1+클로로필-a), 각 관측의 경과일 |
| full | water와 앞 관측과의 차이, 간격, 같은 월요일의 지점별 로그 세포수 최대·평균과 최근 관측 비율 |

공식 단계와 상향 과제만 현재 단계를 추가한다. 연속 관측의 차이는 최근값이 14일 이내이고 앞 관측 간격이 1~21일인 경우만 계산한다. 이는 자료 공백을 분리하기 위한 분석 설정이다. 당일 세 지점의 과거 공개 입력은 함께 쓰되 정답은 섞지 않는다.

## 연속 입력과 시간 분리

{md(tab)}

2017년부터 직전 해까지 누적해 2022~2025년을 각각 검증했다. 위 표에서 4주 모두 최근 관측이란 각 월요일마다 직전 14일 안의 채수값이 공개된 경우다. 한 시료가 여러 주에 쓰일 수 있다. 시퀀스는 달력상의 연속 4주로 맞추고, 행이 비는 곳은 존재 여부를 표시한다. 학습 때 결측을 훈련 자료로만 처리한다.

[연도별 분할](folds.csv)에서 목표일 겹침이 없고 농도·회귀 정답은 9일 목표창과 공개 시각을 모두 확인했다. [6개 절단 시점 검사](future_perturbation.csv)에서 이후의 관측을 바꾸거나 삭제해도 이전 입력은 모두 일치했다. 발령 이력의 원천 누락이나 최초 공개 시각의 불확실성은 이 검사로 해소되지 않는다.
""")
    return {'features':len(NAMES),'calendar_tests':len(audit),'leakage_failures':0,'folds':len(splits)}

