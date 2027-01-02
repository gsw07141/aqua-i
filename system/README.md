# 코드와 자료

분석에 쓴 코드, 받은 원자료, 저장한 모델, 결과 표가 이 폴더에 있다. 아래 명령은 이 폴더에서 돌린다.

## 폴더 구조

```text
system/
├─ README.md
├─ requirements.txt
├─ src/
│  ├─ collect_algae.py          조류경보제 측정 자료 내려받기 (인증키 필요)
│  ├─ collect_water_quality.py  수질측정망 자료 내려받기 (인증키 필요)
│  ├─ collect_asos.py           ASOS 일별 기상 자료 내려받기 (인증키 필요)
│  ├─ collect_dam.py            대청댐 일별 수문 자료 내려받기 (인증키 필요)
│  ├─ build_master.py           주간 통합 표 생성
│  ├─ train_all_models.py       5종 모델 학습·비교, 모델 저장
│  ├─ decision_rules.py         판정 방식 비교 (문턱 낮춤, 기준선 결합, 신규·지속, 점검 순서)
│  ├─ evaluate_holdout.py       남겨 둔 2026년 평가 (한 번만)
│  ├─ official_stage.py         채수 자료로 공식 단계 다시 만들기, 보도자료와 대조
│  ├─ official_forecast.py      다음 주 공식 단계 예측 (직전 채수 규칙, 모델 결합 규칙)
│  ├─ experiments_boost.py      성능 개선 실험 (순서형 분해, 변화량 회귀, 변수 추가, 앙상블)
│  ├─ train_final_ensemble.py   최종 앙상블 학습·저장, 한 주 예측 함수
│  ├─ collect_upstream.py       상류 하천 지점, 수질자동측정망 자료 내려받기 (인증키 필요)
│  ├─ run_shap.py               SHAP 중요도 표와 그림
│  ├─ response_guide.py         단계별 대응 가이드, 활성탄 시나리오
│  └─ geosmin_scenario.py       실제로 잰 지오스민으로 본 활성탄 주입률과 비용
├─ data/
│  ├─ raw/algae/                daecheong_algae_2017_2026.csv            1,645행, 20열
│  ├─ raw/water_quality/        daecheong_water_quality_2017_2026.csv    2,169행, 72열
│  ├─ raw/weather/              daecheong_asos_2016_2026.csv             12,045행, 63열
│  ├─ raw/dam/                  daecheong_dam_2016_2026.csv              4,016행, 8열
│  ├─ raw/upstream/river/       upstream_river_2017_2026.csv             2,150행, 72열
│  ├─ raw/upstream/auto/        upstream_auto_2017_2026.csv              17,980행, 49열
│  ├─ raw/board/                bulletins.csv                            조류현황 공지 게시일 230건
│  │                            alert_notices.csv                        발령·해제 보도자료 52건
│  └─ processed/
│     ├─ daecheong_weekly_master.csv             1,504행, 47열
│     ├─ official_stage_reconstructed.csv        지점·채수일별 다시 만든 단계
│     └─ daecheong_weekly_master_dictionary.csv  열 설명
├─ models/
│  ├─ main_model.pkl            주력 모델(XGBoost) 묶음
│  ├─ xgboost.pkl, lightgbm.pkl, lstm.pt, gru.pt
│  ├─ model_card.json
│  └─ final_ensemble.pkl, final_ensemble_card.json   최종 앙상블
├─ outputs/
│  ├─ model_comparison.csv, model_comparison_by_year.csv
│  ├─ decision_rules.csv, decision_rules_by_year.csv, decision_rules_by_scope.csv
│  ├─ decision_rules_onset.csv, weekly_priority.csv
│  ├─ availability_sensitivity.csv
│  ├─ holdout_2026.csv, holdout_2026_by_site.csv, holdout_2026_onset.csv
│  ├─ holdout_2026_regression.csv, holdout_2026_predictions.csv
│  ├─ confusion_matrices.csv, regression_comparison.csv
│  ├─ predictions_oof.csv
│  ├─ response_guide_table.csv, chemical_scenario_table.csv
│  ├─ experiments_boost.csv, experiments_boost_seeds.csv, experiments_boost_wq60_summary.csv
│  ├─ experiments_upstream_delayed_summary.csv, experiments_upstream_realtime_summary.csv
│  └─ shap/                     CSV 3개, PNG 2장
└─ seungwon/outputs/tables/     대전 정수장 2022년 실적 표 2개 (대응 가이드 입력)
```

raw 폴더마다 내려받은 기록 `download_log.csv`가 같이 있다.

## 실행 방법

`system/` 폴더에서 돌린다. 받은 원자료가 들어 있어서 내려받기는 건너뛰어도 된다.

```bash
pip install -r requirements.txt

python src/build_master.py
python src/train_all_models.py
python src/run_shap.py
python src/decision_rules.py
python src/response_guide.py
python src/geosmin_scenario.py
python src/official_stage.py
python src/official_forecast.py
python src/experiments_boost.py
python src/train_final_ensemble.py
```

`evaluate_holdout.py`는 위 순서에 넣지 않았다. `outputs/holdout_2026.csv`가 있으면 멈춘다. 같은 표를 다시 만들 때만 `python src/evaluate_holdout.py --again`으로 돌린다.

- `train_all_models.py`는 CPU 2코어에서 1분 30초쯤, `experiments_boost.py`는 2분쯤, `train_final_ensemble.py`는 30초쯤 걸렸다. 나머지는 몇 초다.
- `experiments_boost.py`는 `--wq-lag-days 60`으로 수질측정망 지연을, `--upstream delayed`나 `--upstream realtime`으로 상류 자료를, `--seed`로 씨앗을 바꾼다. 상류 자료까지 넣으면 한 번에 3분쯤 걸린다.
- 씨앗을 고정해서 다시 돌려도 같은 표가 나온다.
- 공개 시점을 게시일이 아니라 가정으로 두려면 `python src/build_master.py --availability lag --obs-lag-days 1`처럼 쓴다. 수질측정망은 `--wq-lag-days 30`처럼 바꾼다.
- `train_all_models.py --no-wq`는 수질측정망 변수를, `--no-wx`는 기상 변수를, `--no-dam`은 수문 변수를 빼고 학습한다. `--holdout-year`로 남겨 둘 해를 바꾼다.
- `response_guide.py`는 `seungwon/outputs/tables/`의 `01_wtp_2022_chemicals.csv`, `05_precaution_week_cost.csv`를 읽는다. 한 단계만 보려면 `python src/response_guide.py --stage "경계 이상" --geosmin 60`처럼 쓴다. 조견표 범위(10\~300 ng/L)를 벗어나면 계산하지 않는다.
- `run_shap.py`는 shap 패키지를 쓰지 않는다. shap 0.49.1이 XGBoost 3.2의 다중 분류 모델을 못 읽어서, 라이브러리에 들어 있는 TreeSHAP 계산으로 바꿨다.
- 그림의 한글은 맑은 고딕이나 나눔고딕이 있으면 그대로 나오고, 없으면 영어 라벨로 바뀐다.

자료를 새로 받으려면 공공데이터포털에서 "국립환경과학원 수질 DB", "조류경보제 조회서비스", "기상청 지상(종관, ASOS) 일자료 조회서비스", "한국수자원공사 수문 운영 정보" 활용 신청을 하고, 인증키를 텍스트 파일에 한 줄로 저장한 뒤 돌린다. 키 파일은 저장소에 올리지 않는다.

```bash
python src/collect_algae.py --key-file "키 파일 경로" --base .
python src/collect_water_quality.py --key-file "키 파일 경로" --base .
python src/collect_asos.py --key-file "키 파일 경로" --base .
python src/collect_dam.py --key-file "키 파일 경로" --base .
python src/collect_upstream.py --what river --key-file "키 파일 경로" --base .
python src/collect_upstream.py --what auto --key-file "키 파일 경로" --base .
```

저장한 모델은 이렇게 불러 쓴다.

```python
import joblib, pandas as pd
pack = joblib.load("models/main_model.pkl")
m = pd.read_csv("data/processed/daecheong_weekly_master.csv")
X = m[pack["features"]].tail(3)
pack["classifier"].predict(X)        # 0 미발생, 1 관심, 2 경계 이상
```

## 한계 / 남은 할 일

- 최종 앙상블의 성능은 2017\~2025년 교차검증 값뿐이다. 새 자료에서 확인한 적이 없다. 2027년 자료로 봐야 한다.
- 2026년 평가와 그 앞의 표들은 수질측정망 값을 채수 7일 뒤부터 안다고 본 모델의 결과다. 실제 공개는 약 2개월 뒤라서 그 숫자들은 조금 좋게 나왔을 수 있다. 같은 조건으로 다시 재면 2026년을 한 번 더 보게 되므로 다시 재지 않았다.
- 쌓기 앙상블도 2021년처럼 경계 이상이 드문 해에는 기준선보다 낮았다.
- 2026년 평가는 이미 했다. 이 뒤로 2026년 결과를 보고 규칙이나 모델을 고치면 그 숫자는 더 이상 새 자료의 성능이 아니다. 다음 확인은 2027년 자료로 해야 한다.
- 2026년 차이는 147주 중 6주다. 한 해 결과라 크기를 확정하기는 이르다.
- 새로 경계 이상에 들어서는 주를 거의 못 잡는다 (2026년 9주 중 1주).
- 공지가 없는 철의 공개 시점(채수 14일 뒤)은 가정이다. 공지 목록에 빠진 글이 있는지, 공지마다 어느 채수까지 실렸는지는 확인하지 못했다. 게시일 뒤에 처음 올라온 공지에 그 채수가 실렸다고 봤다.
- 모델의 정답은 채수 농도 구간이다. 공식 단계는 그 예측에 발령 기준을 적용해 냈고, 이 경우 모델이 직전 채수 규칙보다 나은 점이 없었다. 발효 시각은 보도자료 본문에만 있어 반영하지 못했다.
- `main_model.pkl`은 2017\~2025년 전체 행으로 학습한 XGBoost다. 기준선 결합은 `decision_rules.py`에만 있고 저장된 모델에는 들어 있지 않다. 성능을 말할 때는 위 표의 값을 써야 한다.
- 변수 묶음 비교는 한 번씩 돌린 결과다.
- 활성탄 시나리오는 실제 운전 자료로 검증하지 못했다. 원수량과 단가는 2022년 한 해 값이다. 응집제(PAC)는 2022년 평소 수준(한 주 71.0 kL, 2,680만 원)만 넣었다.
- 대시보드 연결은 아직 안 했다 (TODO).

[처음으로](../README.md)
