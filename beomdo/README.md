# AQUA-I · 대청호 녹조 7일 선행예측 인사이트 & 프로젝트 방향성 제안

> **한 줄 요약**: 대청호 10년 공공데이터 + 공식 수질DB(3,530건) + 대청수계 15년 슬러지(1,211건)를 분석한 결과, **상류 회남에서 하류 대전 취수탑(추동)으로 이어지는 47.5배 위험 전파**를 확인했고, 비누수 선별 GBDT로 **신규 경계 진입 탐지 5배 향상(10/13, 치명미탐 0건)** 과 **오탐률 42% 절감(4.44%)** 을 달성했습니다.

![2017–2026 대청호 녹조 시공간 확산 타임랩스](outputs/media/daecheong_10yr_timelapse.gif)

---

## 1. 그림으로 먼저 보는 핵심 인사이트 4가지

### ① 회남(상류)이 터지면 다음 주 추동(대전 취수탑) 진입 위험이 47.5배 뛴다

- 추동에서 역대 발생한 신규 경계(≥10,000 cells/mL) 진입 7건 중 **6건(85.7%)** 이 상류 회남이 먼저 ≥1만에 도달한 직후 발생했습니다 (`0.5% → 24.0%`, **47.5×**).
- 관심 기준(≥1,000)에서도 하류 방향(`회남 → 추동`)은 **17.0×** 인 반면 역방향(`추동 → 회남`)은 **1.65×** 에 불과해, 단순 여름 계절성이 아닌 물리적 전파임을 확인했습니다.

![Fig 2: 시공간 전파 및 방향성 비대칭](outputs/figures_pub/fig2_spatial.png)

---

### ② 소표본·겨울 공백에서는 물리 선별 GBDT가 딥러닝(LSTM·GRU)을 압도한다

- 2022–2025 비누수 순차검증(2026년 완전 동결)에서 **고감도 15변수 선별 앙상블**은 기준선(최근값 유지) 대비 신규 ≥1만 진입을 **2/13 → 10/13 (5배)** 으로 끌어올리고 **4년간 치명미탐 0건**을 달성했습니다.
- 공식 수질DB(영양염·수직성층)를 결합한 **정밀 20변수 앙상블**은 역대 최고 **Macro-F1 0.746 · AUROC 0.957** 을 기록하면서 **오탐률을 7.66% → 4.44%로 42% 낮췄습니다.**
- 4주 시계열 딥러닝 중에서는 **1D-CNN(5/13, 치명미탐 0)** 이 LSTM·GRU를 크게 앞섰습니다. TreeSHAP에서도 `상류 농도차`의 중요도가 회남(0.018) → 문의(0.051) → 추동(0.059)으로 3.3배 커집니다.

![Fig 3: 개발 프론티어, 딥러닝 대 GBDT 비교, 지점별 SHAP](outputs/figures_pub/fig3_models_shap.png)

---

### ③ 추동 취수탑 7일 수치 예측도 뒷받침된다 (세포수 R² 0.747 · Chl-a R² +62%)

- 7일 선행 `log(1+세포수)` 회귀에서 **추동 취수탑 $R^2 = 0.747$, $\rho = 0.898$** 로 기준선($R^2 = 0.294$) 대비 2.5배 개선했습니다.
- 7일 선행 `Chl-a` 회귀는 기준선($R^2 = -0.51$)이 무너지는 난제이나, 공식 수질DB 영양염 결합만으로 추동 RMSE가 `6.32 → 6.03`으로 줄고 **$R^2$가 +62% 상승**했습니다.

![Fig 4: 유해남조류 및 추동 클로로필-a 7일 회귀](outputs/figures_pub/fig4_regression.png)

---

### ④ 실측 수직 열성층(14°C) · 심층 저산소(3.6 mg/L) · 15년 실측 슬러지 급증(+49~67%)

- 공식 수질DB 3,530건에서 추출한 **표층−심층 수온차($\Delta T$)** 가 전체 74개 변수 중 **중요도 4위**를 기록했습니다 (여름철 회남 중앙값 **14.0°C**, 추동 심층 최저 DO **3.6 mg/L** · 최저 N:P 비 **53**).
- K-water 대청수계 15년 실측 슬러지(1,211건)에서 녹조·홍수기 슬러지가 겨울 대비 **천안 +49% (480 → 716톤/월)**, **청주 +67% (295 → 494톤/월)** 급증함을 확인해 **UN SDG 12(슬러지·약품 저감)** 실측 근거를 확보했습니다.

![Fig 5: 실측 수직성층, 심층 DO 및 N:P, 15년 슬러지 급증](outputs/figures_pub/fig5_biogeochem_sludge.png)

---

## 2. 팀 전체 프로젝트 방향성 & 오늘 회의 제안 4가지

팀장(`gsw07141-week1` SRS v0.3)과 준성(`junseong/week1-data`) 브랜치를 모두 검토해 **충돌을 해결하고 본선(2027.01.19~20) 대상 완성도를 뽑기 위한 방향성**을 정리했습니다. *(상세 문서: [`docs/02_team_direction_and_srs_proposal.md`](docs/02_team_direction_and_srs_proposal.md))*

![Fig 1: 비누수 주간 구조, 회남 선행 위험증폭, 신규 진입 대 오탐률](outputs/figures_pub/fig1_overview.png)

1. **SRS 라벨 충돌 해결 → “2단계 조기경보” 구조 확정**
   - 공식 발령 이력만 직접 맞추면 2회 연속 규정 탓에 전 주 복사만으로 정확도 94.6%·상향 적중 0건의 함정에 빠집니다.
   - **제안**: ML 타깃은 **다음 주 채수 3구간**으로 고정하고, Streamlit 화면에서 **`[현재 공식 단계] + [이번 주 1회 초과 여부] + [AQUA-I 예측]`** 을 결합해 *공식 경계 발령 7~14일 전 선제 경고* 로 제시합니다.
2. **최종 결과물 4종으로 범위 못 박기 (챗봇·자체 웹 제외)**
   - **① 3탭 Streamlit 시연 앱** (`정밀/고감도 이중 모드` + `14일 채수공백 경고` + `지오스민 >300 ng/L 범위초과 경고`)
   - **② Quarto 인터랙티브 웹 리포트** (GitHub Pages 영구 QR코드)
   - **③ 본선 영어 발표 슬라이드 + 20초 타임랩스 MP4 + 1분 시연 녹화 백업**
   - **④ KCI 형식 최종 보고서 + 공개 GitHub**
3. **약품·슬러지 설득력 완성 (정보공개청구 대기 없이도 완결)**
   - 대전 실취수량(**49.4만 톤/일**), 2025 추동 지오스민(**209 ng/L**)·마이크로시스틴 제거율(**100%**), 대청수계 15년 실측 슬러지(**+49~67%**)를 실측 축으로 두고, PAC 주입률만 문헌 조견표(Kim & Choi 2015) 시나리오로 투명하게 표기합니다.
4. **5인 역할 재편 (미푸시 팀원 2인 즉시 투입)**
   - `gsw07141`(SRS v0.4·`main` 통합·KCI 보고서), `junseong00`(마스터 파이프라인 동결·**2026 최종 1회 블라인드 평가**), `beomdo-park`(ML/XAI·피규어·Quarto Pages), **팀원 4**(Streamlit 2단계 경보 UI 완성·Cloud 배포 + **선행논문 13편 원문 수치 검증**), **팀원 5**(**영어 본선 발표 20% + Q&A 30% = 배점 50% 전담**).

---

## 3. 바로 열어보기 & 실행 링크

- **인터랙티브 연구 리포트 (브라우저 더블클릭)**: [`report/index.html`](report/index.html)
- **본선 영어 발표 슬라이드 & Q&A 10선**: [`presentation/finals_en.html`](presentation/finals_en.html) · [`presentation/qa_defense_en.md`](presentation/qa_defense_en.md)
- **KCI 형식 논문 초안**: [`paper/aqua_i_kci_draft.md`](paper/aqua_i_kci_draft.md)
- **팀 통합 방향성 & SRS 검토 제안서**: [`docs/02_team_direction_and_srs_proposal.md`](docs/02_team_direction_and_srs_proposal.md)
- **휴대형 3탭 Streamlit 시연 앱 (145KB 데모 번들 내장, 어디서나 즉시 실행)**:
  ```bash
  streamlit run beomdo/app/streamlit_app.py
  ```

<details>
<summary>📂 전체 코드 · 데이터 테이블 · 1줄 재현 명령 펼치기</summary>

- **피규어 벡터 PDF + PNG**: [`outputs/figures_pub/`](outputs/figures_pub/) (`fig1`~`fig5`)
- **정량 결과 CSV**: [`outputs/tables/`](outputs/tables/) (`full_model_comparison_gbdt_vs_dl.csv`, `k16_nutrient_classification_benchmark.csv`, `kwater_daecheong_sludge_summary.csv`, `spatial_conditional_risk.csv`, `shap_importance_by_site.csv` 등)
- **전체 재현**:
  ```bash
  source /mnt/archive/home/beomdo/venvs/aqua-i/bin/activate
  python beomdo/src/run_all.py
  ```

</details>
