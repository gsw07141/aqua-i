# AQUA-I · 본선 영어 발표 Q&A 방어 치트시트 (Top 10 Questions · 30% 배점 대비)

> 본선 심사 배점 중 **질의응답(Q&A)이 30%, 영어 발표가 20%** 로 절반을 차지합니다. 심사위원이 반드시 물어볼 10가지 핵심 공격 질문과 영문·국문 모범 답변입니다.

---

### Q1. Korea's NIER already launched a 7-day AI bloom forecast in May 2026. What is your real differentiation?
- **EN**: "We explicitly benchmark against that reality rather than ignoring it. While national forecasts publish 7-day outlooks, operators still face three gaps: standard persistence misses 85% of sudden new high-concentration onsets, black-box forecasts lack site-specific explanations, and raw predictions are disconnected from legal treatment actions. AQUA-I targets sudden new onsets with 5× higher recall, explains each alert via TreeSHAP, and maps probabilities directly to Annex 3 & 4 statutory actions."
- **KR 핵심**: 국가 예보를 인정하되, ① 신규 고농도 진입 특화(5배 개선), ② TreeSHAP 실시간 원인 설명, ③ 물환경보전법 별표 3·4 정수 조치 연계 3가지 차별점으로 정면 돌파.

### Q2. Why did you freeze 2026 data instead of evaluating on it today?
- **EN**: "To prevent subtle temporal overfitting during model design. Following strict scientific discipline, we locked all feature selection and decision thresholds strictly on 2022–2024 expanding windows, logged 2025 transparently, and kept 2026 untouched for a single final locked retrospective evaluation."
- **KR 핵심**: 설계·변수 선별 중 미래 데이터 오염을 막기 위해 2022–24에서만 튜닝하고 2026년은 최종 1회 블라인드 테스트용으로 완전 동결.

### Q3. Why did tree ensembles outperform LSTM and GRU on your dataset?
- **EN**: "Two structural reasons: our weekly monitoring dataset has ~500 training rows per fold and multi-month winter sampling gaps. Recurrent gates in LSTM and GRU degrade across irregular temporal gaps, whereas 1D-CNN handles local windows better (matching Kim et al., 2024), and physics-engineered gradient-boosted trees excel on small-sample tabular data."
- **KR 핵심**: ~500행 소표본 + 겨울철 비정기 공백 때문에 RNN 게이트가 취약하며, 1D-CNN이 신경망 중 최선(Kim 2024 일치)이지만 물리 파생변수 기반 GBDT가 전반적으로 압도.

### Q4. You collected 57 features across 5 sources—why did pruning down to Top-15 improve fatal misses to zero?
- **EN**: "Collecting broad data first and pruning rigorously via out-of-time validation prevented small-sample variance. Three newly added variables survived into Top-15: nighttime minimum temperature, 7-day dam water-level change, and satellite humidity. Notably, nighttime minimum temperature beat daytime maximum because tropical nights suppress nocturnal vertical mixing and sustain cyanobacterial stratification."
- **KR 핵심**: 많이 모으고 Dev 검증으로 취사선택(57→15)해 소표본 과적합 제거. 야간 최저기온(열대야로 야간 수직혼합 억제)이 살아남으며 4년 치명미탐 0건 달성.

### Q5. Isn't the ×47.5 Hoenam-to-Chudong Risk Ratio just summer seasonality?
- **EN**: "We explicitly tested directional symmetry to rule out pure seasonality. At the watch threshold (≥1,000 cells/mL), upstream-to-downstream risk amplification from Hoenam to Chudong is 17.0×, whereas the reverse direction from Chudong to Hoenam is only 1.65×. TreeSHAP independently confirmed that upstream concentration gap has 3.3× higher impact at downstream Chudong than at upstream Hoenam."
- **KR 핵심**: 단순 계절 동조라면 역방향도 비슷해야 하지만, 관심 기준 하류 방향 ×17.0 vs 역방향 ×1.65의 비대칭성과 TreeSHAP 3.3배 차이로 물리적 전파 입증.

### Q6. Why is your 7-day Chl-a RMSE (6.36 mg/m³) higher than Lee & Kim (2021, 2.44 mg/m³)?
- **EN**: "Lee & Kim (2021) modeled contemporaneous Chl-a using 10 same-day in-situ water quality variables including T-N and T-P. Our task is strictly 7-day-ahead operational forecasting without same-day nutrients—where even the persistence baseline fails with negative R² (-0.51). Our ensemble still cuts Chudong RMSE by 24% and boosts rank correlation from 0.14 to 0.53, while also showing why integrating NIER's nutrient API is our top Week 2 upgrade."
- **KR 핵심**: 선행연구는 당일 10종 수질변수(T-N·T-P 포함) 동시 예측이고, 우리는 7일 선행 예측(기준선 R² -0.51). 2주차 수질DB(T-N·T-P) 연동 근거로 역전 활용.

### Q7. Your chemical dosing savings are based on literature, not Daecheong treatment plant logs. Isn't that a weakness?
- **EN**: "Water-utility dosing logs are non-public national infrastructure data. Rather than fabricating unverified cost claims, we grounded our simulator in real Daecheong intake volume (494k tons/day), real 2025 Chudong Geosmin spikes (209 ng/L), statutory Annex 4 mandates, and peer-reviewed PAC lookup curves (Kim & Choi, 2015, R²=0.96), while submitting formal FOIA requests to Daejeon Waterworks and K-water."
- **KR 핵심**: 비공개 데이터를 억지로 꾸미지 않고 대청호 실취수량(49.4만 톤)·2025 실측 지오스민(209 ng/L)·법령·문헌 조견표로 투명하게 분리 + 정보공개청구 병행.

### Q8. What happens when field sampling is skipped for 2–3 weeks?
- **EN**: "We treat sampling age as an explicit risk signal rather than silently imputing it. Whenever `cells_age_days` exceeds 14 days, our Streamlit dashboard and Quarto simulator trigger an automated Data-Gap Guardrail warning operators to conduct urgent field sampling instead of trusting a stale forecast."
- **KR 핵심**: 채수 경과일 > 14일 자동 가드레일로 맹목적 경보 차단 → 긴급 채수 권고.

### Q9. What cases did even your best model still miss?
- **EN**: "Our error analysis pinpointed a specific physical failure mode: 100× post-flood explosive rebounds—such as July 29, 2024, when cells jumped from 160 to 25,760 in seven days right after monsoon washout. Even then, our Top-15 ensemble flagged Watch level instead of Normal, avoiding catastrophic misses, and integrating hourly upstream turbidity/nutrient sensors is the clearest physical fix."
- **KR 핵심**: 2024-07-29 같은 홍수 세척 직후 1주 100배 폭발 리바운드가 핵심 난제. 그래도 Top-15는 미발생으로 놓치지 않고 관심 이상으로 잡아 치명미탐 0건 유지.

### Q10. How does AQUA-I contribute quantitatively to UN SDGs?
- **EN**: "Directly to SDG 6 (drinking-water safety for 4M+ residents via 5× earlier high-onset detection and zero catastrophic misses), SDG 13 (climate-resilient early warning against heatwaves and tropical nights), and SDG 12 (preventing reactive chemical overdosing and excess sludge via calibrated, threshold-controlled alerts)."
- **KR 핵심**: SDG 6(상수원 안전·치명미탐 0건), SDG 13(폭염·열대야 기후적응), SDG 12(사후 과투입·슬러지 저감).
