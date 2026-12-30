# AQUA-I | 대청호의 다음 주 녹조 위험 예측

**다음 주 문의·추동·회남 중 어디를 먼저 점검해야 할까?**

AQUA-I는 취수·정수 담당자가 점검할 수역을 고를 수 있도록 대청호의 **공식 조류경보 단계**와 **유해남조류 농도**가 어떻게 달라지는지 연구한다.

[**대시보드 사용 매뉴얼**](aqua/revision/premium/README.md) · [00~09단계 연구](aqua/README.md) · [최종 검토 결과](aqua/revision/README.md) · [점검 기준과 운영 제안](aqua/revision/08_policy/README.md)

## 대청호 수질 대시보드

[2026년 1월 5일부터 12월 7일까지](aqua/revision/README.md) 월요일 00시(KST)를 기준으로 그때 공개된 기록을 살펴보고, 다음 주 예측을 이후의 발령·채수 결과와 대조한다. **과거 자료를 재생하는 연구용 화면**이며 실시간 경보와 자동 통보는 제공하지 않는다.

![2026년 8월 3일 대청호 대시보드. 문의와 추동에 상향 신호가 있고 회남은 경계 단계다.](aqua/revision/premium/images/overview.png)

*8월 3일에는 회남의 공식 발령이 유효했고, 모델은 문의와 추동에 상향 신호를 냈다. 공개용 화면에서는 점검 순서 옆의 지점별 실측 세포수를 생략했다. 지도 © [OpenStreetMap 기여자](https://www.openstreetmap.org/copyright) · [OpenMapTiles](https://openmaptiles.org/) · [OpenFreeMap](https://openfreemap.org/)*

### 문의 지점의 상향 신호 확인하기

1. **사례 탐색 → 08.03 문의 · 상향 포착**을 선택한다. 지도에서 **문의**를 눌러도 같은 상세 화면이 열린다.
2. **발행 당시 → 예측 근거 → 사후 결과** 순서로 공식 단계와 시료 공개일, 예측에 영향을 준 변수, 실제 발효 시각을 확인한다.
3. **관측 추이**에서 세 지점을 비교한다. **점검표 작성**에서 확인 내용이나 보류 사유를 적고 문안을 검토한 뒤 **이력에 저장**을 누른다.

[실행 방법](aqua/revision/premium/README.md#시작하기) · [모바일 사용법](aqua/revision/premium/README.md#모바일과-키보드) · [점검표 저장 조건](aqua/revision/premium/README.md#점검표-작성과-저장) · [대시보드 소스](aqua/revision/premium/)

> 공개 저장소에는 소스와 사용 예시를 담았다. 개별 관측·예측 기록이 들어 있는 실행용 HTML과 ZIP은 별도로 관리한다. 실행 파일이 없어도 매뉴얼의 화면으로 점검 과정을 볼 수 있다.

### 상향 신호를 어떻게 해석할까?

![예측 검증 화면에서 보는 상향 오탐률. 전체 비상향 142건 중 오탐 14건, 화면에 표시된 비상향 55건 중 오탐 14건이다.](aqua/revision/premium/images/validation.png)

오탐률의 분모는 실제로 공식 단계가 오르지 않은 지점·주다. 모델의 오탐 14건을 전체 비상향 142건으로 나누면 9.9%, 최근 시료가 있어 화면에 표시한 비상향 55건으로 나누면 25.5%다.

[2026년 49주, 세 지점의 평가](aqua/revision/07_evaluation/classification.csv)에서 랜덤 포레스트와 단순 규칙은 실제 상향 5건 중 같은 4건을 포착했다. 오탐은 각각 14건과 1건이었다. 단순 규칙은 평가 결과를 본 뒤 추가한 비교 방법이다. 실제 상향 5건은 모두 [발행 당일 18시에 발효됐다](aqua/07_validation/event_lead.csv). 다음 주 단계를 맞혔어도 대응에 쓸 수 있는 시간이 일주일이었다고 볼 수 없다.

## 초기 조사와 모델 개발

아래는 2022~2025년 개발 표본을 중심으로 한 초기 연구 기록이다. 이후의 [자료 재구축](aqua/02_processing/README.md)과 [시점별 재검증](aqua/revision/05_replay/README.md)에서 평가 대상과 공개 시각을 다시 확인했다.

[도메인 조사](01_domain_research/README.md) · [데이터 분석](02_data_analysis/README.md) · [연차보고서 대조](02_data_analysis/annual_review/review.md) · **[2주차 모델 비교](02_data_analysis/week2/README.md)** · [회의 요약](01_domain_research/10_week1_summary.md)

![대청호 관측에서 다음 주 농도 예측과 취수·정수 점검으로 이어지는 활용 구상](01_domain_research/figures/project_overview.png)

*실측 농도 예측의 활용 구상을 AI로 그린 그림이다. 부표와 화면 속 곡선은 설명용이다.*

## 프로젝트 구조와 예측 목표

[4주 실행안](01_domain_research/00_project_understanding.md)의 핵심 목표는 **1주 뒤 공식 경보 단계 예측**이다. 1주차에는 발령 이력을 복원하고 실측 농도 예측의 기준 모델 세 가지를 비교했다. 2주차에는 세 지점을 합쳐 공식 단계, 상향 여부, 실측 농도를 각각 예측했다. 2022~2025년에 실측이 고농도로 새로 진입한 13건 중 같은 주에 공식 경보도 올라간 경우는 **3건**이었다. 두 결과를 따로 평가하는 이유다. [연차보고서 교차 검토 4~5절](02_data_analysis/annual_review/review.md)

![월요일 0시까지 공개된 정보를 바탕으로 7일 뒤 공식 단계와 다음 채수 농도를 따로 검토하는 프로젝트 구조도](01_domain_research/figures/project_framework.svg)

| 매주 월요일 0시(KST)에 묻는 질문 | 무엇으로 확인하나 | 2022~2025년 개발 결과 |
|---|---|---|
| 공식 경보가 상향될까? | 다음 월요일 0시의 미발령·관심·경계 이상을 발령 이력에서 확인한다. | [상태 쌍 624건](02_data_analysis/annual_review/review.md) 중 582건은 유지, 21건은 상향, 21건은 하향이었다. 현재 단계를 유지하면 정확도는 93.3%지만 상향은 0/21건이다. |
| 실측이 1만 세포/mL 이상이 될까? | 5~9일 뒤 채수 중 7일 뒤에 가장 가까운 값을 쓴다. 거리가 같으면 앞선 날을 택하고 관측이 없으면 평가에서 제외한다. | [기존 평가 표본 296건](02_data_analysis/outputs/tables/rolling_scores.csv)에서 최근 공개 구간을 유지하면 고농도는 25/48건, 신규 진입은 2/13건을 맞혔다. |

공식 단계는 연속 관측, 독소 조건, 발령기관의 판단이 반영된다. 공식 단계 모델은 과거 이력으로 복원한 현재 상태를 당시에도 알 수 있었다고 가정했다. 예측 시점에 어떤 공지가 공개돼 있었는지 추가 검증이 필요하다. [공식 기준과 취수 계통](01_domain_research/01_domain_overview.md) · [시연용 점검 순서](01_domain_research/05_problem_definition.md)

## 개발 환경과 데이터 처리 흐름

![1주차 Python 데이터 수집·결합과 기준 모델, 2주차 XGBoost·LightGBM 비교와 SHAP 분석, 3~4주차 시연·평가 계획](01_domain_research/figures/development_flow.svg)

| 단계 | 구현한 내용 | 코드와 근거 |
|---|---|---|
| 수집·검사 | requests로 공공자료를 수집하고 PDF·한글 문서·엑셀의 원문과 판본을 확인한다. | [수집](02_data_analysis/src/download_data.py) · [검사](02_data_analysis/src/validate_data.py) · [패키지 버전](02_data_analysis/requirements.lock) |
| 전처리·결합 | 지점과 월요일 발행 시각을 기준으로 입력과 정답을 분리한다. | [전처리](02_data_analysis/src/preprocess.py) · [주간 결합](02_data_analysis/src/merge_data.py) · [67개 열 정의](02_data_analysis/data/metadata/weekly_dictionary.csv) |
| 평가·검산 | 최근값 유지와 로지스틱 회귀를 연도별로 비교한다. 연차 부록으로 정답을 보완해 표본 변화도 점검한다. | [순차 평가](02_data_analysis/src/rolling.py) · [연차 대조](02_data_analysis/annual_review/evaluate.py) · [결과 검증](02_data_analysis/src/verify.py) |
| 통합 모델·해석 | XGBoost와 LightGBM으로 세 지점을 함께 학습하고 SHAP으로 예측에 기여한 변수를 살펴본다. | [모델 코드](02_data_analysis/week2/models.py) · [라이브러리](02_data_analysis/week2/requirements.txt) · [변수 기여도](02_data_analysis/week2/results/shap_summary.csv) |

**후속 구현** [모델 비교](aqua/06_models/README.md)에 LSTM·GRU를 포함했고, 현재 경보와 예측 근거, 채수 경과일, 점검 항목을 [오프라인 대시보드](aqua/revision/premium/README.md)에 담았다. [주차별 완료 기준](01_domain_research/09_project_recommendations.md)

## 공식 경보가 올라간 주를 얼마나 찾았나

[2022~2025년의 624개 지점·주](02_data_analysis/week2/results/scores.csv)를 연도별로 나눠 과거 자료로 학습하고 다음 해를 평가했다. 공식 3단계 분류에서 현재 단계를 유지하면 지점 평균 macro-F1은 0.858, 수온을 포함한 XGBoost는 0.820이었다. 실제 상향 21건 중 유지 방식은 0건, XGBoost는 10건을 맞혔다. XGBoost의 상향 오탐은 10건이었다.

**상향 전용 모델**은 단계가 오르는지만 따로 학습했다. 상향 확률 문턱은 0.5로 정했다. 두 모델 모두 현재 경계 이상인 50건은 추가 상향이 불가능해 확률을 0으로 뒀다.

![2022~2025년 상향 전용 모델의 연도별 적중과 오탐 비교](02_data_analysis/week2/results/up.svg)

| [상향 전용 비교](02_data_analysis/week2/results/sensitivity.csv) | 미발령 → 관심 | 관심 → 경계 이상 | 전체 미탐 | 전체 오탐 |
|---|---:|---:|---:|---:|
| XGBoost · 수온 포함 | 8/12건 | 0/9건 | 13건 | 0건 |
| LightGBM · 수온 포함, 등급별 가중치 적용 | 9/12건 | 6/9건 | 6건 | 23건 |

XGBoost는 관심에서 경계 이상으로 올라간 9건을 모두 놓쳤다. 가중 LightGBM은 그중 6건을 찾았고 실제 상향이 없었던 603건에서 오탐 23건을 냈다. 이 중 [15건이 2025년에 발생](02_data_analysis/week2/results/by_year.csv)했다. 어떤 모델을 채택할지는 경계 진입을 놓쳤을 때의 부담과 추가 점검 가능 횟수를 함께 고려해 정한다.

<details>
<summary>공식 단계 분류와 변수 기여도 그림 보기</summary>

![세 단계 분류 모델별 macro-F1과 상향 적중 및 오탐](02_data_analysis/week2/results/stage.svg)

![상향 전용 XGBoost의 변수별 평균 절대 SHAP 값과 연도별 차이](02_data_analysis/week2/results/shap.svg)

상향이 가능한 574건에서 XGBoost에 가장 크게 기여한 변수는 최근 공개 세포수의 로그 변환값이었다. [평균 절대 SHAP 값](02_data_analysis/week2/results/shap_summary.csv)은 모델이 예측할 때 각 변수가 얼마나 영향을 줬는지 보여 준다. 생태학적 원인이나 약품 효과는 이 값으로 판단할 수 없다.

</details>

## 도메인 조사에서 주간 데이터까지

[선행연구 15건](01_domain_research/03_literature_review.md)과 [국내외 사례 10건](01_domain_research/04_case_studies.md)을 검토해 [연구 가설 8개](01_domain_research/06_research_questions_and_hypotheses.md)를 정리했다. 예를 들어 기온을 쓰는 모델에 현장 수온을 추가하면 다음 주 농도 구간을 더 잘 구분하는지 확인한다.

| 확인할 질문 | 핵심 자료 | 분석에 쓰는 값 |
|---|---|---|
| 최근 관측과 다음 주 농도는 어떻게 다른가? | 금강유역환경청 조류현황(K02) | 채수일, 공표일, 유해남조류 세포수, 수온 |
| 경보가 실제로 바뀐 날은 언제인가? | 조류경보제 운영 매뉴얼(K03), 금강유역환경청 발령문(K07) | 지점별 발효 시각과 단계 이력 |
| 채수 전 날씨와 댐 운영은 어땠나? | 기상청 청주·대전·보은 관측(K04), K-water 대청댐 자료(K06) | 기온, 강수, 풍속, 일조, 수위, 유입량, 방류량 |

2016년 1월 4일~2026년 12월 14일 월요일 572회와 세 지점을 조합해 1,716개 지점·주를 만들었다. **정답**은 예측일 이후 채수해 확인한 농도 구간이다. 아래 표의 **최근 입력**은 예측일 전에 현황표에 공개됐고 채수 후 14일 이내인 세포수다. 기준 모델 비교에는 14일이 지난 입력도 포함했다.

| 발행 기간 | 전체 지점·주 | 기존 정답 → 연차자료 보완 | 최근 입력도 있는 정답 |
|---|---:|---:|---:|
| 연차자료를 확보한 2017~2024년 | 1,254 | 652 → 1,209 | 531 → 611 |
| 전체 달력 2016~2026년 | 1,716 | 775 → 1,332 | 621 → 701 |

![2017~2024년 발행월별 실측 정답 확보율과 발행 전에 최근 입력을 확보한 비율](02_data_analysis/annual_review/coverage.svg)

[연차자료 보완 결과](02_data_analysis/annual_review/review.md)에서 2017~2024년 정답 확보율은 52.0%에서 96.4%로 높아졌다. 하지만 2~4월 발행분은 정답 294건 중 최근 입력이 있는 경우가 없었다. 연차보고서로 뒤늦게 확인한 관측은 과거의 예측 입력에서 제외했다.

**남은 공백** 확보한 2025년 K02의 유효 채수일은 6월 2일~9월 22일이다. 같은 채수 결과가 발령문에 먼저 공개된 경우도 있어, 2025년 전체 기록과 자료별 공개 시점을 대조해야 한다. [채수일과 게시일 검토](01_domain_research/08_data_requirements.md)

<details>
<summary>기본 수집 범위와 당일 공식 경보의 관계</summary>

- **기본 분석 수집 범위** — [후보 25종](02_data_analysis/data/metadata/data_catalog.csv) 중 17종은 요청 범위에서 확보했고 금강유역환경청 조류현황은 일부 확보했다. [원본 436개](02_data_analysis/data/metadata/download_manifest.csv)는 총 약 237 MB다.
- **변수 정의** — [도메인 변수 사전 94개 항목](01_domain_research/tables/variable_dictionary.csv)에는 향후 확보할 자료가 포함된다. [주간 통합표 67개 열](02_data_analysis/data/metadata/weekly_dictionary.csv)은 입력, 정답, 검산용 열을 구분한다.

기본 분석의 금강청 현황표에서 2017년 5월부터 2026년 12월까지 확보한 [유효 시료 852건](02_data_analysis/outputs/tables/sample_vs_stage.csv) 중 131건이 고농도였다. 그중 채수일이 끝날 때 **경계 이상은 95건, 관심은 30건, 미발령은 6건**이었다. [공식 경보 기준](01_domain_research/01_domain_overview.md)에는 연속 관측과 조류독소 조건도 있다. 대시보드는 다음 주 예상 농도와 현재 발효 중인 경보를 구분해 표시한다.

![세 지점의 채수 농도 구간과 당일 종료 시점의 공식 경보 단계를 비교한 표](02_data_analysis/outputs/figures/04_state.png)

[데이터 요약](02_data_analysis/reports/10_week1_summary.md) · [전체 그림과 해석](02_data_analysis/reports/06_eda_report.md) · [원자료 수집 안내](02_data_analysis/reports/02_data_collection.md)

</details>

## 고농도에 새로 진입하는 주를 찾았나

[2022~2025년 순차 평가](02_data_analysis/outputs/tables/rolling_scores.csv)에서는 [각 평가 연도 시작 전에 정답이 공개된 자료로 학습](02_data_analysis/src/rolling.py)하고 [가중 트리 모델](02_data_analysis/week2/results/scores.csv)과 기준 모델을 기존 현황표의 같은 296개 지점·주에서 비교했다. **신규 진입**은 같은 지점에서 연속 두 주의 실측이 모두 있고, 앞 주에는 1만 세포/mL 미만이었다가 다음 주에 1만 이상이 된 경우다.

| 비교 방법 | 지점 평균 macro-F1 | 고농도 적중 | 신규 진입 적중 | 고농도 오탐 |
|---|---:|---:|---:|---:|
| B0 · 최근 공개된 농도 구간 유지 | 0.588 | 25/48건 | 2/13건 | 19건 |
| B1 · 계절과 지점을 이용한 로지스틱 회귀 | 0.424 | 0/48건 | 0/13건 | 0건 |
| B2 · B1에 최근 세포수의 로그 변환값과 채수 후 경과일 추가 | 0.564 | 10/48건 | 1/13건 | 1건 |
| 가중 XGBoost · 수온 포함 | 0.694 | 26/48건 | 4/13건 | 8건 |
| 가중 LightGBM · 수온 포함 | 0.666 | 24/48건 | 3/13건 | 7건 |

macro-F1은 각 지점에서 세 구간의 F1을 평균한 뒤 세 지점에 같은 가중치를 줘 계산했다. 오탐은 실측이 1만 세포/mL 미만인 248건 중 고농도로 예측한 횟수다.

**평가 기간에 따라 결과가 달랐다.** 가중 XGBoost가 신규 진입을 맞힌 4건 중 3건은 자료가 일부만 있는 2025년에 몰렸다. [2022~2024년만 보면](02_data_analysis/week2/results/by_year.csv) 가중 XGBoost는 1/9건, B0는 2/9건을 맞혔다. [2023~2024년 별도 개발 평가](02_data_analysis/outputs/tables/baseline_summary.csv)는 표본과 학습 기간이 다르다.

![2024년 8월 26일 추동에서 B0가 21일 전의 고농도 시료를 사용한 과정](01_domain_research/figures/forecast_timeline.svg)

**추동 사례** 8월 26일 0시에 확보한 조류현황(K02)의 최신 채수값이 8월 5일의 11,809세포/mL였다. 8월 26일의 낮은 값은 이틀 뒤에 게시됐다. B0가 9월 2일의 고농도를 맞힌 이유는 이전의 높은 값을 그대로 유지했기 때문이다. 최근 공개값이 1만 미만이었다가 다음 실측이 1만 이상이 된 23건에서는 B0가 0건, B2가 1건, 가중 XGBoost가 8건을 맞혔다. 이 23건과 연속 실측 기준 13건은 11건이 겹친다. [두 기준과 재계산 코드](01_domain_research/09_project_recommendations.md)

**평가 표본의 영향** [연차 보완 평가](02_data_analysis/annual_review/review.md)에서는 표본이 296건에서 507건으로 늘면서 B0의 지점 평균 macro-F1이 0.588에서 0.600으로 바뀌었다. 공통 표본의 예측은 같았고, 고농도 적중은 25/48건으로 유지됐다.

## 후속 검증과 시연 범위

1. [발령·해제 시각을 대조](aqua/revision/01_sources/README.md)하고 [공식 단계 상향의 미탐과 오탐](aqua/revision/07_evaluation/README.md)을 집계했다. 담당자가 감당할 수 있는 오탐 횟수는 팀에서 확인한다.
2. 기상·댐 수문 자료의 실제 공개 시각을 확인하고, 비교 실험에서 발견한 고농도 미탐을 지점별로 점검한다. 약품은 [문헌에 나온 공정 사례](01_domain_research/05_problem_definition.md)로 설명한다. 시설별 운전 기록을 확보하기 전에는 주입량과 비용 절감률을 제시하지 않는다.
3. 2025년까지의 자료로 모델을 개발하고 설정을 고정한 뒤 [2026년 자료로 후향 평가](aqua/07_validation/README.md)했다. [새 기간 검증](aqua/revision/shadow/README.md)에서는 매주 예측을 먼저 기록하고 이후 공개되는 관측과 대조한다.

[분석 설계](01_domain_research/07_analysis_methodology.md) · [도메인 권고안](01_domain_research/09_project_recommendations.md) · [추가 자료와 실험 순서](02_data_analysis/reports/09_future_analysis.md)

## 분석 재현

00~09단계는 [재현 안내](aqua/checks/README.md)와 [보완판 검증 절차](aqua/revision/checks/README.md)를 따른다. 아래 명령은 초기 데이터 분석과 모델 비교를 재현한다.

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

연차보고서 대조는 위의 기본 분석 후 같은 폴더에서 별도로 실행한다. Poppler의 `pdfinfo`·`pdftotext`와 한글 글꼴이 필요하다. [연차자료 다운로드와 실행 안내](02_data_analysis/annual_review/README.md)

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python annual_review/run.py
```

2주차 비교는 기본 분석과 연차 대조가 끝난 뒤 실행한다. [통합 모델 설정과 재현 절차](02_data_analysis/week2/README.md)에 평가 기간과 산출물 목록이 있다.

```bash
uv pip install --python .venv/bin/python --target .cache/week2-libs --no-deps -r week2/requirements.txt
PYTHONPATH="$PWD/.cache/week2-libs" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python week2/run.py
```
