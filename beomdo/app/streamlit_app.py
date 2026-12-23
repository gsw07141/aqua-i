"""AQUA-I · 3-Tab Interactive Streamlit Prototype (Cloud & Local Portable Edition).

Works out-of-the-box on Streamlit Cloud, Windows, macOS, and Linux using the bundled
~145 KB demo dataset in `beomdo/app/data/` (no 8TB HDD mount required).

Run locally:
    streamlit run beomdo/app/streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
APP_DATA = APP_DIR / "data"
BEOMDO_ROOT = APP_DIR.parent
TABLES = BEOMDO_ROOT / "outputs" / "tables"
MEDIA = BEOMDO_ROOT / "outputs" / "media"
CACHE_8TB = Path("/mnt/archive/home/beomdo/raw/aqua-i/beomdo_cache")

SITES = ["회남", "문의", "추동"]
SITE_META = {
    "회남": {"en": "Hoenam (Upstream Hotspot)", "color": "#DC2626", "role": "상류 조기 발화점"},
    "문의": {"en": "Munui (Midstream)", "color": "#D97706", "role": "중류 확산 전이구간"},
    "추동": {"en": "Chudong (Daejeon Intake)", "color": "#0891B2", "role": "하류 대전 취수탑 (일 49.4만 톤)"},
}

BAND_NAME = {0: "미발생 (<1,000)", 1: "관심 (1,000~9,999)", 2: "경계 (≥10,000)"}
BAND_COLOR = {0: "#0D9488", 1: "#D97706", 2: "#DC2626"}

DEMO_PRESETS = {
    "직접 날짜 선택": None,
    "🔥 2025-09-01 | 추동(취수탑) 신규 경계 조기 포착 (B0 놓침)": "2025-09-01",
    "🔥 2025-09-08 | 문의 신규 경계 조기 포착 (B0 놓침)": "2025-09-08",
    "🔥 2023-08-28 | 추동 38,812 cells/mL 급등 포착": "2023-08-28",
    "⚡ 2024-07-29 | 장마 세척 직후 100배 폭발 리바운드 사례": "2024-07-29",
}


st.set_page_config(
    page_title="AQUA-I · 대청호 녹조 7일 선행예측",
    page_icon="💧",
    layout="wide",
)


def _resolve(primary: Path, fallback: Path) -> Path | None:
    if primary.exists():
        return primary
    if fallback.exists():
        return fallback
    return None


@st.cache_data
def load_data():
    oof_p = _resolve(APP_DATA / "oof_demo_2022_2025.csv", CACHE_8TB / "oof_predictions_2022_2025.csv")
    shap_p = _resolve(APP_DATA / "shap_demo_2022_2025.csv", CACHE_8TB / "oof_shap_high_2022_2025.csv")
    oof = pd.read_csv(oof_p, parse_dates=["issue_at", "target_sample_date"]) if oof_p else None
    shap_df = pd.read_csv(shap_p, parse_dates=["issue_at"]) if shap_p else None
    bench = pd.read_csv(TABLES / "model_benchmark.csv")
    dl_cmp = pd.read_csv(TABLES / "full_model_comparison_gbdt_vs_dl.csv") if (TABLES / "full_model_comparison_gbdt_vs_dl.csv").exists() else None
    reg_cmp = pd.read_csv(TABLES / "auxiliary_regression_benchmark.csv") if (TABLES / "auxiliary_regression_benchmark.csv").exists() else None
    shap_imp = pd.read_csv(TABLES / "shap_importance_by_site.csv")
    cases = pd.read_csv(TABLES / "new_onset_case_studies.csv")
    return oof, shap_df, bench, dl_cmp, reg_cmp, shap_imp, cases


def interp_pac_mg_l(geosmin_ng_l: float) -> float:
    """Kim & Choi (2015) Amsa Water Treatment Plant empirical PAC lookup (R^2=0.96, Han River reference)."""
    pts = [(0, 0.0), (10, 2.0), (50, 16.0), (100, 21.0), (300, 29.0)]
    if geosmin_ng_l <= 0:
        return 0.0
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        if geosmin_ng_l <= x1:
            return y0 + (y1 - y0) * (geosmin_ng_l - x0) / (x1 - x0)
    return 29.0


def main():
    oof, shap_df, bench, dl_cmp, reg_cmp, shap_imp, cases = load_data()

    st.markdown(
        """
        <div style="background:linear-gradient(125deg,#0F2942 0%,#0E4D64 60%,#0D9488 100%);
                    padding:18px 24px;border-radius:14px;color:white;margin-bottom:16px;">
          <h2 style="margin:0;color:white;">💧 AQUA-I · 대청호 유해남조류 7일 선행예측 & 정수 대응 시스템</h2>
          <p style="margin:6px 0 0 0;color:#E2E8F0;font-size:0.93rem;">
            2026 지속가능공학 미니프로젝트 경진대회 · Leak-Free Expanding CV + Top-15 취사선택(치명미탐 0건) + TreeSHAP + 물환경보전법 별표 3·4
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3 = st.tabs(
        [
            "① 7일 경보 예측 & 채수 가드레일",
            "② TreeSHAP 원인 분해 ('왜 위험한가')",
            "③ 법령·정수 대응 의사결정 시뮬레이터",
        ]
    )

    # ---------------- TAB 1: 7-Day Prediction & Guardrail ----------------
    with tab1:
        st.subheader("대청호 3개 공식 지점 주간 예측 스냅샷 (2022–2025 비누수 순차검증)")
        if oof is None:
            st.warning("데모 OOF 데이터가 없습니다. `python beomdo/src/run_all.py` 실행 후 이용하세요.")
            st.dataframe(cases, width="stretch")
        else:
            all_dates = sorted(oof["issue_at"].dt.strftime("%Y-%m-%d").unique(), reverse=True)
            c_pre, c_sel, c_mod, c_tau = st.columns([1.6, 1.0, 1.2, 0.9])
            preset_key = c_pre.selectbox("시연용 대표 사건 바로가기", list(DEMO_PRESETS.keys()), index=1)
            preset_date = DEMO_PRESETS[preset_key]
            default_idx = all_dates.index(preset_date) if preset_date in all_dates else 0
            sel_date = c_sel.selectbox("발행 기준 월요일", all_dates, index=default_idx)

            has_top15 = "prob_Top15_2" in oof.columns
            model_choice = c_mod.radio(
                "예측 엔진 선택",
                ["Top-15 취사선택 (치명미탐 0건)", "Core38 균형형 (최고 F1)"] if has_top15 else ["Core38 균형형"],
                horizontal=False,
            )
            use_top15 = has_top15 and model_choice.startswith("Top-15")
            default_tau = 0.14 if use_top15 else 0.18
            tau_hi = c_tau.slider("경계 임계값 τ", 0.10, 0.55, default_tau, 0.02)

            wk = oof[oof["issue_at"].dt.strftime("%Y-%m-%d") == sel_date].set_index("site_id")
            cols = st.columns(3)
            for col, site in zip(cols, SITES):
                meta = SITE_META[site]
                with col:
                    st.markdown(f"### {site} · {meta['role']}")
                    if site not in wk.index:
                        st.info("해당 주 채수 정답 미관측 (공백)")
                        continue
                    row = wk.loc[site]
                    p_hi = float(row["prob_Top15_2"] if use_top15 else row["prob_ENS_2"])
                    p_wp = float(row["prob_Top15_watch_plus"] if use_top15 else row["prob_ENS_watch_plus"])
                    pred_b = 2 if p_hi >= tau_hi else (1 if p_wp >= 0.42 else 0)
                    act_b = int(row["target_band"])
                    age = float(row["cells_age_days"]) if pd.notna(row["cells_age_days"]) else 99.0

                    st.markdown(
                        f"<span style='background:{BAND_COLOR[pred_b]};color:white;padding:4px 12px;"
                        f"border-radius:999px;font-weight:700;'>AQUA-I 예측: {BAND_NAME[pred_b]}</span>",
                        unsafe_allow_html=True,
                    )
                    st.metric("경계(≥1만) 예측 확률", f"{100*p_hi:.1f}%", delta=f"직전 채수 {int(row['cells_last']):,} cells/mL")
                    st.write(f"- **다음 주 실측**: `{int(row['target_cells']):,}` cells/mL (**{BAND_NAME[act_b]}**)")
                    st.write(f"- **기준선(B0 최근값 유지)**: {BAND_NAME[int(row['B0_Persistence'])]}")
                    wt_str = f"{row['water_temp_last']:.1f}°C" if pd.notna(row["water_temp_last"]) else "N/A"
                    at_str = f"{row['air_temp_7d']:.1f}°C" if pd.notna(row["air_temp_7d"]) else "N/A"
                    st.write(f"- **최근 수온 / 7일 기온**: {wt_str} / {at_str}")
                    if age > 14:
                        st.error(f"⚠️ 채수 공백 가드레일: 최종 채수 후 {int(age)}일 경과 (>14일) — 긴급 추가 채수 권고")
                    else:
                        st.success(f"✓ 데이터 신선도 정상 (최종 채수 후 {int(age)}일 경과)")

            mp4_file = MEDIA / "daecheong_10yr_timelapse.mp4"
            if mp4_file.exists():
                with st.expander("🎬 10년 대청호 녹조 시공간 확산 타임랩스 영상 보기 (2017–2026)", expanded=False):
                    st.video(str(mp4_file))

            st.divider()
            c_tbl1, c_tbl2 = st.columns([1.35, 1.0])
            with c_tbl1:
                st.markdown("#### 전체 모델 비교: 기준선 · 딥러닝(4주) · 트리 앙상블 (2022–2025)")
                if dl_cmp is not None:
                    b_show = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"][
                        ["family", "model", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AUROC"]
                    ]
                else:
                    b_show = bench[bench["split"] == "Rolling_2022_2025"][
                        ["model", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss"]
                    ]
                st.dataframe(b_show, width="stretch", hide_index=True)

            with c_tbl2:
                st.markdown("#### 보조 7일 회귀 성능 (`log(세포수)` · `Chl-a`)")
                if reg_cmp is not None:
                    r_show = reg_cmp[
                        reg_cmp["scope"].isin(["All_Sites_2022_2025", "Chudong_추동_2022_2025"])
                        & reg_cmp["model"].isin(["B0_Persistence", "AQUA_I_Ensemble"])
                    ][["target", "scope", "model", "RMSE", "R2", "Spearman_r"]]
                    st.dataframe(r_show, width="stretch", hide_index=True)

    # ---------------- TAB 2: TreeSHAP Explainability ----------------
    with tab2:
        st.subheader("TreeSHAP 실시간 예측 근거 분해 (경계 ≥10,000 cells/mL 클래스)")
        c1, c2 = st.columns([1.15, 1.0])
        with c1:
            st.markdown("#### 지점별 글로벌 핵심 요인 Top 10")
            top10 = shap_imp.head(10).iloc[::-1]
            fig = go.Figure()
            for s in SITES:
                fig.add_trace(
                    go.Bar(
                        y=top10["label_ko"],
                        x=top10[f"mean_abs_shap_{s}"],
                        orientation="h",
                        name=f"{s} ({SITE_META[s]['en']})",
                        marker_color=SITE_META[s]["color"],
                    )
                )
            fig.update_layout(barmode="group", height=440, template="plotly_white", xaxis_title="평균 |SHAP| 기여도", margin=dict(l=10, r=10, t=20, b=30))
            st.plotly_chart(fig, width="stretch")

        with c2:
            st.markdown("#### 개별 사건별 SHAP 워터폴 (왜 다음 주 경계를 경고했는가?)")
            if shap_df is not None:
                case_labels = [
                    f"{r['issue_at']} | {r['site_id']} ({int(r['cells_last']):,} → {int(r['target_cells']):,}) [P={r['M3_prob_high']:.2f}]"
                    for _, r in cases.iterrows()
                ]
                pick = st.selectbox("신규 고농도 진입 사건 선택", range(len(cases)), format_func=lambda i: case_labels[i])
                c_row = cases.iloc[pick]
                match = shap_df[
                    (shap_df["site_id"] == c_row["site_id"])
                    & (shap_df["issue_at"].dt.strftime("%Y-%m-%d") == str(c_row["issue_at"]))
                ]
                if len(match):
                    feat_cols = [f for f in shap_imp["feature"] if f in match.columns]
                    label_map = dict(zip(shap_imp["feature"], shap_imp["label_ko"]))
                    sv = match.iloc[0][feat_cols].astype(float)
                    top_sv = sv.reindex(sv.abs().sort_values(ascending=False).head(8).index).iloc[::-1]
                    fig_w = go.Figure(
                        go.Bar(
                            x=top_sv.values,
                            y=[label_map.get(k, k) for k in top_sv.index],
                            orientation="h",
                            marker_color=["#DC2626" if v > 0 else "#0284C7" for v in top_sv.values],
                        )
                    )
                    fig_w.add_vline(x=0, line_color="#334155")
                    fig_w.update_layout(
                        height=360, template="plotly_white",
                        xaxis_title="SHAP 기여도 (+ 빨강: 경계 확률 상승 / − 파랑: 억제)",
                        margin=dict(l=10, r=10, t=10, b=30),
                    )
                    st.plotly_chart(fig_w, width="stretch")
            else:
                st.dataframe(cases[["site_id", "issue_at", "cells_last", "target_cells", "M3_prob_high", "top3_shap_drivers"]], width="stretch")

        st.info(
            "💡 **상류→하류 전파 실측 근거**: 회남(상류) ≥10,000 도달 시 다음 주 추동(대전 취수탑)의 신규 고농도 진입 확률은 "
            "**24.0% (6/25)** 로 평시 **0.5% (1/198)** 대비 **×47.5배** 증가합니다. "
            "TreeSHAP에서도 `상류-자지점 농도차`의 중요도가 회남(0.018) → 문의(0.051) → 추동(0.059)으로 3.3배 상승합니다."
        )

    # ---------------- TAB 3: Legal Water Treatment Decision Guide ----------------
    with tab3:
        st.subheader("법령(물환경보전법 시행령 별표 3·4) & 문헌 기반 정수 대응 시뮬레이터")
        st.caption("※ 대전 취수량 기본값(49.4만 톤/일) 및 지오스민 기준(2025 추동 최대 209 ng/L)은 대청호 공식 실측이며, 분말활성탄(PAC) 주입률은 Kim & Choi (2015) 한강 암사정수장 실공정 조견표(R²=0.96) 기반 문헌 시나리오입니다.")

        s1, s2, s3, s4 = st.columns(4)
        p_in = s1.slider("AQUA-I 경계(≥1만) 확률 (%)", 0, 100, 54)
        age_in = s2.slider("최종 채수 경과일 (일)", 1, 30, 7)
        geo_in = s3.slider("원수 지오스민 시나리오 (ng/L)", 0, 300, 100, 10)
        flow_in = s4.slider("대전 계통 일 취수량 (만 톤/일)", 10.0, 70.0, 49.4, 0.5)

        if p_in >= 18:
            st.error("### 🚨 경계 단계 선제 대응 권고 (High Risk · τ ≥ 18%)")
            st.markdown(
                "- **법령 모니터링**: 주 2회 이상 시료 채취, 조류독소(Microcystin-LR) 및 냄새물질(Geosmin·2-MIB) 집중 감시 (시행령 별표 4)\n"
                "- **정수처리 강화**: 분말활성탄(PAC) 즉시 투입 및 오존/고도정수처리 강화 준비\n"
                "- **2025 대청호 실측 근거**: 원수 Microcystin-LR 14/75건 검출(최대 0.38 µg/L) 시에도 정수처리 후 **0/154건(100% 제거)** 달성"
            )
        elif p_in >= 10:
            st.warning("### ⚠️ 관심 단계 사전 점검 권고 (Watch Risk)")
            st.markdown(
                "- **법령 모니터링**: 주 1회 이상 시료 채취 유지, 상류 회남 지점 급등 여부 집중 관찰\n"
                "- **사전 준비**: 분말활성탄 재고 점검 및 투입 설비 가동 테스트"
            )
        else:
            st.success("### ✅ 정상 운영 유지 (Low Risk)")
            st.markdown("- 정기 수질 모니터링 및 표준 정수처리 공정 유지")

        if age_in > 14:
            st.error(f"⚠️ **채수 공백 가드레일 발동 (경과 {age_in}일 > 14일)**: 모델 자동 확정 대신 현장 긴급 채수를 우선 권고합니다.")

        pac_dose = interp_pac_mg_l(geo_in)
        pac_tons = pac_dose * flow_in * 10000 / 1e6
        m1, m2, m3 = st.columns(3)
        m1.metric("문헌 권장 PAC 주입률", f"{pac_dose:.1f} mg/L", help="Kim & Choi (2015) 암사정수장 조견표 보간")
        m2.metric("일 예상 PAC 소요량", f"{pac_tons:.2f} 톤/일", delta=f"취수량 {flow_in:.1f}만 톤/일 기준")
        m3.metric("파일럿 응집제 절감 참고치", "최대 -34.1% (문헌)", help="오창석 외 (2026) 파일럿 공정 기준 · 실운영 데이터 별도 보정 필요")


if __name__ == "__main__":
    main()
