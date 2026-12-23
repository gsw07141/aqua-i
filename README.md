# AQUA-I | 대청호의 다음 주 녹조 위험 예측

**다음 주, 대청호 문의·추동·회남 중 어느 지점에서 유해남조류가 1만 세포/mL 이상으로 올라설까?**

AQUA-I는 취수·정수 담당자가 우선 점검할 수역을 고를 수 있도록 지점별 채수 결과와 공식 조류경보 이력을 비교하고, 일주일 뒤의 농도 구간을 예측하는 연구 프로젝트다.

**1주차 결과 · 2026년 12월 23일**

[2022~2025년 평가](02_data_analysis/outputs/tables/rolling_scores.csv)에서 가장 최근에 공개된 농도 구간을 다음 주에도 그대로 적용한 방법이 세 가지 중 평균 점수가 가장 높았다. 하지만 고농도에 **새로 진입한 13건 중 2건**만 맞혔다. 다음 실험에서는 고농도로 올라서는 주를 얼마나 더 찾는지, 그때 오탐은 얼마나 늘어나는지 함께 확인한다.

[도메인 요약](01_domain_research/10_week1_summary.md) · [데이터 요약](02_data_analysis/reports/10_week1_summary.md) · [분석 그림과 해석](02_data_analysis/reports/06_eda_report.md) · [원자료 수집 안내](02_data_analysis/reports/02_data_collection.md)

## 무엇을 예측하나

| 항목 | 1주차 분석 기준 |
|---|---|
| 예측 시점 | 매주 월요일 0시(한국 표준시). 그 전에 공개된 관측값만 입력으로 사용한다. |
| 예측 대상 | 지점별 다음 주 시료의 유해남조류 세포수. 단위는 세포/mL이며 1천 미만, 1천 이상 1만 미만, 1만 이상(고농도)으로 구분한다. |
| 정답 선택 | 예측일부터 5~9일 뒤 채수 중 7일 뒤에 가장 가까운 값을 고른다. 거리가 같으면 앞선 날짜를 택한다. 정확히 7일 뒤인 표본도 따로 집계한다. |
| 관측이 없는 주 | 평가에서 제외한다. 낮은 농도로 간주하지 않는다. |
| 공식 조류경보 | 발령·상향·하향·해제 이력을 복원해 단계 변화를 따로 검토한다. |

### 한 번의 채수로 공식 경보를 알 수 있을까

2017년 5월부터 2026년 12월까지 확보한 [유효 시료 852건](02_data_analysis/outputs/tables/sample_vs_stage.csv) 중 131건이 고농도였다. 그중 채수일이 끝날 때 **경계 이상은 95건, 관심은 30건, 미발령은 6건**이었다. [공식 경보 기준](01_domain_research/01_domain_overview.md)에는 연속 관측과 조류독소 조건도 있다. 따라서 지점별 화면에는 다음 주 예상 농도와 현재 발효 중인 경보를 구분해 표시할 계획이다.

![세 지점의 채수 농도 구간과 당일 종료 시점의 공식 경보 단계를 비교한 표](02_data_analysis/outputs/figures/04_state.png)

## 도메인 조사에서 주간 데이터까지

[도메인 조사](01_domain_research/README.md)에서 [선행연구](01_domain_research/03_literature_review.md)와 [국내외 사례](01_domain_research/04_case_studies.md)를 바탕으로 [연구 가설 8개](01_domain_research/06_research_questions_and_hypotheses.md)를 세웠다. 예를 들어 기온을 쓰는 모형에 현장 수온을 추가하면 다음 주 농도 구간을 더 잘 구분할 수 있는지 검토한다. [데이터 분석](02_data_analysis/README.md)에서는 이를 검토할 수 있도록 지점과 월요일 발행 시각을 기준으로 자료를 연결했다.

| 확인할 질문 | 핵심 자료 | 분석에 쓰는 값 |
|---|---|---|
| 최근 관측과 다음 주 농도는 어떻게 다른가? | 금강유역환경청 조류현황(K02) | 채수일, 공표일, 유해남조류 세포수, 수온 |
| 경보가 실제로 바뀐 날은 언제인가? | 조류경보제 운영 매뉴얼(K03), 금강유역환경청 발령문(K07) | 지점별 발효 시각과 단계 이력 |
| 채수 전 날씨와 댐 운영은 어땠나? | 기상청 청주·대전·보은 관측(K04), K-water 대청댐 자료(K06) | 기온, 강수, 풍속, 일조, 수위, 유입량, 방류량 |

- **수집 범위** — [후보 25종](02_data_analysis/data/metadata/data_catalog.csv) 중 17종은 요청 범위에서 확보했고 금강유역환경청 조류현황은 일부 확보했다. [원본 436개](02_data_analysis/data/metadata/download_manifest.csv)는 총 약 237 MB다.
- **관측 범위** — [고농도 131건 중 111건](02_data_analysis/reports/06_eda_report.md)이 8~9월에 관측됐다. 1~3월은 유효한 채수 기록이 없어 이 분포로 연중 발생 확률을 추정하기 어렵다.
- **주간 표** — 2016년 1월 4일부터 2026년 12월 14일까지 월요일 572회와 세 지점을 조합했다. [1,716개 지점·주 중 775개(45.16%)](02_data_analysis/outputs/tables/join_rates.csv)에 다음 주 실측이 있고, 이 중 763개에는 예측 시점 전에 공개된 세포수도 있다.
- **변수 정의** — [도메인 변수 사전 94개 항목](01_domain_research/tables/variable_dictionary.csv)에는 향후 확보할 자료가 포함된다. [주간 통합표 67개 열](02_data_analysis/data/metadata/weekly_dictionary.csv)은 입력, 정답, 검산용 열을 구분한다.

## 어떤 예측이 어려웠나

[2022~2025년 순차 평가](02_data_analysis/outputs/tables/rolling_scores.csv)에서는 [각 평가 연도 시작 전에 정답이 공개된 자료로 학습](02_data_analysis/src/rolling.py)하고 세 방법을 같은 296개 지점·주에서 비교했다. **신규 진입**은 같은 지점에서 연속 두 주의 실측이 모두 있고, 앞 주에는 1만 세포/mL 미만이었다가 다음 주에 1만 이상이 된 경우다.

| 비교 방법 | 지점 평균 macro-F1 | 고농도 적중 | 신규 진입 적중 | 고농도 오탐 |
|---|---:|---:|---:|---:|
| B0 · 최근 공개된 농도 구간 유지 | 0.588 | 25/48건 | 2/13건 | 19건 |
| B1 · 계절과 지점을 이용한 로지스틱 회귀 | 0.424 | 0/48건 | 0/13건 | 0건 |
| B2 · B1에 최근 세포수의 로그 변환값과 채수 후 경과일 추가 | 0.564 | 10/48건 | 1/13건 | 1건 |

각 지점에서 세 구간의 F1을 평균한 뒤 세 지점에 같은 가중치를 줬다. 오탐은 실측이 1만 세포/mL 미만인 248건 중 고농도로 예측한 횟수다. B2는 오탐이 1건이었지만 실제 고농도 48건 중 38건을 놓쳤다. [2023~2024년 별도 개발 평가](02_data_analysis/outputs/tables/baseline_summary.csv)는 평가 기간과 표본 수가 다르다.

## 다음 실험에서 결정할 일

1. **평가 기준** — 담당자가 감당할 수 있는 오탐 횟수를 정하고, 그 범위에서 고농도 신규 진입을 가장 많이 찾는 방법을 비교한다.
2. **추가 변수** — 수온, 기상, 댐 수문 자료를 차례로 추가한다. 강수 공란의 의미와 실제 공개 시각이 불분명한 값은 확인 전까지 예측 입력에서 제외한다.
3. **검증 기간** — 2025년까지의 결과는 개발에 사용한다. 2026년은 일부 관측 사례를 이미 검토했고 모형 채점은 보류했다. 평가 기준과 모형을 고정한 뒤 2026년 자료로 후향 평가하고, 새 시즌에는 매주 예측을 미리 저장해 검증한다.

[분석 설계](01_domain_research/07_analysis_methodology.md) · [도메인 권고안](01_domain_research/09_project_recommendations.md) · [추가 자료와 실험 순서](02_data_analysis/reports/09_future_analysis.md)

## 분석 재현

이 브랜치의 저장소 최상위 폴더에서 실행한다. Linux, Python 3.12, uv, CPU 기준이다. 원본과 가공 데이터는 저장소에서 제외했다. 첫 실행에는 인터넷 연결이 필요하며, 기본 수집 경로에는 API 키가 필요 없다.

```bash
cd 02_data_analysis
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.lock
uv pip check
python src/run.py
python src/notebooks.py
python src/verify.py
```

[전체 실행 코드](02_data_analysis/src/run.py)가 원본을 내려받아 검증하고 주간 표와 분석 결과를 생성한다. 모델 개발 시 `data/processed/weekly_inputs.csv`와 `data/processed/weekly_targets.csv`를 `site_id`, `issue_at` 두 열로 연결한다. 설치와 재수집 방법은 [데이터 분석 README](02_data_analysis/README.md), 출처별 이용 조건은 [자료 이용 안내](02_data_analysis/data/metadata/licenses.md)에 정리했다.
