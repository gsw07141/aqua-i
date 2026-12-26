# AQUA-I 대청호 조류경보 단계 예측

대청호 문의·추동·회남 세 지점의 1주 뒤 조류 단계(미발생 / 관심 / 경계 이상)를 예측하는 코드다.
기준선, XGBoost, LightGBM, LSTM, GRU를 같은 자료와 같은 시간 순서 분할로 비교했고, 주력 모델의 SHAP 분석과 단계별 정수 대응 가이드까지 스크립트 네 개로 묶었다.
학습 자료가 296행뿐이라 성능은 기준선보다 조금 나은 정도다.

## 폴더 구조

```text
aqua-i/
├─ README.md
├─ requirements.txt
├─ src/
│  ├─ build_master.py         주간 통합 표 생성
│  ├─ train_all_models.py     5종 모델 학습·비교, 모델 저장
│  ├─ run_shap.py             SHAP 중요도 표와 그림
│  └─ response_guide.py       단계별 대응 가이드, 활성탄 시나리오
├─ data/processed/
│  ├─ daecheong_weekly_master.csv             296행, 27열
│  └─ daecheong_weekly_master_dictionary.csv  열 설명
├─ models/
│  ├─ main_model.pkl          주력 모델(XGBoost) 묶음
│  ├─ xgboost.pkl, lightgbm.pkl, lstm.pt, gru.pt
│  └─ model_card.json
├─ outputs/
│  ├─ model_comparison.csv, model_comparison_by_year.csv
│  ├─ confusion_matrices.csv, regression_comparison.csv
│  ├─ predictions_oof.csv
│  ├─ response_guide_table.csv, chemical_scenario_table.csv
│  └─ shap/                   CSV 3개, PNG 2장
└─ seungwon/                  대전 정수장 2022년 실적 표 (대응 가이드 입력)
```

## 데이터

- 통합 표는 지점 × 발행 주(월요일) 한 행이다. 문의 99, 추동 99, 회남 98행이고 발행일은 2022-05-02부터 2025-09-15까지다.
- 원본은 `beomdo/app/data/`의 CSV 세 개(`oof_demo_2022_2025.csv`, `oof_reg_chla_2022_2025.csv`, `oof_reg_cells_2022_2025.csv`)다. 행 단위로 남아 있는 자료가 이것뿐이었다. 이 브랜치에는 원본 대신 만들어진 통합 표를 넣어 뒀다.
- 입력 변수는 14개다. 직전 세포수, 채수 뒤 날수, 지난주 대비 변화, 직전 구간, 직전 클로로필-a, 수온, 7일 평균 기온, 회남 직전 세포수, 세 지점 최대 세포수, 계절 2개, 지점 3개.
- 정답 단계는 다음 주 채수 세포수를 1천, 1만 세포/mL로 나눈 값이다. 단계별 행 수는 미발생 184, 관심 64, 경계 이상 48.
- `chla_last`는 원자료에 없어서 표 안의 과거 목표값에서 만들었다. 발행일보다 먼저 채수된 가장 최근 값을 쓴다. 6행은 비어 있다.

## 주요 결과

평가 연도(2023, 2024, 2025)마다 그 이전 연도 행으로만 학습했다. 2022년은 앞선 자료가 없어 평가에서 빠진다. 아래는 세 해를 합친 221주 기준이다 (`outputs/model_comparison.csv`).

| 모델 | 정확도 | macro-F1 | 재현율 관심 | 재현율 경계 이상 | 경계 이상 적중/오탐/미탐 |
|---|---:|---:|---:|---:|---|
| 기준선 (지난 값 유지) | 0.670 | 0.599 | 0.411 | 0.532 | 25 / 19 / 22 |
| XGBoost | 0.692 | 0.619 | 0.339 | 0.553 | 26 / 7 / 21 |
| LightGBM | 0.674 | 0.596 | 0.250 | 0.596 | 28 / 7 / 19 |
| LSTM | 0.679 | 0.579 | 0.339 | 0.404 | 19 / 6 / 28 |
| GRU | 0.674 | 0.565 | 0.321 | 0.383 | 18 / 8 / 29 |

- macro-F1로는 XGBoost만 기준선을 넘었다. 그래서 주력 모델로 저장했다.
- 트리 모델은 경계 이상 오탐을 19주에서 7주로 줄였다. 대신 관심 단계는 기준선보다 못 맞힌다.
- 2023년 결과가 전체를 끌어내린다. 그해 학습 행이 75행이고 경계 이상이 1행뿐이라, 네 모델 모두 2023년의 경계 이상 9주를 하나도 못 맞혔다. 2024년, 2025년만 보면 트리 모델이 기준선보다 높다 (`model_comparison_by_year.csv`).
- LSTM, GRU는 최근 4주 입력을 넣었고 씨앗 5개 평균이다. 자료가 적어서 트리보다 낮게 나왔다.

보조 회귀 (3개 지점, `outputs/regression_comparison.csv`)

| 모델 | log(1+세포수) RMSE | MAE | 클로로필-a RMSE (mg/m³) | MAE |
|---|---:|---:|---:|---:|
| 기준선 | 2.653 | 1.921 | 8.740 | 5.938 |
| XGBoost | 2.592 | 2.064 | 10.378 | 6.740 |
| LightGBM | 2.626 | 2.081 | 10.747 | 7.074 |
| LSTM | 2.654 | 2.025 | 9.539 | 5.772 |
| GRU | 2.481 | 1.965 | 9.131 | 5.833 |

세포수는 모델 간 차이가 거의 없고, 클로로필-a는 RMSE 기준으로 기준선이 가장 낫다. 회귀는 아직 쓸 만한 수준이 아니다.

SHAP (`outputs/shap/shap_importance_overall.csv`)은 7일 평균 기온(2.21), 직전 세포수(1.97), 계절 사인(1.26), 세 지점 최대 세포수(1.08) 순이다. 지점별로 봐도 상위 3개는 같고, 추동만 지점 변수가 4위로 올라온다. 기여도는 모델이 그 변수를 얼마나 썼는지일 뿐 원인은 아니다.

![변수별 평균 SHAP](outputs/shap/shap_summary.png)

대응 가이드 (`outputs/response_guide_table.csv`)

| 예측 단계 | 모니터링 | 활성탄 준비 주입률 | 하루 소요량 | 한 주 비용 |
|---|---|---|---|---|
| 미발생 | 정기 조사 유지 | 0 mg/L | 0 t | 0 |
| 관심 | 주 1회 이상 | 2 mg/L | 1.1 t | 1,597만 원 |
| 경계 이상 | 주 2회 이상, 냄새물질·독소 분석 | 11~29 mg/L | 6.2~16.3 t | 8,781만~2억 3,150만 원 |

모니터링과 조치는 물환경보전법 시행령 별표 4에서 가져왔다. 주입률은 Kim & Choi (2015)의 한강 원수 조견표, 원수량과 단가는 대전 3개 정수장 2022년 실적(하루 561,674 m³, 활성탄 2,030원/kg)이다. 단계별 주입률은 준비 수준을 보여 주려고 넣은 가정이다. 실제 주입률은 원수 지오스민 농도로 정해지므로, 측정값이 있으면 `--geosmin`으로 넣는다.

## 실행 방법

`aqua-i/` 폴더에서 돌린다.

```bash
pip install -r requirements.txt

python src/train_all_models.py
python src/run_shap.py
python src/response_guide.py
```

- 통합 표(`data/processed/daecheong_weekly_master.csv`)가 이미 들어 있어서 위 세 개만 돌리면 된다. 통합 표부터 다시 만들려면 `beomdo/app/data/`의 CSV 세 개를 같은 경로에 두고 `python src/build_master.py`를 먼저 돌린다.
- `response_guide.py`는 `seungwon/outputs/tables/`의 `01_wtp_2022_chemicals.csv`, `05_precaution_week_cost.csv`를 읽는다.
- `train_all_models.py`가 가장 오래 걸린다. CPU 2코어에서 30초 정도였다. 나머지는 몇 초 안에 끝난다.
- 씨앗을 고정해서 다시 돌려도 같은 표가 나온다.
- 한 단계만 보려면 `python src/response_guide.py --stage "경계 이상" --geosmin 60`처럼 쓴다. 조견표 범위(10~300 ng/L)를 벗어나면 계산하지 않는다.
- `run_shap.py`는 shap 패키지를 쓰지 않는다. shap 0.49.1이 XGBoost 3.2의 다중 분류 모델을 못 읽어서, XGBoost에 들어 있는 TreeSHAP 계산으로 바꿨다.
- 그림의 한글은 맑은 고딕이나 나눔고딕이 있으면 그대로 나오고, 없으면 영어 라벨로 바뀐다.

저장한 모델은 이렇게 불러 쓴다.

```python
import joblib, pandas as pd
pack = joblib.load("models/main_model.pkl")
m = pd.read_csv("data/processed/daecheong_weekly_master.csv")
X = m[pack["features"]].tail(3)
pack["classifier"].predict(X)        # 0 미발생, 1 관심, 2 경계 이상
```

## 한계 / 남은 할 일

- 2017~2021년과 2026년 자료가 없다. 원자료를 다시 받아 통합 표를 늘리는 게 먼저다. 영양염, 강수, 댐 수문 변수도 그때 넣을 수 있다.
- 정답이 공식 발령 이력이 아니라 채수 농도 구간이다. 발령 이력(2회 연속 조건)을 행 단위로 붙이는 작업이 남았다.
- `main_model.pkl`은 평가에 쓴 행까지 넣어 학습한 것이다. 성능을 말할 때는 위 표의 값을 써야 한다.
- 활성탄 시나리오는 실제 운전 자료로 검증하지 못했다. 응집제(PAC)는 2022년 평소 수준(한 주 71.0 kL, 2,680만 원)만 넣었고 단계별 증가량은 근거가 없어 비워 뒀다.
- 대시보드 연결은 아직 안 했다 (TODO).
