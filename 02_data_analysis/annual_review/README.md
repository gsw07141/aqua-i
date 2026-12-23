# 대청호 연차보고서 대조와 주간 정답 보완

[검토 보고서](review.md) · [월별 정답 확보율](coverage.svg) · [지점별 관측과 공식 경보](site_year.svg) · [연도별 출처·다운로드 주소·SHA-256](sources.csv)

2026년 12월 23일 확인. 1주차 현황표는 발행 당시 공개된 관측을 추적하는 데 유용하지만 겨울과 봄의 관측이 드물었다. 같은 경보 지점의 일자별 표가 있는 공식 연차보고서를 골라 누락 시기와 수치를 대조했다. 댐별 발령일수는 경보 이력 검산에만 사용했다. 원자료와 주간 입력 파일은 그대로 둔다.

## 보완 후 달라진 점

![연차보고서로 보완한 월별 정답 확보율과 최근 관측을 갖춘 비율](coverage.svg)

2017~2024년 전체 1,254개 지점·주에서 정답 확보율은 52.0%에서 96.4%가 됐다. 주황색 선은 최근 14일 이내 채수해 발행 전에 공개한 관측까지 있는 경우다. 2~4월에 이 선이 0%인 이유는 예측 당시에 확인할 수 있는 최근 관측이 없었기 때문이다.

![세 지점의 고농도 관측 빈도와 경보 발령일수](site_year.svg)

2024년 문의에서 고농도를 가장 자주 관측했다. 공식 경보가 가장 오래 지속된 곳은 추동이다. 왼쪽은 발행 주에 대응하는 채수 농도, 오른쪽은 실제 발령일 기록을 사용한다. [수치 대조와 평가 결과](review.md)

## 재실행

[기존 분석 환경과 실행법](../README.md)에 따라 1주차 수집·분석 결과가 준비된 복사본에서 실행한다. 현재 작업 공간에는 필요한 결과가 있다. Python 3.12, [고정 패키지](../requirements.txt), Poppler의 `pdfinfo`와 `pdftotext`, 한글 글꼴이 필요하다. 검증 환경의 글꼴은 NanumGothic이다. CPU로 실행하며 GPU, API 인증키는 쓰지 않는다.

```bash
# 02_data_analysis 디렉터리 기준
source .venv/bin/activate
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python annual_review/run.py
```

- [수집 코드](collect.py)는 원문이 없는 경우에만 공개 첨부파일을 내려받는다. 수집만 하려면 `python annual_review/collect.py`를 실행한다. 원문 9개는 합계 381,087,321바이트다. 이미 받은 파일과 새로 받은 파일의 해시를 모두 확인한다. 출처 판본이 달라지면 자동 채택하지 않고 멈춘다.
- [전체 실행](run.py)은 기존 원본 436개를 검증한 뒤 보완 결과를 재생성한다. 기존의 `data/raw`, `data/interim`, `data/processed`, `reports`, `outputs`, `notebooks`에는 쓰지 않는다. 보완 자료를 내려받지 않은 새 환경에서는 [기존 분석](../README.md)의 원자료와 분석표를 먼저 재구성해야 한다.
- `data/external/annual/`에 원문·전사표·가공표·PNG를 저장한다. 보고서에서 언급한 CSV는 모두 이 폴더에 있다. 분석 코드와 이 안내, 출처표, 집계 그래프 SVG 두 개는 `annual_review/`에 있다. 원문과 가공표는 기존 [제외 설정](../.gitignore)을 적용하고 재배포 조건이 확인되기 전까지 로컬에서만 사용한다.

## 직접 다운로드

| 연도 | 공식 자료와 선택 방법 | 대청호 채수표 PDF 쪽 |
|---|---|---|
| 2017·2018 | [MyWater 묶음 게시물](https://www.water.or.kr/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=view&wid=857)에서 해당 연도 첨부 선택 | 212~213, 210~211 |
| 2019·2020 | 기후에너지환경부 디지털도서관에서 [2019년](https://library.mcee.go.kr/#/search/detail/5700551), [2020년](https://library.mcee.go.kr/#/search/detail/5717143) 서지의 공개 PDF 선택. 서지에서 파일이 바로 보이지 않으면 [출처 목록](sources.csv)의 url 열 사용 | 208~209, 170~171 |
| 2021·2022 | MyWater [2021년 PDF](https://www.water.or.kr/upload/board/2024/03/20240320180349_1.pdf#page=174), [2022년 PDF](https://www.water.or.kr/upload/board/2024/03/20240320180411_1.pdf#page=174) | 모두 174~175 |
| 2023·2024 | MyWater [2023년 PDF](https://www.water.or.kr/upload/board/2024/09/20240909131102_1.pdf#page=184), [2024년 PDF](https://www.water.or.kr/upload/board/2026/04/20260414110508_1.pdf#page=194) | 184~185, 194~195 |
| 2025 | [한국수자원공사 사전정보공개](https://www.kwater.or.kr/gov3/sub03/annoView.do?s_mid=1903&seq=5262)의 댐 조류경보제 발령현황 HWPX | 발령일 합계만 수록 |

[MyWater 자료실](https://www.water.or.kr/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=list)과 디지털도서관 공개 검색에서는 2025년 채수 부록을 찾지 못했다. [물환경정보시스템](https://water.nier.go.kr/web/algaeStat?pMENU_NO=195&seq=1837&p_group_seq=1829&menu_mode=2)은 서버에서 HTTP 400을 반환했다. [조류경보제 조회서비스](https://www.data.go.kr/data/15126738/openapi.do)는 이 환경에 인증키가 없어 호출하지 않았다. 2025년 보고서의 미발간 여부는 미확인이다.

## 파일과 필드

| 파일 | 내용과 사용 기준 |
|---|---|
| `manifest.csv`, `dimensions.csv`, `pdf_checks.csv` | 로컬 보관 시각과 해시, CSV 크기, PDF 16쪽의 행 및 토큰 수. 보관 시각과 자료실 게시일은 최초 공표 시각과 구별한다. |
| `annual_samples.csv` | 1,320행 × 14열. 추동·문의·회남 순으로 읽은 440개 채수일 표의 원문 표기와 수온 °C, 클로로필 a mg/m³, 세포수 세포/mL. `report_year`, `pdf_page`, `date_row`는 보고서 연도, 파일 쪽, 해당 쪽 안의 날짜 행 순번이다. |
| `observations_review.csv`, `exceptions.csv` | 기존 관측과 연차 유효 관측을 정리한 1,420행 × 46열 및 확인 대상 28행. `date`와 `date_ann`은 대표 날짜와 연차 날짜, `cells`와 `ann_cells`는 현황표와 연차 세포수다. |
| `weekly_targets_review.csv` | 회고용 정답 1,716행 × 23열. `target_band`는 기존, `review_band`는 보완 구간이다. `review_date`는 선택한 실제 채수일, `review_lead`는 발행일과의 차이(일), `strict_d7`은 날짜 차이 없는 D+7이다. |
| `weekly_review.csv` | 입력·정답·검토 표식 1,716행 × 48열. 검토 전용이다. 모델 입력은 기존 `data/processed/weekly_inputs.csv`에서만 고른다. 키는 `site_id`와 `issue_at`이다. |
| `annual_coverage.csv`, `monthly_coverage.csv`, `weekly_coverage.csv`, `site_year.csv` | 채수 연도별 관측, 발행월과 연도별 정답 및 최근 입력 수. `high_sampling.csv`는 1만 이상 관측의 주간 선택 여부, `eligibility.csv`는 각 연말 훈련 후보 수다. |
| `alert_days_check.csv`, `official_transitions.csv` | 지점·연도별 발령일수와 단계 전환. 차이는 기존 일별 재구성에서 비교 자료를 뺀 값이다. `union`은 세 지점 중 한 곳 이상 발령된 달력 일수라 지점별로 더하지 않는다. |
| `development_review.csv`, `rolling_review.csv`, `sensitivity_scores.csv` | 기존 개발 분할, 연도별 순차 평가, 평가 표본과 문턱별 점수. `original`은 기존, `review`는 보완, `extra`는 추가분이다. `recent`는 채수 후 14일 이내, `d7`은 정확히 7일 뒤에 해당한다. |

- `retro_only=True`인 557개 정답은 회고 평가용이다. 공표일을 소급할 수 없어 `review_available_at`을 비웠다. `value_hold=True`는 숫자나 날짜에 출처 간 차이가 있어 회귀 목표 `review_cells`를 보류했다는 뜻이다. 구간이 일치하면 분류에는 남겼다. `state_asof`와 `state_t7`은 발행 직전과 7일 뒤의 공식 경보 재구성이다. 미발령 0, 관심 1, 경계 이상 2다.
- [추출](extract.py)은 Poppler와 pdfplumber로 날짜·수치·기호를 비교한다. [교차 검토](crosscheck.py)는 날짜 차이와 원표의 연도 오류, 판본 차이, 월 최댓값, 경보 일수를 분리한다. [주간 정답](weekly.py)은 출처와 보류 여부를 따로 남긴다. [그림](figures.py)은 집계 확정 후 생성한다.
- [평가](evaluate.py)는 2023~2024년 고정 개발 분할과 2022~2025년 연도별 순차 평가를 재현한다. 훈련은 기존 정답이 있고 D+9일과 정답 공표 시각이 모두 분할 기준일 전인 행에 한한다. B1은 지점·계절, B2는 여기에 최근 세포수의 log(1+x)와 경과일을 추가한 표준화 로지스틱 회귀다. 세 구간이 모두 관측되지 않은 지점이 있으면 지점 평균 macro-F1은 공란으로 둔다.
- 2025년 보도문 수치는 공지에 인용된 채수일과 함께 `press_quotes_2025.csv`에 보존한다. `press_sensitivity.csv`의 추가 후보는 통합 정답과 학습에서 뺐다. 2026년은 어떤 모형 점수에도 포함하지 않았다.
