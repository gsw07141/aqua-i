# AQUA-I | 대청호의 1주 뒤 조류경보와 고농도 진입 예측

**[2주차 모델 비교와 재현 방법](week2/README.md)** · [1주차 연차보고서 대조](annual_review/review.md) · **[1주차 회의용 요약](reports/10_week1_summary.md)** · [그림 8개와 해석](reports/06_eda_report.md) · [데이터 목록](data/metadata/data_catalog.csv) · [기관별 다운로드 안내](reports/02_data_collection.md) · [공유 검토용 파일 목록](outputs/tables/file_inventory.csv)

**매주 월요일, 다음 주에 대청호 어느 수역의 경보가 올라갈까?** 문의·추동·회남 세 지점의 과거 자료를 합쳐 일주일 뒤 공식 경보 단계와 실제 채수 농도를 각각 예측했다. 1주차에 수집한 자료로 2주차 통합 모델을 비교했다.

## 2주차 결과를 그림으로 보기

2022~2025년을 한 해씩 평가했다. 매번 그해가 시작되기 전 자료로 훈련했다. 과거 경보는 복원한 이력이라 당시의 공표 시각이 모두 확인된 것은 아니다. 2026년은 학습과 성능 평가에서 제외했다.

### 1. 지금 단계를 그대로 예측하면 무엇을 놓칠까

![공식 경보 3단계 예측에서 방법별 지점 평균 macro-F1, 상향 적중 수와 오탐 수](week2/results/stage.svg)

[공식 경보 624건](week2/results/scores.csv) 중 582건은 일주일 뒤에도 단계가 같았다. 현재 단계를 유지하는 방법이 평균 점수는 높았지만 실제 상향은 하나도 찾지 못했다. 수온을 포함한 XGBoost는 상향 21건 중 10건을 맞혔고 10건을 잘못 경고했다. [오탐 중 7건은 회남](week2/results/by_site.csv)에서 발생했다.

### 2. 경보 상향만 따로 예측하면 얼마나 달라질까

![상향 여부만 학습한 모형의 연도별 적중 비율과 전체 오탐 횟수](week2/results/up.svg)

상향 여부만 다시 학습한 아래 두 모델은 같은 624건에서 서로 다른 결과를 냈다. 분류 문턱은 0.5로 고정했다.

| 상향 전용 모델 | 미발령 → 관심 | 관심 → 경계 이상 | 미탐 | 오탐 |
|---|---:|---:|---:|---:|
| XGBoost | 8/12건 | **0/9건** | 13건 | 0건 |
| 가중 LightGBM | 9/12건 | **6/9건** | 6건 | 23건 |

[현재 단계별 집계](week2/results/sensitivity.csv)에서 XGBoost는 경계 진입을 전부 놓쳤다. 훈련에서 드문 사례에 더 큰 비중을 준 LightGBM은 경계 진입 6건을 찾았지만 오탐이 늘었다. 다음 실험에서는 경계 진입을 놓치는 경우와 추가 점검이 필요한 오탐을 따로 세고, 현장에서 감당할 수 있는 점검 횟수를 기준으로 비교한다.

### 3. 상향 예측에 어떤 관측이 중요했나

![상향 전용 XGBoost의 주요 변수 6개와 연도별 평균 절대 SHAP 값](week2/results/shap.svg)

[SHAP 분석](week2/results/shap_summary.csv)에서 현재 경계 이상인 50건을 제외한 574건을 살폈다. XGBoost의 예측 점수에 가장 크게 기여한 변수는 최근에 공개된 세포수였다. 2023년에는 수온의 기여도가 세포수보다 컸다. 그림의 숫자는 예측 점수에 미친 영향의 크기이며, 농도를 얼마나 바꿀 수 있는지 알려주는 수치는 아니다.

### 4. 실제 세포수가 1만 세포/mL를 넘는 주는 찾았나

![실측 농도 구간 모델의 지점 평균 macro-F1과 고농도 신규 진입 적중 및 오탐](week2/results/cells.svg)

[금강청 현황표로 평가한 296건](week2/results/scores.csv)에서 가중 XGBoost는 직전 구간 유지보다 고농도 신규 진입을 2건 더 맞혔고 고농도 오탐은 19건에서 8건으로 줄었다. 다만 적중한 신규 진입 4건 중 3건은 2025년에 몰렸다. [2022~2024년만 보면](week2/results/by_year.csv) 가중 XGBoost가 1/9건, 직전 구간 유지가 2/9건을 맞혔다. 다른 연도에도 같은 개선이 이어질지는 아직 알 수 없다.

[실험 조건과 전체 해석](week2/README.md) · [연도별 훈련·평가 구간](week2/results/folds.csv) · [지점별 혼동행렬](week2/results/confusion.csv) · [성능 차이의 불확실성](week2/results/paired_intervals.csv)

## 1주차 결과를 그림으로 보기

**연차보고서를 추가해 겨울과 봄의 관측 공백을 줄였다.** 2017~2024년 월요일 418회와 세 지점을 조합한 1,254건 중, 다음 주 실제 농도 구간을 확인할 수 있는 경우가 652건에서 1,209건으로 늘었다. 아래에서 ‘정답’은 예측 후 채수해 확인한 세포수 구간을 뜻한다.

[보완 검토 보고서](annual_review/review.md) · [연차보고서 다운로드와 실행 방법](annual_review/README.md) · [공식 출처 9개](annual_review/sources.csv)

### 관측 공백이 줄어든 달

![2017~2024년 월별로 확인한 다음 주 농도 구간의 비율과 14일 이내 공개 관측을 함께 갖춘 비율](annual_review/coverage.svg)

막대는 다음 주 실측을 확인할 수 있는 비율이다. 주황색 선은 예측 전에 공개된 최근 14일 이내의 채수 결과까지 있는 비율이다. 2~4월에는 실측 정답이 12건에서 294건으로 늘었지만 최근 입력은 0건이었다. 겨울철 예측을 검증할 때는 직전 관측이 얼마나 오래된 것인지 함께 살펴야 한다.

| 범위 | 기존 정답 | 보완 정답 | 최근 관측과 정답을 모두 확보한 건수 |
|---|---:|---:|---:|
| 연차보고서를 확보한 2017~2024년, 총 1,254건 | 652 | 1,209 | 531 → 611 |
| 전체 달력 2016년 1월~2026년 12월, 총 1,716건 | 775 | 1,332 | 621 → 701 |

[연차표와 현황표를 대조한 결과](annual_review/review.md) 추가된 정답 557건 중 554건은 1천 세포/mL 미만이었다. 과거 발행 시점에 공개 여부를 확인할 수 없는 추가 정답은 사후 평가에만 썼다.

### 고농도가 관측된 주와 공식 경보가 발령된 날

![문의·추동·회남의 연도별 고농도 관측 주와 관심·경계 발령일 수](annual_review/site_year.svg)

2024년에는 문의에서 고농도가 50주 중 9주 관측돼 세 지점 중 가장 많았다. 관심 또는 경계가 발령된 기간은 추동이 105일로 가장 길었다. 두 지표는 시간 단위와 발령 조건이 다르다. 2025년은 각 지점에서 정답이 있는 17주만 왼쪽 표에 들어간다.

![금강청 현황표에서 채수 농도와 같은 날 종료 시점의 경보 단계가 일치하는지 비교한 교차표](outputs/figures/04_state.png)

[최초 현황표 852건](outputs/tables/sample_vs_stage.csv)에서 1만 세포/mL 이상인 131건 중 채수일 종료 시점에 경계였던 경우는 95건이었다. 나머지 36건은 관심 30건과 미발령 6건이었다. 그래서 공식 경보 단계를 예측할 때는 실제 발효 이력을 쓰고, 고농도 신규 진입은 별도로 평가한다.

### 다음 주 고농도를 얼마나 맞혔나

![2023~2024년 고정 개발 구간의 기준선별 분류 성능과 고농도 재현율](outputs/figures/06_baselines.png)

[고정 개발 구간 170건](outputs/tables/baseline_summary.csv)에서 직전 구간을 유지하면 고농도 31건 중 18건을 맞힌다. 반면 아래 표는 해마다 과거 자료로 다시 훈련한 [2022~2025년 순차 평가](outputs/tables/rolling_scores.csv)다. 연속 두 주에 걸쳐 1만 세포/mL 미만에서 이상으로 오른 13건을 따로 셌다.

| 296개 지점·주에 적용한 방법 | 지점 평균 macro-F1 | 고농도 적중 | 신규 진입 적중 | 고농도 오탐 |
|---|---:|---:|---:|---:|
| 직전 구간 유지 | 0.588 | 25/48 | 2/13 | 19 |
| 계절과 지점 | 0.424 | 0/48 | 0/13 | 0 |
| 계절과 지점에 최근 세포수와 경과일 추가 | 0.564 | 10/48 | 1/13 | 1 |

지점마다 세 구간의 F1을 평균하고 세 지점에 같은 가중치를 줬다. [회고 평가 표본을 507건으로 늘린 경우](annual_review/review.md) 직전 구간 유지 점수는 0.600이 됐고 신규 진입 적중은 2/13으로 같았다. 낮은 농도의 평가 표본이 늘면 평균 점수가 올라갈 수 있어 진입 적중과 오탐을 함께 읽어야 한다.

<details>
<summary>기존 현황표로 본 계절성, 지점 분포, 상관관계, 경보 달력 그림 6개 펼치기</summary>

#### 위치와 시료 분포

![세 지점의 위치와 유효 시료 중 고농도 비율](outputs/maps/sites.png)

[지점별 집계](outputs/tables/by_site.csv)에서 회남은 290건 중 60건이 고농도였다. 위치 표시는 경보 지점 세 곳에 한정한다.

![연도와 지점별 고농도 채수 비율과 표본 수](outputs/figures/01_year.png)

각 지점에서 그해 실제 채수한 횟수를 분모로 삼았다. 같은 지점에서도 여름철에 측정이 집중된 해는 고농도 비중이 커질 수 있다.

![연차표 추가 전 달력에서 발행월마다 연결된 주간 정답](outputs/figures/02_coverage.png)

첫 그림의 보완 전 상태를 더 긴 달력에서 볼 수 있다. 2017년부터 시작한 이 그림은 2016년을 포함한 전체 달력과 분모가 다르다.

![최초 현황표의 세포수 분포와 지점별 고농도 표본](outputs/figures/03_distribution.png)

중앙값은 750세포/mL이고 최댓값은 206,126세포/mL였다. [고농도 표본 131건 중 111건](reports/06_eda_report.md)이 8~9월에 몰렸다.

#### 예측 변수와 공식 경보

![최근 관측을 확보한 주의 세포수와 기상·수문 변수 상관행렬](outputs/figures/05_correlation.png)

최근 14일 이내 채수값과 다음 주 정답이 있는 621건에서 직전 세포수와 다음 실측의 순위상관은 0.709였다. 계절과 지점의 영향을 함께 받을 수 있어 인과관계로 해석하지 않는다.

![세 지점의 하반기 공식 조류경보 단계 변화](outputs/figures/07_calendar.png)

발효일과 해제일로 복원한 경보 달력이다. 오래 유지되는 기간과 실제로 단계가 바뀐 주를 구분해 평가한다. [집계 기준과 예외](annual_review/review.md)

</details>

## 왜 이 다섯 자료를 골랐나

매주 월요일에 **다음 주 어느 지점에서 유해남조류 농도가 높아질지** 예측하려면 채수 결과가 필요하다. 또 현장에서 언제 경보가 바뀌었는지 확인하려면 발령 기록이 필요하다. 두 기록을 따로 수집하고, 채수 전의 기상과 댐 운영 조건을 비교할 수 있는 자료를 더했다. 25개 후보 중 **세 지점과 관측 날짜가 맞는지, 당시 공개된 값인지, 같은 출처에서 다시 받을 수 있는지**를 우선 확인했다.

| 자료 | 선택한 이유 | 분석에서 맡은 역할 |
|---|---|---|
| K02 금강청 조류현황 | 문의·추동·회남의 채수일, 세포수, 수온을 한 표에서 확인할 수 있다. | 다음 주 실제 농도를 정답으로 만들고, 발행일 전에 공개된 최근값을 입력으로 썼다. |
| K03 조류경보제 운영 매뉴얼 | 과거 발령 구간과 경보 지점 코드가 한 문서에 있어 연도별 집계와 위치를 검산할 수 있다. | 2016~2024년 발령 이력과 지점 대응을 확인했다. |
| K07 금강청 발령문 | 매뉴얼 이후의 변동을 이어서 볼 수 있고 실제 발효일과 시각이 적혀 있다. | 2025~2026년 단계 변화를 복원하고 채수일의 농도와 비교했다. |
| K04 기상청 일 관측 | 지점별로 대응시킨 청주·대전·보은 관서에서 기온, 강수, 풍속과 일조를 같은 일 단위로 얻을 수 있다. | 기상 조건이 다른 주를 비교했다. 강수 공란의 의미가 불확실해 월합으로 보완한 값은 예측 입력에서 제외했다. |
| K06 K-water 대청댐 일 수문 | 세 지점이 공유하는 댐의 수위·유입·방류가 4,368일간 이어져 있다. | 최근 7일과 그 전 7일의 유입량·강우량을 비교해 시간차가 예측에 도움이 되는지 살폈다. |

예를 들어 고농도 채수 131건 중 당일 종료 시점에 경계였던 사례는 [95건](outputs/tables/sample_vs_stage.csv)이었다. 세포수로 경보 단계를 대신 정하면 나머지 36건에서 실제 상태와 달라진다. 그래서 **채수 농도 예측**과 **공식 경보 변화 평가**를 분리했다.

[선정 기준·보조 자료의 활용 범위](reports/01_data_research.md) · [기관별 다운로드 예시와 전체 수집 현황](reports/02_data_collection.md) · [자료별 이용 조건](data/metadata/licenses.md)

## 원본 데이터 받기

**표본 한 건만 보려면** [금강청 조류현황 게시물](https://mcee.go.kr/gg/web/board/read.do?boardId=1916280&boardMasterId=715&menuId=10141)에서 첨부 HWPX를 열어 대청호 세 지점의 채수일과 세포수를 확인한다. [수집 안내](reports/02_data_collection.md)에는 핵심 5종의 원문과 직접 다운로드 예시가 있다.

**분석 자료 전체를 받으려면** 팀 저장소 읽기 권한이 있는 계정으로 아래 명령을 실행한다. 원본 18종 436개(약 237 MB)를 각 제공처에서 받는다. 이 경로에는 공공데이터포털 API 키가 필요 없다. 최초 수집본의 개별 URL과 저장 위치는 [수집 목록](data/metadata/download_manifest.csv)에 고정했다.

```bash
git clone --branch junseong/week1-data --single-branch https://github.com/gsw07141/aqua-i.git
cd aqua-i/02_data_analysis
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.lock
uv pip check
python src/download_data.py
```

이미 브랜치를 받은 팀원은 `02_data_analysis`에서 환경 설정부터 진행한다. 가상환경까지 준비했다면 활성화 후 마지막 명령만 실행한다. 정상 종료하면 `data/raw/`에 원본이 생긴다. 중간에 연결이 끊기면 같은 명령으로 이어 받는다. 등록된 해시와 다른 기존 파일이 있으면 덮어쓰지 않고 멈춘다.

**분석용 CSV까지 만들려면** 같은 폴더와 환경에서 아래 명령을 실행한다. 원본이 이미 있으면 해시를 대조하고 분석 단계로 넘어간다. 바로 분석까지 진행할 때는 앞의 `python src/download_data.py`를 생략해도 된다.

```bash
python src/run.py
python src/notebooks.py
python src/verify.py
# 연차보고서 보완 분석에는 Poppler가 필요하다.
python annual_review/run.py
```

**2주차 모형과 그림을 재현하려면** 위 분석을 마친 같은 폴더에서 아래 명령을 실행한다. [두 라이브러리](week2/requirements.txt)는 캐시에 설치한다. [실험별 설정과 산출물](week2/README.md)

```bash
uv pip install --python .venv/bin/python --target .cache/week2-libs --no-deps -r week2/requirements.txt
PYTHONPATH="$PWD/.cache/week2-libs" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python week2/run.py
```

주간 통합표는 `data/processed/weekly_integrated.csv`에 생성된다. 1주차 기준 1,716행 × 67열이다. 모델 개발 시에는 같은 폴더의 `weekly_inputs.csv`와 `weekly_targets.csv`를 지점과 발행 시각으로 연결한다. [67개 열의 정의와 용도](data/metadata/weekly_dictionary.csv)에서 정답과 검산 열을 확인할 수 있다.

## 연차자료를 보완하기 전의 결과

- 2026년 12월 23일 기준 [원본 436개](data/metadata/download_manifest.csv), 237,094,980바이트. 국내외 후보 25종 중 범위 내 성공 17종, 금강청 조류현황 부분 성공 1종, 미저장 7종이다. 금강청 현황·발령문, 운영 매뉴얼, 기상청 관측, K-water 댐 장부가 중심이다. [자료별 크기와 미확보 사유](reports/02_data_collection.md)에 기간과 단위를 적었다.
- [분포도](outputs/figures/03_distribution.png)에서 최초 공표 세포수 852건 중 131건이 1만 세포/mL 이상이었다. 그중 111건은 8~9월이었다. [공간 비교](outputs/maps/sites.png)는 유효 채수 건수로 나눈 비율이다.
- [달력 1,716개 지점·주](outputs/tables/join_rates.csv) 중 유효 정답이 775개(45.16%), 직전 공개 세포수도 있는 행은 763개다. 미관측을 저농도로 채우지 않았다.
- [2023~2024년 개발 평가](outputs/figures/06_baselines.png) 170건에서 지점 평균 macro-F1은 최근 구간 유지 0.606, 계절·지점 0.404, 최근값 추가 0.473이었다. [2022~2025년 순차 평가](outputs/tables/rolling_scores.csv)에서 최근 구간 유지는 고농도 신규 진입 13건 중 2건을 맞혔다. 다음 비교에서는 평균 점수와 신규 진입 적중·오탐을 함께 본다.

## 실행 환경

분석 폴더 안에서 Linux, Python 3.12.3, uv, CPU로 실행했다. 기존 팀 환경 설정은 없었다. 데이터 규모가 작고 표 추출과 검증이 주된 연산이라 GPU와 PyTorch는 쓰지 않았다. 한글 글꼴은 NanumGothic을 사용했다. Malgun Gothic, AppleGothic, Noto Sans CJK KR도 인식한다. Python에서 그래프가 깨지면 해당 글꼴이 시스템에 등록됐는지 확인한다.

[직접 의존성](requirements.txt)과 [검증한 전체 버전](requirements.lock)을 분리했다.

uv가 없는 환경에서는 Python 3.12의 `python -m venv .venv`와 활성화 후 `python -m pip install -r requirements.lock`을 사용할 수 있다. 검증에 assert를 사용하므로 Python 최적화 옵션은 끈다. 현재 기록된 해시와 행 수는 이 버전의 원본과 보고서에 대응한다.

### 다시 받을 때와 다시 계산할 때

[전체 실행](src/run.py)은 아래 1~7단계를 순서대로 호출하며 오류가 나면 멈춘다. 원본이 있으면 네트워크 다운로드를 건너뛰고 해시를 대조한다. 재수집에 필요한 `data/metadata/download_manifest.csv`와 `data/metadata/bulletins.csv`는 이 브랜치에 포함돼 있다. 기본 분석에는 키가 필요 없다. 원본은 건드리지 않고 이 폴더 안에서 파생표와 그래프를 다시 만든다.

| 순서 | 단독 실행 명령 | 주된 결과 |
|---|---|---|
| 1 | `python src/download_data.py` | 목록에 고정된 HTTPS 파일 중 누락 파일만 검증 후 저장. 연결 실패 시 같은 명령으로 재개 |
| 2 | `python src/validate_data.py` | 해시·형식·압축·표 구조, [품질표](data/metadata/data_quality.csv), [원표 사전](data/metadata/data_dictionary.csv), 보조 자료 부분표 |
| 3 | `python src/preprocess.py` | 현황 판본, 채수, 단계 구간과 변경, 일별 기상·수문·재분석 표 |
| 4 | `python src/merge_data.py` | 주간 입력·정답·통합표, [주간 변수 사전](data/metadata/weekly_dictionary.csv), 결합률 |
| 5 | `python src/eda.py` | 분포, 연·월·계절·지점, 상관, 시차, 시간순 예비 평가 |
| 6 | `python src/visualize.py` | 한글 PNG 8개, 3,300 × 1,920픽셀, 300dpi |
| 7 | `python src/catalog.py` | 실제 프로파일에 연결한 후보·점수·출처 표 |
| 8 | `python src/notebooks.py` | 기존 노트북 5개를 각자 새 커널에서 처음부터 실행해 출력 저장 |
| 9 | `python src/verify.py` | 1주차 수치, 공개일·키, 노트북 출력, PNG, 링크, 제외 규칙, 공유 후보 텍스트 검산 및 파일 목록 생성 |

단계 8~9는 별도로 실행한다. 로그는 `logs/pipeline.log`에 쌓인다. 최초 수집 실패 기록은 수집 당시의 로컬 `logs/failed.csv`에만 보관했다. 재수집 시각·새 해시는 로컬 `data/metadata/retrievals.local.csv`에 쓴다. 다운로드 제한이나 인증 요청이 뜨면 중지하고 [수집 상세](reports/02_data_collection.md)에서 공식 경로를 확인한다. 원본이 변경되면 표의 기간·값·헤더를 대조하고 동일 판본으로 간주할 근거를 확인한다. 포털 경로 변경·동적 엑셀 때문에 향후 바이트 동일성은 보장되지 않는다. 새 기준일의 데이터를 추가할 때는 이번 주 버전을 따로 보존한다.

### 이번 실행의 확인 범위

2026년 12월 23일 11시 15분 2초부터 54초까지(KST) 고정한 의존성 67개를 확인하고 보관 원본으로 분석과 노트북 실행, 최종 검사를 마쳤다. 436개 파일의 해시와 구조, 표본·공개일·매칭률, 시차 동률과 구간 경계, 노트북 5개의 코드 셀 16개, 그림 8개와 내부 링크 144개를 검사했다. 그림은 별도로 열어 한글·범례·잘림을 확인했다. 로컬 실행 기록은 `logs/reproduction.log`, `logs/notebooks.log`, `logs/verification.log`다.

초기 공유 후보 81개에 연차 보완 자료 12개, 2주차 분석 코드·설명·집계·그림 19개를 추가했다. 로컬 전용 산출물 26개는 초기 분석 기준이다. 원본, 로그, 환경, 캐시와 개인별 API 응답은 이 건수에서 제외했다. 정해 둔 민감정보 패턴에 일치하는 공유 후보 텍스트는 없었다. 목록은 현재 폴더의 제외 규칙을 적용한 결과다.

### 선택 API

[조류경보 K15](https://www.data.go.kr/data/15126738/openapi.do) · [수질 K16](https://www.data.go.kr/data/15081073/openapi.do) · [방류수 K17](https://www.data.go.kr/data/15099032/openapi.do) · [슬러지 K18](https://www.data.go.kr/data/15064529/fileData.do) · [ASOS](https://www.data.go.kr/data/15059093/openapi.do) · [댐 수문](https://www.data.go.kr/data/15099110/openapi.do)

해당 서비스의 활용 승인을 받고 [환경변수 예시](.env.example)의 변수명에 일반 인증키(Decoding)를 셸에서 설정한다. 예시 파일은 자동으로 읽지 않는다. 아래는 Bash에서 입력을 노출하지 않는 방법이다. 발급 키로 실제 응답을 확인하지 못한 선택 경로이며 기본 분석과 분리돼 있다.

```bash
read -rs -p '공공데이터포털 일반 인증키 입력 ' DATA_GO_KR_KEY
export DATA_GO_KR_KEY
python src/optional_api.py K15 2024 8 3008G40
python src/optional_api.py K16 2024 8 3008B40
python src/optional_api.py K17 2024 8 3008110
unset DATA_GO_KR_KEY
```

[선택 수집 코드](src/optional_api.py)의 인수는 서비스, 연도, 월, 지점 코드 순이다. K17은 연 단위라 월을 조회에 쓰지 않는다. K18은 확인한 시설코드가 필요하다. 기본 100행씩 최대 100쪽, 새 페이지 전 1초 간격, 일시 오류 재시도를 적용했다. 발급 조건과 남은 호출 한도를 먼저 확인한다. 기존 XML이 있으면 재검사하고 빈 결과와 인증 오류는 분석 원본에 넣지 않는다. 결과와 키를 제외한 기록은 `data/external`에 저장한다. 단위와 가용일을 확인한 후 별도로 결합해야 한다.

## 폴더와 분석 파일

| 위치 | 용도 |
|---|---|
| `data/raw` | 기관별 원본. 원본 436개 경로와 URL은 수집 목록에 별도 수록 |
| `data/interim` | 전체 판본과 의심 행, 경보 이력, 일별 기상·수문, 검사 지역표, 검증용 예측값 |
| `data/processed` | 첫 게시본 samples, 복원 상태 alerts_daily, 보조표 wamis_monthly·lake_study, 주간 CSV 3개 |
| `data/external` | 선택 API 응답 위치. 이번 분석에는 인증 응답 없음 |
| `data/metadata` | 후보·품질·열 사전, 수집 기록, 이용 조건, 지점 대응표 |
| `src`, `notebooks` | 재실행 모듈과 설명용 노트북 |
| `reports`, `outputs` | 한국어 보고서, figures 그래프·maps 위치도·tables 집계표 |
| `logs`, `.cache`, `.venv` | 로컬 실행 기록, 캐시, 독립 환경 |

모형에는 `data/processed/weekly_inputs.csv`(17열)의 허용 변수를 쓰고 `weekly_targets.csv`(10열)를 `site_id, issue_at` 두 열로 1대1 연결한다. 검산용 날짜와 파일명은 학습 열에서 제외한다. `weekly_integrated.csv`(67열)는 사후 집계와 정답도 포함한다. 결합·시점 규칙은 [통합 문서](reports/05_data_integration.md)를 따른다.

**노트북 읽는 순서**

[01 현황](notebooks/01_data_overview.ipynb) → [02 품질](notebooks/02_data_quality.ipynb) → [03 전처리](notebooks/03_preprocessing.ipynb) → [04 탐색](notebooks/04_eda.ipynb) → [05 통합 분석](notebooks/05_integrated_analysis.ipynb)

**보고서 읽는 순서**

[00 업무 근거](reports/00_project_understanding.md) · [01 조사](reports/01_data_research.md) · [02 수집](reports/02_data_collection.md) · [03 품질](reports/03_data_quality.md) · [04 전처리](reports/04_preprocessing.md) · [05 결합](reports/05_data_integration.md) · [06 탐색](reports/06_eda_report.md) · [07 주요 판단](reports/07_key_insights.md) · [08 한계](reports/08_data_limitations.md) · [09 후속 분석](reports/09_future_analysis.md) · [10 회의용 요약](reports/10_week1_summary.md)

## GitHub 공유 범위와 출처

1주차 데이터 분석 결과는 비공개 팀 저장소의 `junseong/week1-data` 브랜치에서 공유한다. 기본 브랜치는 `main`이다. 재현에 필요한 수집 목록과 코드는 이 폴더에 포함했다.

| 공유 구분 | 파일 또는 조건 |
|---|---|
| 브랜치에 포함 | 코드, 의존성 2개, 빈 인증 변수 예시, 제외 규칙, 보고서, 집계와 그림만 출력한 노트북, 시각화, 선별한 통계표, 사전·수집 경로·해시와 출처 |
| 원출처가 재사용을 허용하는 자료 | K01·05·08~14는 포털 표시상 제한 없음. I01~04는 출처·변형·허가 조건 표시 필요. 이번에는 원본·가공 행을 전부 로컬에 둔다. |
| 별도 다운로드 | K02·03·04·06·07은 해당 원본의 재배포 조건이 불명확하다. 첨부에 개인 연락처나 제3자 자료가 섞일 수 있다. 재배포 금지 여부를 단정하지 않는다. |
| 대용량 | K08 단일 파일 140,882,790바이트, I02 27,860,147바이트, I01 20,527,563바이트. 모두 재수집 방식 |
| 로컬 전용 | 원본·중간·최종·선택 API, 지점 대응표, 관측 예시가 있는 열 프로파일·급변 행·강수 월합 검산표, 재수집 기록, 환경·키·로그·캐시 |

[자료별 이용 조건과 출처](data/metadata/licenses.md)와 [제외 규칙](.gitignore)을 함께 확인한다. 검증 코드는 Git 패턴을 파일 경로에 대입하고 공유 후보의 텍스트에서 연락처·키 형식과 절대 홈 경로를 찾는다. 자료를 외부로 재배포하기 전에는 각 제공기관의 이용 조건을 다시 확인한다.

## 해석 한계와 다음 실험

관측이 빈 달과 게시 지연, 과거 상태의 무발령 가정, 관서와 수역의 거리, 자료별 공개 시각 차이가 남아 있다. 기상·댐·재분석 자료의 시점이 입증되지 않은 분석은 회고 비교다. 실제 주입률과 비용 자료는 없다. 2025년 순차 점수를 이미 확인했다. 2026년은 관측 사례를 검토했으며 모형 채점은 보류했다. 오탐 상한과 비교 표본을 먼저 고정하고 새 진입을 더 찾는지 검증한 뒤 후향 시험과 새 시즌 전향 검증을 구분한다.
