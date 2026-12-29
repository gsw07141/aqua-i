# 검토 의견 추적과 재현

기준은 개인 작업본 `f174195`와 2026년 12월 29일자 ‘AQUA-I 대청호 주간 예측과 점검 시스템 최종 검토’ 273줄이다. 이 작업 트리의 [판본 지문과 단계 기준](../00_design/plan.json)에서 원본을 대조할 수 있다. 검토 문서, 행별 실측, 모델, 개인별 기록과 완성 시연 파일은 공개 Git에 복제하지 않는다.

## 권고별 확인 위치

| 검토 문서 범위 | 보완한 검증 | 아직 확인할 사항 |
| --- | --- | --- |
| 1~39 · 종합 | [기준 자료](../00_design/baseline.csv) · [고정 평가 대조](../src/r07.py) · [단계 이력](progress.jsonl) | 연구 절차 통과와 현장 채택 판정을 분리한다. |
| 40~47 · 연구 설계 | [시간 기준](../00_design/README.md) · [최소 준비 시간 가정](../08_policy/lead_requirement.csv) | 담당자에게 필요한 시간과 오탐·미탐 부담은 미승인이다. |
| 48~66 · 자료 | [게시 목록](../01_sources/board_index.csv) · [발령문 대조](../01_sources/source_comparison.csv) · [관측 확보율](../01_sources/label_coverage.csv) | 전체 채수대장, 첫 공표·수정 시각, 과거 공지 누락 여부를 완전히 검증하지 못했다. |
| 67~79 · 정답 | [연차 보류](../02_targets/annual_eligibility.csv) · [판본별 공백](../02_targets/target_status.csv) · [회귀 재학습](../06_selection/regression_sensitivity.csv) | 채수 근거가 없을 때 실제 미채수로 추정하지 않는다. |
| 80~96 · 시차 | [신규·지속·미상](../03_timeline/high_types.csv) · [상향별 시점 복원](../src/r03.py) | 발효 시각을 확인할 수 없는 기간의 시간 단위 선행성은 미상이다. |
| 97~114 · 통계 | [유입량 시차 짝비교](../04_statistics/paired_inflow.csv) · [변수 추가·제거](../06_selection/feature_ablation.csv) | 과거 기상·댐 유입량의 실시간 가용성이 불분명해 모델 입력에서 뺐다. |
| 115~124 · 특성 | [원문 복원](../src/reconstruct.py) · [미래 판본 교란 검사](../05_replay/prefix_tests.csv) · [공개 지연 가정](../05_replay/publication_delay.csv) | 원문 보존 전 교체된 판본과 비공개 내부 공유 시각은 확인할 수 없다. |
| 125~160 · 모델 | [연도별 이전 자료 선택](../06_selection/history_choices.csv) · [자료 경과일](../06_selection/age_sensitivity.csv) · [같은 점검 한도](../06_selection/budget_by_year.csv) | 2026년 고정 평가를 새 선정에 사용하지 않는다. 새 기간 성능은 미측정이다. |
| 161~217 · 평가 | [표시·보류·지점](../07_evaluation/classification.csv) · [실측 공백](../07_evaluation/missingness_sensitivity.csv) · [회귀 비교](../07_evaluation/paired_intervals.csv) · [SHAP 근거](../../07_validation/shap_summary.csv) | 비교는 후향 분석이다. 적은 사건과 시기별 관측 편차를 함께 본다. |
| 218~237 · 정책 | [점검 범위](../08_policy/workload.csv) · [반복 오탐](../08_policy/repeated_false_positives.csv) · [동점](../08_policy/priority.csv) | 주당 추가 확인 1·2곳과 비용비는 가정이다. |
| 238~252 · 화면 | [시연 순서](../09_dashboard/README.md) · [브라우저 시험](../09_dashboard/browser_test.json) · [사용자 시험안](../09_dashboard/TRIAL.md) | 실제 참가자의 선택·시간과 보조기기 사용성은 아직 모른다. |
| 253~273 · 후속 | [예측 기록](../shadow/README.md) · [정식 관측 집계](../shadow/ASSESSMENT.md) | 예행 기록은 제외한다. 직접 측정 전에는 업무 단축·시설 효과를 주장하지 않는다. |

개인 작업본의 `01_sources/private/press_quotes.csv`, `02_targets/private/eligibility.csv`, `03_timeline/private/rises.csv`와 `08_policy/private/decisions.csv`를 이용해 원문 번호와 시점부터 대상 지점까지 확인할 수 있다.

## 저장된 판본 점검

실행 위치는 `aqua/revision`이다. Python 3.12 표준 라이브러리로 다음 검사를 실행한다.

```bash
python3 ../run.py verify-shared
python3 run.py verify-shared
```

기존 10개 단계의 기록, 보완판 코드 지문, 단계별 통과 기준, 이전 단계와 결과 지문 연결을 대조한다. 개인 작업본에서는 아래 명령으로 비공개 파일과 완성 시연 자료까지 확인한다.

```bash
python3 ../run.py verify
python3 run.py verify
```

각 단계가 통과해야 다음 단계가 실행된다. 실패하면 REVIEW와 오류를 기록한다. 07단계 첫 평균 절대 오차 검산에서 비교 열이 잘못 지정돼 실행을 중단했다. [지표 이름 기준 대조](../src/r07.py)로 수정해 기존 고정 결과와 다시 대조했다. 최초 실패 기록도 [실행 이력](progress.jsonl)에 남아 있다.

## 계산을 다시 실행하는 방법

[기준 환경과 자료](../../checks/README.md)의 Python 3.12 환경, 보관 원본 445개와 기존 00~09단계의 비공개 결과가 필요하다. `AQUA_SOURCE`는 원자료의 `data`를 포함하는 `02_data_analysis` 경로다. `../.local/1918190.hwpx`는 [12월 24일 추가 현황표](../../01_inventory/supplement.json)이며 개인 작업본의 예행 입력에만 쓴다. 이 보완판은 CPU에서 실행하며 기존 PyTorch 환경을 바꾸지 않는다.

```bash
uv pip install --python ../.venv/bin/python --target .local/vendor --link-mode=copy -r requirements.txt
../.venv/bin/python checks/reproduce.py
../.venv/bin/python checks/test_shadow.py
../.venv/bin/python shadow/assess.py
```

- [격리 실행기](reproduce.py)는 비어 있는 임시 작업본에 기존 프로젝트와 수정한 분석 코드를 복사한다. 보완판 결과 디렉터리에서는 계획과 동결한 게시물 목록만 가져와 00~08단계를 재실행한다. 분석표, 보고서, 비공개 중간 자료 [66개가 모두 일치했다](reproduction.json). 같은 환경과 동일 자료에 대한 결과다. 실행 시각을 담는 통과 기록과 화면 빌드는 이 개수에 넣지 않는다. 기준 프로젝트 자체의 [이전 재현 기록](../../checks/reproduction.json)과 별개다.
- [새 기간 검사](test_shadow.py)는 실제 비공개 기록을 수정하지 않는다. 별도 모의 입력과 임시 경로에서 예행 기록 제외, 보류·미상·연속 오탐, 열람 시각, 잘못된 관측 연결 등을 검사했다. [검사표](shadow_tests.json)에 집계기와 검사 코드의 지문을 남겼다.
- 09단계는 Chrome 또는 Chromium, Poppler의 `pdfinfo`와 `pdftotext`, Playwright, axe-core 4.11.1이 필요하다. Chrome은 `AQUA_CHROME`, 접근성 검사는 `AQUA_AXE_SCRIPT`로 실행 파일과 `axe.min.js`의 경로를 지정할 수 있다. 기본 위치는 `../.local/assets/node_modules/axe-core/axe.min.js`다. 포함한 글꼴로 빌드할 수 있어 원본 글꼴을 새로 내려받지 않는다.
- 분석과 시연을 함께 새로 만들 때는 **별도 작업본**에서 기존 비공개 입력을 준비한 뒤 `../.venv/bin/python run.py 00-09`를 실행한다. 09단계만 다시 만들 때는 앞선 단계 확인이 끝난 보완판에서 `../.venv/bin/python run.py 09`를 사용한다. 이 명령들은 해당 작업본의 보완판 산출물을 생성한다. 기존 고정 모델의 선정과 2026년 평가 파일을 쓰지 않는다.

[시연 빌드 기록](../09_dashboard/build.json)에 입력 지문, 최종 파일 지문, PDF 검사와 ZIP 내부 목록이 있다. 화면은 자동 시험과 시각 검토를 거쳤다. 접근성 검사에서 개별 화면·규칙 조합 중 색 대비 15건은 지도 배경·겹친 도형·짧은 표기 등으로 자동 판정이 끝나지 않았다. 지도 영역의 이름과 역할은 별도로 확인했다. 접근성 인증과 실제 업무 성과는 별도 검증이 필요하다.

## 별도 작업본의 시연 재생성

기존 고정자료와 보완판 실행 코드를 새 경로로 가져와 00~09를 한 번에 실행했다. 지도 접근성 보완 후에는 같은 경로에서 복원한 00~08 산출물을 사용해 최종 09단계를 다시 생성했다. [09단계 파일별 지문](../09_dashboard/gate.json) 36개 중 33개가 바이트 단위로 일치했다. 두 HTML, 비공개 채점 기준, 화면 캡처, 브라우저 검사표가 여기에 포함된다. 참가자 파일의 제시 순서는 무작위이고 자동 검사에서 캡처하는 두 화면에만 같은 순서를 적용했다.

달랐던 파일은 발표 PDF, ZIP, 두 파일의 지문을 기록한 빌드 결과다. PDF는 생성 시각을 제외한 바이트, `pdftotext -layout`으로 추출한 텍스트와 `pdftoppm -r 108`으로 그린 네 쪽이 일치했다. ZIP 내부에서 PDF 외 네 파일은 완전히 일치했다. 이 비교는 같은 입력과 환경으로 다시 만든 결과에 한정한다.
