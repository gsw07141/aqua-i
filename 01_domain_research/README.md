# AQUA-I · 대청호 녹조 예측과 정수 대응

**1주차 도메인 조사와 2주차 분석 대조**　2026년 12월 23일 검토본

대청호 문의·추동·회남에서 다음 주에 유해남조류가 늘어날 수역을 미리 찾고, 취수·정수 담당자가 무엇을 확인해야 할지 제시하는 프로젝트다. 이 자료는 12월 17일 회의에서 요청한 발생 원인·시기 조사와 후속 데이터 수집·검증 설계를 담았다.

**회의 전에는 [발표용 요약](10_week1_summary.md)과 [검토할 결정 사항](09_project_recommendations.md)을 먼저 읽는다.** 데이터를 다루는 팀원은 [자료 명세 6절](08_data_requirements.md)에서 실제 주간 표의 열 이름과 시점 기준을 확인한다.

[프로젝트 개요](https://github.com/gsw07141/aqua-i/blob/junseong/week1-data/README.md) · [데이터 분석과 재현](../02_data_analysis/README.md) · [주간 표 67개 열](../02_data_analysis/data/metadata/weekly_dictionary.csv)

## 결론과 추천 순서

1. **두 예측의 정답을 구분한다.** 4주 실행안은 1주 뒤 [공식 경보](01_domain_overview.md)의 미발령·관심·경계 이상을 목표로 한다. 1주차에 모델을 비교한 실측은 1천 미만, 1천 이상~1만 미만, 1만 이상 세포/mL로 구분한다. [2022~2025년 공식 상향](../02_data_analysis/annual_review/review.md) 21건 중 현재 단계 유지 방식이 맞힌 경우는 없었다.
2. **새로 위험해진 주를 따로 센다.** [2022~2025년 실측 순차 평가](09_project_recommendations.md)에서 최근 공개 구간 유지 방식은 고농도 48건 중 25건, 신규 진입 13건 중 2건을 맞혔다. 두 적중은 21일 전과 14일 전의 높은 값을 유지한 결과였다. [연차자료를 추가한 분석](../02_data_analysis/annual_review/review.md)에서도 이 적중 건수는 그대로였다.
3. **현장 판단의 근거를 보여 준다.** [국가 7일 예측과 실제 사례](04_case_studies.md)를 고려해 당시 이용 가능한 자료, 공식 발령 시각, 점검 순서를 한 화면에 배치한다. 약품 부분은 [문헌 예시](05_problem_definition.md)에 한정한다.

## 읽을거리와 공유할 표

| 파일 | 쓰임 |
|---|---|
| [00 · 프로젝트 이해](00_project_understanding.md) | 회의록을 포함한 원자료 5개, 역할·일정의 확정 범위 |
| [01 · 녹조와 경보](01_domain_overview.md) | 발생 원리, 용어, 상수원 경보와 기관별 대응 |
| [02 · 산업 및 동향](02_industry_and_trends.md) | 대청호 지점별 발령 기록, 국내외 통계·정책과 SDGs |
| [03 · 선행연구](03_literature_review.md) | 학술지 논문 14편과 연구보고서 1건, 이 중 원문 9편 심층 검토 |
| [04 · 적용 사례](04_case_studies.md) | 국내 5건·해외 5건의 운영·연구·경진대회와 한계 |
| [05 · 문제 정의](05_problem_definition.md) | 예측 시점·대상과 사용자의 판단, 약품·비용 계산의 전제 |
| [06 · 연구 질문](06_research_questions_and_hypotheses.md) | H01~H08의 예상 방향, 변수, 비교와 판정 조건 |
| [07 · 분석 방법](07_analysis_methodology.md) | 기준선, 시간순 분할, 표본 누수 방지, 평가 지표 |
| [08 · 데이터 요구사항](08_data_requirements.md) | 자료군 우선순위, 결합 기준, 분석용 주간 표와의 대응 |
| [09 · 프로젝트 권고안](09_project_recommendations.md) | 개발 평가 해석, 축소 기준, 공정자료 요청 문안과 남은 일정 |
| [10 · 회의용 요약](10_week1_summary.md) | 발표에 쓸 사례와 의결 목록 |
| [발령일 그래프](figures/alert_days.svg) | 2017~2024년 문의·추동·회남별 관심·경계 일수와 합계 |
| [프로젝트 개념도](figures/project_overview.png) · [예측 구조도](figures/project_framework.svg) | 실측 농도 예측에서 취수·정수 점검까지의 AI 생성 삽화와, 공식 경보 및 실측 평가의 구분 |
| [개발 흐름도](figures/development_flow.svg) · [추동 사례](figures/forecast_timeline.svg) | 구현된 분석 환경과 후속 계획, 채수·공표 시차에 따른 기준 모델의 한계 |
| [자료 출처](references/references.md) | 접근일, 정책·공식 통계·내부 자료의 위치와 검증 한계 |
| [논문표](references/papers.csv) · [BibTeX](references/papers.bib) | L01~L15의 서지·데이터·결과·재현성 및 인용 키 |
| [사례표](references/case_studies.csv) | C01~C10의 기관·기간·성과·기술과 원출처 |
| [데이터 요구사항 CSV](tables/data_requirements.csv) | D01~D10의 필수 항목·단위·URL·확보 상태 |
| [변수 사전](tables/variable_dictionary.csv) | 팀 표준 변수 94개의 자료형, 원필드, 용도와 검증 방법 |
| [가설표](tables/hypotheses.csv) | 가설 8개의 근거 ID·자료 ID·비교 방법과 채택 기준 |

CSV는 모두 UTF-8 BOM이다. 먼저 가설표의 `data_ids`를 공백으로 나눈 뒤 데이터 요구사항의 `data_id`에 연결한다. `required_variables`는 변수 사전의 `variable`로 확인한다. 코드와 원자료를 이 조사 폴더에 포함하지 않았다.

## 2주차 개발 결과와 남은 검토

- 2025년 현황표 공백과 발령문에 먼저 공개된 값을 확인한다. 지점 대응과 공표·발효 이력을 검증한 구간에서 공식 단계를 평가한다.
- [2주차 통합 모델](../02_data_analysis/week2/README.md)에서 상향 전용 XGBoost와 가중 LightGBM은 관심 → 경계 이상 9건 중 각각 0건과 6건을 맞혔다. 실제 상향이 없는 603건 중 오탐은 각각 0건과 23건이었다. 허용 가능한 추가 점검 횟수를 검토한다.
- [2022~2025년 순차 평가](../02_data_analysis/outputs/tables/rolling_scores.csv)는 개발 기록으로 두고 설계를 고정한 뒤 2026년 확정 자료로 후향 평가한다. [겨울학기 계획안](00_project_understanding.md)의 발표 예정일, 팀별 제출 요건과 공정자료 요청 여부를 확인한다.

수치는 기관·논문 보고값, 팀의 분석 결과, 가상 계산 예시로 구분했다. 팀이 확정해야 할 항목은 [회의용 요약](10_week1_summary.md)에 모았다.
