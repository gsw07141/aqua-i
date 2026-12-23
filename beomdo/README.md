# AQUA-I · Beomdo Research Workspace (`beomdo/`)

**대청호 유해남조류 7일 선행예측 · 시공간 전파 메커니즘 · 물리 기반 비누수 GBDT + TreeSHAP · 인터랙티브 Quarto 리포트**

> `junseong/week1-data`가 구축한 436개 공식 공공 원본(237MB) 수집·검증 파이프라인과 **충돌 없이 시너지**를 내도록 설계한 박범도(`beomdo-park`)의 연구·모델링·시각화 작업 공간입니다.

![대청호 10년 녹조 타임랩스](outputs/media/daecheong_10yr_timelapse.gif)

---

## 30초 핵심 인사이트 (Real Empirical Discoveries)

| 핵심 발견 | 실측 수치 | 팀·심사위원 시사점 |
|---|---|---|
| **① 상류(회남)→취수장(추동) 시공간 전파** | 회남 ≥1만 시 다음 주 추동 신규 ≥1만 진입확률 **24.0% (6/25)** vs 평시 **0.5% (1/198)** (**Risk Ratio ×47.5**) | 추동 취수탑 역대 신규 경계 진입 7건 중 **6건(85.7%)** 이 회남 선행 직후 발생 (역방향 추동→회남 관심 RR은 ×1.65에 불과 → 물리적 상류→하류 전파 입증) |
| **② 신규 고농도 진입의 물리 선행 신호** | 진입 직전 7일 평균기온 **26.9°C** vs 평온 여름 **23.4°C** ($p=5\times 10^{-6}$), 수온 **25.4°C** vs **22.5°C** ($p=0.0002$), 일조·무풍 성층지수 **212.5** vs **100.5** ($p=0.0002$) | 장마 유입(영양염 공급) 후 고온·성층·상류 확산이 겹칠 때 폭발 발현 |
| **③ 비누수 신규 진입 예측 돌파** | 2022–2024 Dev: Macro-F1 **0.625 → 0.750 (+0.124)**, 신규 ≥1만 적중 **2/9 → 4/9 (2×)**, 오탐률 **7.5% → 5.6% (오히려 감소)**<br>2022–2025 전체: 신규 ≥1만 적중 **2/13 → 7/13 (3.5×)**, 치명미탐(경계→미발생) **4건 → 1건** | `train.target_available_at < eval_year` 엄격 준수, **2026년 최종 블라인드 홀드아웃 완전 보존** |
| **④ TreeSHAP 지점별 물리 자동 학습** | `상류-자지점 농도차`의 \|SHAP\| 기여도: 회남 **0.018** → 문의 **0.051 (2.8×)** → 추동 **0.059 (3.3×)** | 모델이 스스로 하류 취수탑일수록 상류 농도차에 민감하다는 육수학 구조를 학습 |
| **⑤ 다중소스 확장 + Top-15 취사선택** | 8TB 레이크에 **대청댐 18열 수문(대전 실취수량 일 49.4만 톤·수위변동·수문방류)** + **Open-Meteo 3지점 실측좌표(13,104행)** + **NASA POWER 위성(4,368행)** 결합 → 57개 중 **Top-15 선별** 시 **2022–2025 신규 ≥1만 진입 `10/13 (5× B0)` · 4년 연속 치명미탐 `0건`** 달성 | **야간 최저기온(`om_temperature_2m_min_7d`)** 이 낮 최고기온보다 상위 채택 → 야간 수직혼합 억제로 성층 유지되는 육수학 메커니즘 실증 |
| **⑥ 딥러닝(LSTM·GRU·1D-CNN) 비교 & 보조 회귀** | 4주 시계열 1D-CNN(신규 5/13·치명미탐 0) > LSTM(2/13)·GRU(1/13), 전체적으로는 물리 GBDT 우세 · **추동 취수탑 7일 `log(세포수)` 회귀 `R² = 0.747` (B0 0.294 대비 2.5×, Spearman 0.898)** | 소표본·겨울 공백 환경에서의 모델 선택 근거 & 수치 회귀 뒷받침 확보 |
| **⑦ 공식 NIER 수질DB(`K16` 3,530건) & K-water 슬러지(`K18` 1,211건)** | 실측 수직 열성층(`k16_strat_dt`, 회남 여름 14.0°C)이 **74개 중 중요도 4위** · `Master_Top20_WithK16` **F1 0.746 · AUROC 0.957 · 오탐률 4.44% (기준선 대비 42%↓)** · 추동 `Chl-a` R² **+62%** · 대청수계 여름 슬러지 **천안 +49.2% / 청주 +67.3%** 실측 | 육수학 실측 검증 + **UN SDG 12(슬러지 저감)** 정량 근거 완성 |

---

## 핵심 산출물 바로가기

| 산출물 | 경로 | 활용 용도 |
|---|---|---|
| **3탭 Streamlit 시연 프로토타입** | [`app/streamlit_app.py`](app/streamlit_app.py) | `streamlit run beomdo/app/streamlit_app.py` (145KB 휴대형 데모 번들 내장 · Cloud/팀원 PC 즉시 실행) |
| **인터랙티브 Quarto 리포트** | [`report/index.html`](report/index.html) ([`.qmd` 소스](report/index.qmd)) | 단일 파일 자립형 HTML — 영상·Plotly·SHAP·K16/슬러지·정수장 시뮬레이터·DL/회귀 비교 포함 |
| **본선 영어 발표 슬라이드 & Q&A 10선** | [`presentation/finals_en.html`](presentation/finals_en.html) · [`qa_defense_en.md`](presentation/qa_defense_en.md) | 2027.01.19~20 영어 본선용 RevealJS 슬라이드(20초 영상 & 피규어 5종 내장) + 30% 배점 Q&A 방어 시트 |
| **KCI 형식 논문 초안** | [`paper/aqua_i_kci_draft.md`](paper/aqua_i_kci_draft.md) | 국문/영문 초록, 서론~결론, 선행연구 13편 매핑, 실측 표 완성본 |
| **10년 녹조 타임랩스 영상** | [`outputs/media/daecheong_10yr_timelapse.mp4`](outputs/media/daecheong_10yr_timelapse.mp4) ([GIF](outputs/media/daecheong_10yr_timelapse.gif)) | 발표 슬라이드 삽입용 HD MP4 |
| **논문·발표용 IJCAI급 피규어 5종 (PDF+PNG)** | [`fig1`](outputs/figures_pub/fig1_overview.png) · [`fig2`](outputs/figures_pub/fig2_spatial.png) · [`fig3`](outputs/figures_pub/fig3_models_shap.png) · [`fig4`](outputs/figures_pub/fig4_regression.png) · [`fig5`](outputs/figures_pub/fig5_biogeochem_sludge.png) | IJCAI 2027 논문 표준(STIX 세리프·7.0in 실측폭·벡터 PDF) — 기존 초안은 `outputs/figures/`에 보존 |
| **대회 분석·역할·Quarto 배포 가이드** | [`docs/00_competition_and_role.md`](docs/00_competition_and_role.md) | 2026(동계) 한밭대 지속가능공학 미니프로젝트 경진대회 공략표 |
| **정량 결과 & 피처 취사선택표** | [`outputs/tables/`](outputs/tables/) | 전파 배율, DL vs GBDT 비교, 보조 회귀, K16/다중소스 취사선택, 15년 슬러지 요약, SHAP CSV |

### IJCAI/Nature 스타일 논문 피규어 미리보기 (Vector PDF + 300 DPI PNG)

![Fig 1: Leak-free setup, Hoenam risk jump, onset vs FPR](outputs/figures_pub/fig1_overview.png)
![Fig 2: Lag-1 spatial correlation & directional asymmetry](outputs/figures_pub/fig2_spatial.png)
![Fig 3: Dev frontier, GBDT vs DL models, site SHAP](outputs/figures_pub/fig3_models_shap.png)
![Fig 4: 7-day cyanobacteria & Chudong Chl-a regression](outputs/figures_pub/fig4_regression.png)
![Fig 5: Measured vertical stratification, bottom DO, 15-yr sludge](outputs/figures_pub/fig5_biogeochem_sludge.png)

---

## 1줄 전체 재현 방법

436개 공식 원본(237MB)은 팀 규칙에 따라 Git에서 제외하며, 8TB HDD(`/mnt/archive/home/beomdo/raw/aqua-i`) 또는 `02_data_analysis/data`를 자동 인식합니다.

```bash
source /mnt/archive/home/beomdo/venvs/aqua-i/bin/activate
python beomdo/src/run_all.py
```
