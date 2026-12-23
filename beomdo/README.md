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
| **⑤ 다중소스 확장 + Top-15 취사선택** | 8TB 레이크에 **대청댐 18열 수문(대전 실취수량 일 49.4만 톤·수위변동·수문방류)** + **Open-Meteo 3지점 실측좌표(13,104행)** + **NASA POWER 위성(4,368행)** 결합 → 57개 중 **Top-15 선별** 시 **2022–2025 4년간 치명미탐(경계→미발생) `0건` 달성** (신규 ≥1만 7/13, FPR 7.26%로 B0보다 낮음) | **야간 최저기온(`om_temperature_2m_min_7d`)** 이 낮 최고기온보다 상위 채택 → 야간 수직혼합 억제로 성층 유지되는 육수학 메커니즘 실증 |

---

## 핵심 산출물 바로가기

| 산출물 | 경로 | 활용 용도 |
|---|---|---|
| **3탭 Streamlit 시연 프로토타입** | [`app/streamlit_app.py`](app/streamlit_app.py) | `streamlit run beomdo/app/streamlit_app.py` (AppTest 검증 완료 · 3탭) |
| **인터랙티브 Quarto 리포트** | [`report/index.html`](report/index.html) ([`.qmd` 소스](report/index.qmd)) | 단일 파일 자립형 HTML — 브라우저로 바로 열어 **영상·Plotly 10년 확대 차트·SHAP 탐색·정수장 대응 시뮬레이터** 체험 |
| **10년 녹조 타임랩스 영상** | [`outputs/media/daecheong_10yr_timelapse.mp4`](outputs/media/daecheong_10yr_timelapse.mp4) ([GIF](outputs/media/daecheong_10yr_timelapse.gif)) | 본선 영어 발표 PPT 삽입용 1280×720 HD MP4 |
| **논문·발표용 고해상도 피규어** | [`fig1_mechanism_architecture.png`](outputs/figures/fig1_mechanism_architecture.png) · [`fig2_spatial_propagation.png`](outputs/figures/fig2_spatial_propagation.png) · [`fig3_onset_model_shap.png`](outputs/figures/fig3_onset_model_shap.png) | KCI 보고서 및 본선 슬라이드 직투입 |
| **박범도 직접 실행 체크리스트** | [`docs/01_action_requests_for_beomdo.md`](docs/01_action_requests_for_beomdo.md) | `data.go.kr` 5종 링크 · 정보공개청구 문안 · 박정수 교수님 메일 · 단톡방 복붙 공지 |
| **대회 분석·역할·Quarto 배포 가이드** | [`docs/00_competition_and_role.md`](docs/00_competition_and_role.md) | 2026(동계) 한밭대 지속가능공학 미니프로젝트 경진대회(본선 2027.01.19~20) 공략표 |
| **정량 결과 & 피처 취사선택표** | [`outputs/tables/`](outputs/tables/) | 전파 배율, 물리 선행검정, 모델 벤치마크, **다중소스 피처 취사선택(`expanded_feature_selection.csv`)**, SHAP CSV |

### 피규어 미리보기

![물리 메커니즘 및 아키텍처](outputs/figures/fig1_mechanism_architecture.png)
![시공간 전파 분석](outputs/figures/fig2_spatial_propagation.png)
![모델 벤치마크 및 TreeSHAP](outputs/figures/fig3_onset_model_shap.png)

---

## 1줄 전체 재현 방법

436개 공식 원본(237MB)은 팀 규칙에 따라 Git에서 제외하며, 8TB HDD(`/mnt/archive/home/beomdo/raw/aqua-i`) 또는 `02_data_analysis/data`를 자동 인식합니다.

```bash
source /mnt/archive/home/beomdo/venvs/aqua-i/bin/activate
python beomdo/src/run_all.py
```
