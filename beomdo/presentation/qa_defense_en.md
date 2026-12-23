# AQUA-I 본선 영어 발표 예상 질문 10개

> 본선에서 나올 만한 질문 10개와 영문 답변 초안, 국문 요지입니다. 수치는 `outputs/tables/`의 표와 맞춰 두었습니다.

---

### Q1. Korea's NIER already launched a 7-day AI bloom forecast in May 2026. What is your real differentiation?
- **EN**: "We explicitly benchmark against that reality rather than ignoring it. While national forecasts publish 7-day outlooks, operators still face three gaps: standard persistence misses 85% of sudden new high-concentration onsets, black-box forecasts lack site-specific explanations, and raw predictions are disconnected from legal treatment actions. Our high-sensitivity model catches 10 of 13 new onsets against 2 of 13 for persistence, at a false-alarm rate of 10.1% against 7.7%. It explains each alert via TreeSHAP and maps probabilities to Annex 3 & 4 statutory actions."
- **KR 핵심**: 국가 예보를 인정하고 세 가지를 더한다. ① 신규 고농도 진입 탐지(10/13, 기준선 2/13, 오탐률 10.1% 대 7.7%), ② TreeSHAP 원인 설명, ③ 물환경보전법 별표 3과 4의 정수 조치 연계.

### Q2. Why did you freeze 2026 data instead of evaluating on it today?
- **EN**: "To prevent subtle temporal overfitting during model design. Following strict scientific discipline, we locked all feature selection and decision thresholds strictly on 2022–2024 expanding windows, and report 2025 separately. No 2026 record enters training, tuning, or evaluation; 2026 is kept for one final test. Descriptive statistics and the time-lapse do show 2026."
- **KR 핵심**: 변수와 임계값은 2022~2024년에서만 골랐고 2025년은 따로 보고한다. 2026년은 학습, 튜닝, 평가에 쓰지 않고 최종 평가 한 번에만 쓴다(타임랩스와 지점 통계에는 들어 있음).

### Q3. Why did tree ensembles outperform LSTM and GRU on your dataset?
- **EN**: "Two structural reasons: our weekly monitoring dataset has ~500 training rows per fold and multi-month winter sampling gaps. Recurrent gates in LSTM and GRU degrade across irregular temporal gaps, whereas 1D-CNN handles local windows better (matching Kim et al., 2024), and physics-engineered gradient-boosted trees excel on small-sample tabular data."
- **KR 핵심**: ~500행 소표본 + 겨울철 비정기 공백 때문에 RNN 게이트가 취약하며, 1D-CNN이 신경망 중 최선(Kim 2024 일치)이지만 물리 파생변수 기반 GBDT가 전반적으로 압도.

### Q4. You collected 57 features across 5 sources. Why did pruning down to Top-15 improve fatal misses to zero?
- **EN**: "Collecting broad data first and pruning rigorously via out-of-time validation prevented small-sample variance. Three newly added variables survived into Top-15: nighttime minimum temperature, 7-day dam water-level change, and satellite humidity. Notably, nighttime minimum temperature beat daytime maximum because tropical nights suppress nocturnal vertical mixing and sustain cyanobacterial stratification."
- **KR 핵심**: 많이 모으고 Dev 검증으로 취사선택(57→15)해 소표본 과적합 제거. 야간 최저기온(열대야로 야간 수직혼합 억제)이 살아남으며 4년 치명미탐 0건 달성.

### Q5. Isn't the ×47.5 Hoenam-to-Chudong Risk Ratio just summer seasonality?
- **EN**: "We have not ruled that out yet. The ratio compares 6 of 25 weeks with 1 of 198 weeks, so it rests on a single event in the comparison group, and season is not controlled. What we can say is that at the watch threshold (≥1,000 cells/mL) the ratio is 17.0× from Hoenam to Chudong and 1.65× in the reverse direction. We present it as an observed lead that tells operators when to watch Chudong, and a season-matched comparison is our next check."
- **KR 핵심**: 아직 배제하지 못했다. 6/25 대 1/198이라 비교 쪽이 1건이고 계절을 통제하지 않았다. 관심 기준에서 하류 방향 17.0배, 반대 방향 1.65배라는 관측까지 말하고, 계절을 맞춘 비교를 다음 확인으로 둔다.

### Q6. Why is your 7-day Chl-a RMSE (6.36 mg/m³) higher than Lee & Kim (2021, 2.44 mg/m³)?
- **EN**: "Lee & Kim (2021) modeled contemporaneous Chl-a using 10 same-day in-situ water quality variables including T-N and T-P. Our task is strictly 7-day-ahead operational forecasting without same-day nutrients, where even the persistence baseline fails with negative R² (-0.51). Our ensemble still cuts Chudong RMSE by 24% and boosts rank correlation from 0.14 to 0.53, Adding NIER nutrients lowers Chudong RMSE further to 6.03, although R² is still only 0.21."
- **KR 핵심**: 선행연구는 당일 수질변수 10종(T-N, T-P 포함)으로 같은 날을 맞히고, 우리는 7일 뒤를 맞힌다(기준선 R² -0.51). 수질 DB 영양염을 더하면 RMSE가 6.03까지 줄지만 R²는 0.21이다.

### Q7. Your chemical dosing savings are based on literature, not Daecheong treatment plant logs. Isn't that a weakness?
- **EN**: "Water-utility dosing logs are non-public national infrastructure data. Rather than fabricating unverified cost claims, we grounded our simulator in real Daecheong intake volume (494k tons/day), real 2025 Chudong Geosmin spikes (209 ng/L), statutory Annex 4 mandates, and peer-reviewed PAC lookup curves (Kim & Choi, 2015, R²=0.96). We have not filed an information-disclosure request yet."
- **KR 핵심**: 비공개 자료를 꾸미지 않고 대청호 실취수량(49.4만 톤), 2025년 실측 지오스민(209 ng/L), 법령, 문헌 조견표로 나눠 적었다. 정보공개청구는 아직 넣지 않았다.

### Q8. What happens when field sampling is skipped for 2–3 weeks?
- **EN**: "We treat sampling age as an explicit risk signal rather than silently imputing it. Whenever `cells_age_days` exceeds 14 days, our Streamlit dashboard and Quarto simulator trigger an automated Data-Gap Guardrail warning operators to conduct urgent field sampling instead of trusting a stale forecast."
- **KR 핵심**: 채수 경과일 > 14일 자동 가드레일로 맹목적 경보 차단 → 긴급 채수 권고.

### Q9. What cases did even your best model still miss?
- **EN**: "Our error analysis found a specific physical failure mode: 100× post-flood explosive rebounds, such as July 29, 2024, when cells jumped from 160 to 25,760 in seven days right after monsoon washout. Even then, our Top-15 ensemble flagged Watch level instead of Normal, avoiding catastrophic misses, and integrating hourly upstream turbidity/nutrient sensors is the clearest physical fix."
- **KR 핵심**: 2024-07-29 같은 홍수 세척 직후 1주 100배 폭발 리바운드가 핵심 난제. 그래도 Top-15는 미발생으로 놓치지 않고 관심 이상으로 잡아 치명미탐 0건 유지.

### Q10. How does AQUA-I contribute quantitatively to UN SDGs?
- **EN**: "Directly to SDG 6 (drinking-water safety for 4M+ residents by catching 10 of 13 new high onsets against 2 of 13 for persistence), SDG 13 (climate-resilient early warning against heatwaves and tropical nights), and SDG 12 (preventing reactive chemical overdosing and excess sludge via calibrated, threshold-controlled alerts)."
- **KR 핵심**: SDG 6(상수원 안전, 신규 진입 10/13 탐지), SDG 13(폭염과 열대야 기후적응), SDG 12(사후 과투입과 슬러지 저감).
