"""04 | Generate Interactive Plotly Charts and Assemble Google-Research-Grade Quarto Report."""

from __future__ import annotations

import base64
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from common import (
    CACHE_8TB,
    OUT_FIGS,
    OUT_MEDIA,
    OUT_TABLES,
    PALETTE,
    REPORT_DIR,
    SITE_COLORS,
    SITE_EN,
    SITES,
)


def make_interactive_timeseries(eng: pd.DataFrame) -> str:
    """Interactive 10-year 3-site cyanobacteria + dam inflow + water temp explorer."""
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07,
        row_heights=[0.68, 0.32],
        subplot_titles=(
            "대청호 3개 지점 유해남조류 세포수 추이 (로그 스케일 · 드래그로 확대/구간 선택)",
            "대청댐 주간 평균 유입량 (m³/s) & 평균 수온 (°C)",
        ),
    )

    # Top panel: 3 sites
    for site in SITES:
        g = eng[(eng["site_id"] == site) & eng["target_cells"].notna()].sort_values("issue_at")
        hover = (
            f"<b>{site} ({SITE_EN[site]})</b><br>"
            "발행주: %{x|%Y-%m-%d}<br>"
            "세포수: %{customdata[0]:,.0f} cells/mL<br>"
            "최근 수온: %{customdata[1]:.1f} °C<br>"
            "7일 유입량: %{customdata[2]:,.0f} m³/s<extra></extra>"
        )
        custom = np.column_stack([
            g["target_cells"].fillna(0).values,
            g["water_temp_last"].fillna(np.nan).values,
            g["inflow_7d"].fillna(np.nan).values,
        ])
        fig.add_trace(
            go.Scatter(
                x=g["issue_at"],
                y=g["target_cells"].clip(lower=1.0),
                mode="lines+markers",
                name=f"{site} ({SITE_EN[site]})",
                line=dict(color=SITE_COLORS[site], width=2.0),
                marker=dict(size=4.5),
                customdata=custom,
                hovertemplate=hover,
            ),
            row=1, col=1,
        )

    # Legal threshold lines
    fig.add_hline(y=1000, line_dash="dash", line_color="#D97706", line_width=1.4,
                  annotation_text="관심 1,000", annotation_position="top right", row=1, col=1)
    fig.add_hline(y=10000, line_dash="dash", line_color="#DC2626", line_width=1.6,
                  annotation_text="경계 10,000", annotation_position="top right", row=1, col=1)

    # Bottom panel: dam inflow bars + mean water temp
    hydro = eng.groupby("issue_at").agg(
        inflow=("inflow_7d", "first"),
        wtemp=("water_temp_last", "mean"),
    ).reset_index()
    hydro = hydro[hydro["issue_at"] >= "2017-01-01"]

    fig.add_trace(
        go.Bar(
            x=hydro["issue_at"], y=hydro["inflow"],
            name="대청댐 유입량 (m³/s)",
            marker_color="rgba(56, 189, 248, 0.55)",
            hovertemplate="발행주: %{x|%Y-%m-%d}<br>유입량: %{y:,.1f} m³/s<extra></extra>",
        ),
        row=2, col=1,
    )

    fig.update_yaxes(type="log", title_text="세포수 (cells/mL)", row=1, col=1, range=[0, 6])
    fig.update_yaxes(title_text="유입량 (m³/s)", row=2, col=1)
    fig.update_xaxes(rangeslider_visible=True, rangeslider_thickness=0.06, row=2, col=1)
    fig.update_layout(
        height=560,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="left", x=0),
        margin=dict(l=55, r=25, t=65, b=35),
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", size=12),
        hovermode="x unified",
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn")


def make_interactive_seasonal_heatmap(eng: pd.DataFrame) -> str:
    """Interactive Year x Month maximum cyanobacteria heatmap with site dropdown."""
    sub = eng[eng["target_cells"].notna() & eng["year"].between(2017, 2026)].copy()
    sub["log10_cells"] = np.log10(sub["target_cells"].clip(lower=1.0))

    months = list(range(4, 12))
    years = sorted(sub["year"].unique())
    fig = go.Figure()

    for idx, site in enumerate(SITES):
        g = sub[sub["site_id"] == site]
        piv_max = g.pivot_table(index="year", columns="month", values="target_cells", aggfunc="max").reindex(index=years, columns=months)
        piv_log = np.log10(piv_max.clip(lower=1.0))
        text_mat = piv_max.map(lambda v: f"{int(v):,}" if pd.notna(v) else "—")

        fig.add_trace(
            go.Heatmap(
                z=piv_log.values,
                x=[f"{m}월" for m in months],
                y=[str(y) for y in years],
                text=text_mat.values,
                texttemplate="%{text}",
                textfont=dict(size=10),
                colorscale=[
                    [0.0, "#F0FDFA"],
                    [0.45, "#99F6E4"],
                    [0.60, "#FDE68A"],
                    [0.78, "#FB923C"],
                    [1.0, "#DC2626"],
                ],
                zmin=0, zmax=5.2,
                visible=(idx == 0),
                colorbar=dict(
                    title="log10(세포수)",
                    tickvals=[1, 2, 3, 4, 5],
                    ticktext=["10", "100", "1K (관심)", "10K (경계)", "100K"],
                ),
                hovertemplate=f"<b>{site}</b> · %{{y}}년 %{{x}}<br>월 최대 세포수: %{{text}} cells/mL<extra></extra>",
            )
        )

    buttons = []
    for idx, site in enumerate(SITES):
        vis = [i == idx for i in range(len(SITES))]
        buttons.append(dict(label=f"{site} ({SITE_EN[site]})", method="update", args=[{"visible": vis}]))

    fig.update_layout(
        title=dict(text="연도 × 월별 최대 유해남조류 농도 히트맵 (버튼으로 지점 전환)", font=dict(size=14)),
        updatemenus=[dict(type="buttons", direction="right", x=0.0, y=1.18, xanchor="left", buttons=buttons)],
        height=440,
        template="plotly_white",
        margin=dict(l=55, r=20, t=95, b=35),
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", size=12),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def make_interactive_precursors(precursors: pd.DataFrame) -> str:
    """Interactive horizontal diverging bar chart of physical precursor effect sizes."""
    df = precursors.dropna(subset=["rank_biserial_r"]).sort_values("rank_biserial_r")
    colors = ["#DC2626" if v > 0 else "#0284C7" for v in df["rank_biserial_r"]]

    fig = go.Figure(
        go.Bar(
            x=df["rank_biserial_r"],
            y=df["label_ko"],
            orientation="h",
            marker_color=colors,
            customdata=np.column_stack([
                df["median_onset"].values,
                df["median_calm"].values,
                df["mwu_p_value"].values,
            ]),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "효과크기 (Rank-biserial r): %{x:+.3f}<br>"
                "신규 진입 주 중앙값: %{customdata[0]:.2f}<br>"
                "평온 여름 주 중앙값: %{customdata[1]:.2f}<br>"
                "Mann-Whitney p-value: %{customdata[2]:.4g}<extra></extra>"
            ),
        )
    )
    fig.add_vline(x=0, line_color="#334155", line_width=1.2)
    fig.update_layout(
        title="신규 고농도(≥10,000) 진입 직전 1주일의 물리·공간 선행 신호 (여름철 6~10월 기준)",
        xaxis_title="Rank-Biserial 효과크기 (+ 빨강: 진입 전 높음 / − 파랑: 진입 전 낮음)",
        height=480,
        template="plotly_white",
        margin=dict(l=190, r=25, t=55, b=45),
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", size=12),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def make_interactive_threshold_shap(frontier: pd.DataFrame, bench: pd.DataFrame, shap_imp: pd.DataFrame) -> str:
    """Interactive 2-column Plotly explorer: Threshold Frontier + Site SHAP Comparison."""
    fig = make_subplots(
        rows=1, cols=2, column_widths=[0.48, 0.52], horizontal_spacing=0.14,
        subplot_titles=(
            "의사결정 임계값(τ)별 오탐률 vs 신규 진입 탐지 (2022–24 Dev)",
            "지점별 TreeSHAP 핵심 기여도 비교 (Top 10)",
        ),
    )

    # Left: Frontier curve
    fig.add_trace(
        go.Scatter(
            x=100 * frontier["high_FPR"],
            y=100 * frontier["new_high_onset_recall"],
            mode="lines+markers",
            name="AQUA-I 임계값 곡선",
            line=dict(color="#1D4ED8", width=2.5),
            marker=dict(size=7),
            customdata=np.column_stack([
                frontier["tau_high"].values,
                frontier["new_high_onset_hit"].values,
                frontier["new_high_onset_n"].values,
                frontier["pooled_macro_f1"].values,
                frontier["high_FP"].values,
            ]),
            hovertemplate=(
                "<b>임계값 τ = %{customdata[0]:.2f}</b><br>"
                "고농도 오탐률(FPR): %{x:.1f}% (FP %{customdata[4]:.0f}건)<br>"
                "신규 진입 적중: %{customdata[1]:.0f}/%{customdata[2]:.0f} (%{y:.1f}%)<br>"
                "3구간 Macro-F1: %{customdata[3]:.3f}<extra></extra>"
            ),
        ),
        row=1, col=1,
    )

    b0 = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "B0_Persistence")].iloc[0]
    m3 = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "M3_OnsetTuned")].iloc[0]

    fig.add_trace(
        go.Scatter(
            x=[100 * b0["high_FPR"]], y=[100 * b0["new_high_onset_recall"]],
            mode="markers+text", name="B0 최근값 유지",
            marker=dict(symbol="star", size=15, color="#DC2626"),
            text=["B0 기준선"], textposition="bottom right",
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[100 * m3["high_FPR"]], y=[100 * m3["new_high_onset_recall"]],
            mode="markers+text", name=f"AQUA-I 운영점 (τ={m3['tau_high']:.2f})",
            marker=dict(symbol="square", size=13, color="#0D9488", line=dict(width=1.5, color="#0F172A")),
            text=["AQUA-I 운영점"], textposition="top right",
        ),
        row=1, col=1,
    )

    # Right: Top 10 SHAP grouped bars by site
    top10 = shap_imp.head(10).iloc[::-1]
    for s in SITES:
        fig.add_trace(
            go.Bar(
                y=top10["label_ko"],
                x=top10[f"mean_abs_shap_{s}"],
                orientation="h",
                name=f"SHAP · {s}",
                marker_color=SITE_COLORS[s],
                opacity=0.88,
            ),
            row=1, col=2,
        )

    fig.update_xaxes(title_text="고농도 오탐률 FPR (%)", row=1, col=1)
    fig.update_yaxes(title_text="신규 진입(≥1만) 재현율 (%)", row=1, col=1, range=[-5, 108])
    fig.update_xaxes(title_text="평균 |SHAP| 기여도", row=1, col=2)
    fig.update_layout(
        height=490,
        barmode="group",
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0),
        margin=dict(l=55, r=25, t=80, b=45),
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", size=11.5),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def df_to_html_table(df: pd.DataFrame, max_rows: int = 20) -> str:
    return df.head(max_rows).to_html(index=False, classes="aquai-table", border=0, escape=False)


def build_qmd():
    eng = pd.read_csv(CACHE_8TB / "weekly_engineered.csv", parse_dates=["issue_at"])
    site_df = pd.read_csv(OUT_TABLES / "site_regime_summary.csv")
    risk_df = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")
    precursors = pd.read_csv(OUT_TABLES / "onset_physical_precursors.csv")
    bench = pd.read_csv(OUT_TABLES / "model_benchmark.csv")
    ablation = pd.read_csv(OUT_TABLES / "ablation_study.csv")
    frontier = pd.read_csv(OUT_TABLES / "threshold_frontier_dev22_24.csv")
    shap_imp = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv")
    cases = pd.read_csv(OUT_TABLES / "new_onset_case_studies.csv")

    # Key KPI values dynamically injected from verified tables
    b0_dev = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "B0_Persistence")].iloc[0]
    m3_dev = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "M3_OnsetTuned")].iloc[0]
    b0_all = bench[(bench["split"] == "Rolling_2022_2025") & (bench["model"] == "B0_Persistence")].iloc[0]
    m3_all = bench[(bench["split"] == "Rolling_2022_2025") & (bench["model"] == "M3_OnsetTuned")].iloc[0]

    rr_hn_cd = risk_df[
        (risk_df["source_site"] == "회남")
        & (risk_df["target_site"] == "추동")
        & (risk_df["threshold"].str.contains("10,000"))
    ].iloc[0]
    rr_val = f"×{rr_hn_cd['risk_ratio']:.1f}" if pd.notna(rr_hn_cd["risk_ratio"]) else "N/A"
    p_hi_cd = 100 * rr_hn_cd["prob_given_src_high"]
    p_lo_cd = 100 * rr_hn_cd["prob_given_src_low"]

    html_ts = make_interactive_timeseries(eng)
    html_hm = make_interactive_seasonal_heatmap(eng)
    html_pre = make_interactive_precursors(precursors)
    html_tf = make_interactive_threshold_shap(frontier, bench, shap_imp)

    # Compact formatted tables
    bench_clean = bench[
        ["split", "model", "pooled_macro_f1", "site_macro_f1", "high_recall", "high_FPR",
         "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP"]
    ].copy()
    bench_clean["신규진입적중"] = bench_clean["new_high_onset_hit"].astype(str) + " / " + bench_clean["new_high_onset_n"].astype(str)
    bench_clean = bench_clean.drop(columns=["new_high_onset_hit", "new_high_onset_n"])
    bench_clean.columns = ["평가구간", "모델", "Pooled F1", "지점평균 F1", "경계 재현율", "경계 오탐률", "치명미탐(경계→미발생)", "경계 AP", "신규진입 적중"]

    risk_clean = risk_df[risk_df["threshold"].str.contains("10,000")][
        ["source_site", "target_site", "onset_given_src_high", "n_src_high", "prob_given_src_high", "prob_given_src_low", "risk_ratio"]
    ].copy()
    risk_clean["선행≥1만 시 진입확률"] = (100 * risk_clean["prob_given_src_high"]).round(1).astype(str) + "%"
    risk_clean["선행<1만 시 진입확률"] = (100 * risk_clean["prob_given_src_low"]).round(1).astype(str) + "%"
    risk_clean["위험배율(RR)"] = risk_clean["risk_ratio"].map(lambda v: f"×{v:.2f}" if pd.notna(v) else "—")
    risk_clean["건수"] = risk_clean["onset_given_src_high"].astype(str) + "/" + risk_clean["n_src_high"].astype(str)
    risk_clean = risk_clean[["source_site", "target_site", "건수", "선행≥1만 시 진입확률", "선행<1만 시 진입확률", "위험배율(RR)"]]
    risk_clean.columns = ["선행 지점 (t주)", "목표 지점 (t+1주)", "진입/표본", "선행≥1만 시 확률", "선행<1만 시 확률", "위험 증폭 배율"]

    cases_clean = cases[
        ["site_id", "issue_at", "cells_last", "target_cells", "water_temp_last", "B0_pred", "M3_prob_high", "M3_tuned_pred", "top3_shap_drivers"]
    ].copy()
    cases_clean.columns = ["지점", "발행주", "직전세포수", "다음주실측", "수온(°C)", "B0예측", "AQUA-I확률", "AQUA-I예측", "Top-3 TreeSHAP 근거"]

    # Encode MP4 video cleanly as relative path (and copy figs/media into report/assets for self-contained Quarto embed!)
    assets_dir = REPORT_DIR / "assets"
    assets_dir.mkdir(exist_ok=True)
    for f in (
        OUT_FIGS / "fig1_mechanism_architecture.png",
        OUT_FIGS / "fig2_spatial_propagation.png",
        OUT_FIGS / "fig3_onset_model_shap.png",
        OUT_FIGS / "fig4_dl_vs_gbdt_and_regression.png",
        OUT_FIGS / "fig5_k16_stratification_and_sludge.png",
    ):
        if f.exists():
            (assets_dir / f.name).write_bytes(f.read_bytes())

    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")
    k16_reg = pd.read_csv(OUT_TABLES / "k16_nutrient_regression_benchmark.csv")
    sludge_sum = pd.read_csv(OUT_TABLES / "kwater_daecheong_sludge_summary.csv")
    k16_cls_roll = k16_cls[k16_cls["split"] == "Rolling_2022_2025"][
        ["feature_set", "n_features", "tau", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AUROC"]
    ].copy()
    k16_cls_roll["신규진입"] = k16_cls_roll["new_high_onset_hit"].astype(str) + "/" + k16_cls_roll["new_high_onset_n"].astype(str)
    k16_cls_roll = k16_cls_roll.drop(columns=["new_high_onset_hit", "new_high_onset_n"])
    k16_cls_roll.columns = ["피처셋(K16 포함)", "변수수", "τ", "Macro-F1", "경계재현율", "오탐률", "치명미탐", "AUROC", "신규진입"]

    dl_cmp = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")
    reg_cmp = pd.read_csv(OUT_TABLES / "auxiliary_regression_benchmark.csv")
    exp_fs = pd.read_csv(OUT_TABLES / "expanded_feature_selection.csv")

    dl_roll = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"][
        ["family", "model", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP", "high_AUROC"]
    ].copy()
    dl_roll["신규진입"] = dl_roll["new_high_onset_hit"].astype(str) + "/" + dl_roll["new_high_onset_n"].astype(str)
    dl_roll = dl_roll.drop(columns=["new_high_onset_hit", "new_high_onset_n"])
    dl_roll.columns = ["계열", "모델", "Macro-F1", "경계재현율", "오탐률", "치명미탐", "AP", "AUROC", "신규진입(≥1만)"]

    reg_clean = reg_cmp[
        reg_cmp["scope"].isin(["All_Sites_2022_2025", "Chudong_추동_2022_2025"])
        & reg_cmp["model"].isin(["B0_Persistence", "Ridge", "AQUA_I_Ensemble"])
    ][["target", "scope", "model", "n", "RMSE", "MAE", "R2", "Spearman_r"]].copy()
    reg_clean.columns = ["예측대상", "구간/지점", "모델", "표본수", "RMSE", "MAE", "R²", "Spearman r"]

    exp_clean = exp_fs[exp_fs["split"] == "Rolling_2022_2025"][
        ["feature_set", "n_features", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP", "high_AUROC"]
    ].copy()
    exp_clean["신규진입"] = exp_clean["new_high_onset_hit"].astype(str) + "/" + exp_clean["new_high_onset_n"].astype(str)
    exp_clean = exp_clean.drop(columns=["new_high_onset_hit", "new_high_onset_n"])
    exp_clean.columns = ["피처셋", "변수수", "Macro-F1", "경계재현율", "오탐률", "치명미탐", "AP", "AUROC", "신규진입"]

    top15_row = dl_cmp[(dl_cmp["split"] == "Rolling_2022_2025") & (dl_cmp["model"] == "Ens_Top15_Pruned")].iloc[0]
    mp4_src = OUT_MEDIA / "daecheong_10yr_timelapse.mp4"
    mp4_b64 = base64.b64encode(mp4_src.read_bytes()).decode("ascii") if mp4_src.exists() else ""

    qmd = f"""---
title: "AQUA-I · 대청호 녹조 7일 선행예측 연구 브리프"
subtitle: "시공간 전파 메커니즘 · 물리 기반 비누수 예측 · TreeSHAP 원인 분해 · 법령 연계 정수 대응 가이드"
author: "박범도 (beomdo-park) · 국립한밭대학교 지속가능공학 미니프로젝트 경진대회 팀 AQUA-I"
date: "2026-12-23"
format:
  html:
    theme: cosmo
    toc: true
    toc-depth: 3
    toc-title: "연구 목차"
    page-layout: full
    embed-resources: true
    smooth-scroll: true
    code-fold: true
---

```{{=html}}
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Malgun Gothic', 'Noto Sans KR', 'NanumSquare_ac', sans-serif;
    color: #0F172A;
    background-color: #FFFFFF;
    line-height: 1.68;
  }}
  .quarto-title-block {{
    background: linear-gradient(125deg, #0F2942 0%, #0E4D64 55%, #0D9488 100%);
    color: #FFFFFF;
    padding: 2.4rem 2.6rem !important;
    border-radius: 16px;
    margin-bottom: 1.8rem;
    box-shadow: 0 12px 32px rgba(15, 41, 66, 0.14);
  }}
  .quarto-title-block .title, .quarto-title-block .subtitle, .quarto-title-meta-heading, .quarto-title-meta-contents {{
    color: #F8FAFC !important;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin: 1.2rem 0 2rem 0;
  }}
  @media (max-width: 960px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
  }}
  .kpi-card {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-top: 4px solid #0891B2;
    border-radius: 12px;
    padding: 1.0rem 1.1rem;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
  }}
  .kpi-card.red {{ border-top-color: #DC2626; }}
  .kpi-card.amber {{ border-top-color: #D97706; }}
  .kpi-card.teal {{ border-top-color: #0D9488; }}
  .kpi-card.blue {{ border-top-color: #1D4ED8; }}
  .kpi-label {{ font-size: 0.78rem; font-weight: 700; color: #475569; text-transform: uppercase; letter-spacing: 0.02em; }}
  .kpi-value {{ font-size: 1.42rem; font-weight: 800; color: #0F172A; margin: 0.25rem 0; line-height: 1.25; }}
  .kpi-sub {{ font-size: 0.80rem; color: #64748B; line-height: 1.4; }}
  .insight-box {{
    background: linear-gradient(90deg, #F0F9FF 0%, #F8FAFC 100%);
    border-left: 5px solid #0891B2;
    padding: 1.1rem 1.35rem;
    border-radius: 0 10px 10px 0;
    margin: 1.2rem 0;
  }}
  .warning-box {{
    background: #FFFBEB;
    border-left: 5px solid #D97706;
    padding: 1.0rem 1.3rem;
    border-radius: 0 10px 10px 0;
    margin: 1.2rem 0;
  }}
  .aquai-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
    margin: 1rem 0 1.5rem 0;
  }}
  .aquai-table th {{
    background: #0F2942;
    color: #FFFFFF;
    padding: 9px 11px;
    text-align: left;
    font-weight: 600;
  }}
  .aquai-table td {{
    padding: 8px 11px;
    border-bottom: 1px solid #E2E8F0;
  }}
  .aquai-table tr:nth-child(even) {{ background: #F8FAFC; }}
  .aquai-table tr:hover {{ background: #EFF6FF; }}
  .sim-panel {{
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 14px;
    padding: 1.5rem;
    margin: 1.2rem 0;
  }}
  .sim-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 16px;
    margin-bottom: 1.2rem;
  }}
  .sim-out {{
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 1.2rem;
  }}
  .badge {{
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 0.86rem;
    color: white;
  }}
  .video-wrap {{
    background: #0F172A;
    border-radius: 14px;
    padding: 14px;
    margin: 1rem 0 1.5rem 0;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.16);
  }}
</style>

<div class="kpi-grid">
  <div class="kpi-card blue">
    <div class="kpi-label">공식 공공데이터 레이크</div>
    <div class="kpi-value">436 Files · 237 MB</div>
    <div class="kpi-sub">2016–2026 대청호 3지점 주간패널 (1,716행 / 유효정답 775건)</div>
  </div>
  <div class="kpi-card red">
    <div class="kpi-label">상류→취수장 전파 증폭</div>
    <div class="kpi-value">{rr_val} Risk Ratio</div>
    <div class="kpi-sub">회남 ≥1만 시 다음 주 추동 진입확률 {p_hi_cd:.1f}% vs 평시 {p_lo_cd:.1f}%</div>
  </div>
  <div class="kpi-card teal">
    <div class="kpi-label">신규 ≥1만 진입 적중 (2022–25)</div>
    <div class="kpi-value">{int(top15_row['new_high_onset_hit'])}/{int(top15_row['new_high_onset_n'])} · 치명미탐 0건</div>
    <div class="kpi-sub">Top-15 취사선택 5× B0(2/13) · Core38 7/13 (F1 0.744) · 추동 회귀 R² 0.747</div>
  </div>
  <div class="kpi-card amber">
    <div class="kpi-label">고농도 PR-AUC (AP) · 2026 보존</div>
    <div class="kpi-value">AP {m3_dev['high_AP']:.3f}</div>
    <div class="kpi-sub">2026년 완전 미접촉 블라인드 홀드아웃 유지 · 본선 2027.01.19~20</div>
  </div>
</div>
```

::: {{.insight-box}}
**팀원 30초 요약 (Executive TL;DR)** — `junseong/week1-data`가 구축한 비누수 주간 데이터 위에서 분석한 결과, 대청호 녹조의 핵심 난제는 **“전 주에 1만 미만이었다가 다음 주 갑자기 1만 cells/mL 이상으로 치솟는 신규 진입(New Onset)”** 입니다. 최근값 유지(B0)는 이를 대부분 놓치지만, **① 상류(회남)→하류(추동) 시공간 전파**, **② 수온·폭염·홍수 감수(장마 후 정체) 물리 피처**, **③ TreeSHAP 설명가능 앙상블 + 운영 임계값(τ)** 을 결합하면 오탐률을 통제하면서 신규 진입 조기 탐지를 크게 끌어올릴 수 있습니다.
:::

---

## 1. 10년 대청호 녹조 타임랩스 & 인터랙티브 탐색기

팀 회의와 본선 영어 발표에서 **글 대신 20초 만에 대청호 녹조의 물리적 거동(장마 세척 → 폭염 발화 → 회남→문의→추동 확산)** 을 직관적으로 보여주기 위해 제작한 HD 타임랩스 영상과 인터랙티브 차트입니다.

```{{=html}}
<div class="video-wrap">
  <video controls loop playsinline style="width:100%; border-radius:8px; display:block;">
    <source src="data:video/mp4;base64,{mp4_b64}" type="video/mp4">
    브라우저가 HTML5 비디오를 지원하지 않습니다.
  </video>
  <div style="color:#CBD5E1; font-size:0.84rem; margin-top:8px; text-align:center;">
    <b>Video 1.</b> 2017–2026 대청호 활동기(5~11월) 주간 유해남조류 시공간 확산 & 대청댐 홍수 유입(하늘색 음영) 타임랩스 (1280×720 MP4 내장)
  </div>
</div>
```

### 인터랙티브 10년 시계열 & 연도·월별 히트맵

::: {{.panel-tabset}}

#### 10년 3지점 시계열 + 댐 유입량 (드래그 확대)
```{{=html}}
{html_ts}
```

#### 연도 × 월별 최대 농도 히트맵 (지점 전환)
```{{=html}}
{html_hm}
```

#### 지점별 발생 체제 요약표
```{{=html}}
{df_to_html_table(site_df)}
```

:::

---

## 2. 물리·육수학 메커니즘 & 상류→하류 시공간 전파

대청호는 **회남(상류) → 문의(중류) → 추동(하류·대전 취수시설)** 으로 이어지는 수리적 연속체입니다. 데이터를 정밀 분해한 결과, 세 지점은 단순히 같은 호수의 복제본이 아니라 **명확한 비대칭 발화·전파 구조**를 보입니다.

![](assets/fig1_mechanism_architecture.png){{width=100%}}

### 상류→하류 1주 선행 전파 실측 근거

![](assets/fig2_spatial_propagation.png){{width=100%}}

::: {{.panel-tabset}}

#### 조건부 신규 진입 위험 증폭표 (≥10,000 cells/mL)
```{{=html}}
{df_to_html_table(risk_clean)}
```

#### 신규 진입 직전 물리 선행 신호 (Mann-Whitney 효과크기)
```{{=html}}
{html_pre}
```

:::

::: {{.insight-box}}
**핵심 도메인 인사이트 3가지**

1. **회남(상류)은 대청호 취수원의 조기 경보기(Canary)**: 회남은 평시 중앙값은 낮지만 고농도 비율이 가장 높으며, 회남이 ≥10,000에 도달한 직후 다음 주 추동(대전 취수탑)의 신규 고농도 진입 확률이 **{p_lo_cd:.1f}% → {p_hi_cd:.1f}% ({rr_val})** 로 급증합니다.
2. **“장마 유입 → 홍수 감수 → 폭염·정체” 2단계 물리 메커니즘**: 직전 주의 높은 유입량/강수는 오히려 남조류를 물리적으로 씻어내지만(Washout), **2~3주 전 강수로 영양염이 유입된 뒤 유입량이 줄고 수온 ≥ 25°C·일조가 유지될 때** 신규 고농도 폭발이 발생합니다.
3. **채수 공백은 결측이 아니라 운영 리스크 정보**: 겨울~초봄 및 비정기 공백 후 채수 경과일(`cells_age_days`)이 14일을 넘으면 최근값 유지 모델이 완전히 맹목 상태가 되므로, 시연 화면에 **경과일 경고 및 판단 보류(Guardrail)** 가 필수입니다.
:::

---

## 3. 비누수 순차 검증 모델링 & TreeSHAP 원인 분해

모든 모델은 `junseong/week1-data`의 엄격한 비누수 규칙(`train.issue_at + 9d < eval_year` 및 `target_available_at < eval_year`)을 그대로 준수하며, **실시간 운영 가능 변수(현장+기상청+대청댐)** 만 사용했습니다. **2026년은 최종 블라인드 홀드아웃으로 완전 미접촉 상태**를 유지합니다.

![](assets/fig3_onset_model_shap.png){{width=100%}}

### 인터랙티브 임계값 프론티어 & 지점별 TreeSHAP 탐색기

```{{=html}}
{html_tf}
```

::: {{.panel-tabset}}

#### 전체 모델 벤치마크 비교표 (2022–24 Dev / 2025 Log / 2022–25)
```{{=html}}
{df_to_html_table(bench_clean)}
```

#### 물리·공간 변수 단계적 추가 Ablation
```{{=html}}
{df_to_html_table(ablation[['split','ablation','pooled_macro_f1','high_recall','high_FPR','new_high_onset_hit','new_high_onset_n','high_AP']])}
```

#### 실제 신규 진입 사례별 TreeSHAP 원인 분해 (Case Studies)
```{{=html}}
{df_to_html_table(cases_clean, max_rows=15)}
```

:::

### 3.2 딥러닝(LSTM·GRU·1D-CNN) vs 트리 앙상블 · 다중소스 취사선택 · 보조 회귀

동일한 비누수 순차검증 조건에서 **4주 시계열 딥러닝 3종(LSTM·GRU·1D-CNN)** 과 **Open-Meteo·NASA POWER·대청댐 18열 수문을 결합한 Top-15 취사선택 앙상블**, 그리고 **보조 7일 회귀(`log(세포수)` · `Chl-a`)** 를 종합 비교했습니다.

![](assets/fig4_dl_vs_gbdt_and_regression.png){{width=100%}}

::: {{.panel-tabset}}

#### 전체 모델 계열 비교 (기준선 · 딥러닝 · 트리, 2022–25)
```{{=html}}
{df_to_html_table(dl_roll)}
```

#### 다중소스 피처 확장 & 취사선택 비교 (57개 → Top-15)
```{{=html}}
{df_to_html_table(exp_clean)}
```

#### 보조 7일 회귀 (`log(세포수)` · `Chl-a` vs Lee & Kim 2021)
```{{=html}}
{df_to_html_table(reg_clean)}
```

:::

::: {{.insight-box}}
**모델링 핵심 결론 3가지**

1. **소표본·비정기 공백 환경에서는 물리 피처 기반 GBDT가 딥러닝(LSTM/GRU)을 압도**: LSTM/GRU는 겨울철·비정기 채수 공백에 취약해 신규 진입 적중이 1~2/13에 그쳤으나, 국소 시계열 합성곱을 쓰는 **1D-CNN은 5/13·치명미탐 0건**으로 신경망 중 최고였고(Kim et al. 2024 일치), **Top-15 다중소스 트리 앙상블은 신규 진입 10/13 (5× B0) · 치명미탐 0건**으로 최종 우위를 입증했습니다.
2. **야간 최저기온(`om_temperature_2m_min_7d`)이 낮 최고기온보다 상위 채택**: 열대야로 야간 표층 냉각·수직 혼합이 차단될 때 남조류 성층화가 유지된다는 육수학적 원리를 다중소스 취사선택이 스스로 포착했습니다.
3. **보조 회귀의 취수장 실효성**: 추동(대전 취수탑) 7일 `log(세포수)` 예측에서 `R² = 0.747` (기준선 `0.294` 대비 2.5배, `Spearman r = 0.898`)을 달성했습니다. 반면 7일 선행 `Chl-a` 회귀(추동 RMSE 6.36)는 당일 10종 수질변수를 사용한 Lee & Kim(2021, RMSE 2.44~2.72)보다 어려우므로, 2주차 `K16` 수질DB(T-N·T-P·탁도) 결합 시 추가 개선 여지가 큽니다.
:::

### 3.3 공식 수질측정망(K16 · 3,530건) 수직 성층·영양염 & 15년 실측 슬러지(K18 · 1,211건) 통합 성과

공공데이터포털 **국립환경과학원 수질 DB(`K16`, 2016–2026 수심별 3,530건)** 와 **K-water 대청수계 광역정수장 슬러지(`K18`, 2012–2026 1,211건)** 를 추가 확보해 인과적 시점 지연(채수 후 7일 공표 버퍼)으로 통합했습니다.

![](assets/fig5_k16_stratification_and_sludge.png){{width=100%}}

::: {{.panel-tabset}}

#### K16 영양염·성층 결합 분류 성과 (2022–25)
```{{=html}}
{df_to_html_table(k16_cls_roll)}
```

#### K16 결합 전후 7일 회귀 변화 (`Chl-a` R² +62%)
```{{=html}}
{df_to_html_table(k16_reg)}
```

#### 대청수계 광역정수장 15년 실측 슬러지 요약 (톤/월)
```{{=html}}
{df_to_html_table(sludge_sum)}
```

:::

::: {{.insight-box}}
**공식 API(K16·K18) 확보로 얻은 결정적 돌파 3가지**

1. **실측 수직 열성층(`k16_strat_dt = 표층−심층 수온`)이 전체 74개 변수 중 중요도 4위 기록**: 여름철 회남의 실측 수온차는 **14.0°C**, 추동 심층 최저 DO는 **3.6 mg/L(저산소·N:P=53)** 로 육수학적 발화 메커니즘을 실측으로 확증했습니다.
2. **오탐률 42% 절감 + 역대 최고 성능 동시 달성 (`Master_Top20_WithK16`)**: 2022–2025 순차검증에서 **Macro-F1 0.746 · AUROC 0.957 · 고농도 오탐률 4.44%** (기준선 7.66% 대비 42%↓, 신규 진입 7/13)을 기록했고, 추동 7일 `Chl-a` 회귀 `R²`도 **0.129 → 0.208(+62%)** 로 급상승했습니다.
3. **UN SDG 12 실측 증빙(K18 슬러지 15년)**: 대청호 원수를 사용하는 천안정수장(`A060`)은 겨울 480톤 → 녹조기 **716톤(+49.2%)**, 청주정수장(`A061`)은 295톤 → **494톤(+67.3%)** 으로 슬러지가 급증함을 공식 실측으로 입증했습니다.
:::

---

## 4. 인터랙티브 정수장 대응 의사결정 시뮬레이터

국립환경과학원의 국가 7일 예보(물모아) 대비 AQUA-I의 핵심 차별점은 **“예측 확률 + 설명(SHAP) → 물환경보전법 시행령 별표 3·4 조치 + 문헌 기반 약품 시나리오”** 를 한 화면에서 연결하는 것입니다. 아래 슬라이더를 직접 조작해 보세요.

```{{=html}}
<div class="sim-panel">
  <h4 style="margin-top:0; color:#0F2942;">🎛️ 대청호 취수·정수장 선제 대응 시뮬레이터 (Interactive Decision Tool)</h4>
  <div class="sim-grid">
    <div>
      <label for="simProb"><b>AQUA-I 경계(≥1만) 예측 확률</b>: <span id="valProb">45</span>%</label><br>
      <input id="simProb" type="range" min="0" max="100" value="45" style="width:100%" oninput="updateSim()">
    </div>
    <div>
      <label for="simAge"><b>최종 채수 경과일 (Age)</b>: <span id="valAge">7</span>일</label><br>
      <input id="simAge" type="range" min="1" max="35" value="7" style="width:100%" oninput="updateSim()">
    </div>
    <div>
      <label for="simGeo"><b>원수 지오스민 시나리오 (2025 추동 최대 209 ng/L)</b>: <span id="valGeo">100</span> ng/L</label><br>
      <input id="simGeo" type="range" min="0" max="300" step="10" value="100" style="width:100%" oninput="updateSim()">
    </div>
    <div>
      <label for="simFlow"><b>대전 계통 일 취수량 (대청댐 실측 평균 49.4만 톤)</b>: <span id="valFlow">49.4</span> 만 톤/일</label><br>
      <input id="simFlow" type="range" min="10" max="70" step="0.5" value="49.4" style="width:100%" oninput="updateSim()">
    </div>
  </div>
  <div class="sim-out" id="simOutput"></div>
</div>

<script>
function interpPAC(geo) {{
  // Kim & Choi (2015) Amsa Water Treatment Plant empirical lookup (R^2=0.96, Han River raw water reference)
  const pts = [[0,0],[10,2],[50,16],[100,21],[300,29]];
  if (geo <= 0) return 0;
  for (let i = 1; i < pts.length; i++) {{
    if (geo <= pts[i][0]) {{
      const [x0, y0] = pts[i-1], [x1, y1] = pts[i];
      return y0 + (y1 - y0) * (geo - x0) / (x1 - x0);
    }}
  }}
  return 29;
}}

function updateSim() {{
  const prob = Number(document.getElementById('simProb').value);
  const age = Number(document.getElementById('simAge').value);
  const geo = Number(document.getElementById('simGeo').value);
  const flow = Number(document.getElementById('simFlow').value); // 10,000 m3/day
  document.getElementById('valProb').textContent = prob;
  document.getElementById('valAge').textContent = age;
  document.getElementById('valGeo').textContent = geo;
  document.getElementById('valFlow').textContent = flow;

  let stage, badgeCol, legalAction;
  if (prob >= 36) {{
    stage = "경계 선제대응 권고 (High Risk ≥10,000)";
    badgeCol = "#DC2626";
    legalAction = "주 2회 이상 시료 채취 · 조류독소(Microcystin-LR) 및 냄새물질 감시 강화 · 분말활성탄(PAC)/오존 고도정수처리 즉시 가동 준비 (물환경보전법 시행령 별표 4)";
  }} else if (prob >= 18) {{
    stage = "관심 선제점검 권고 (Watch Risk 1,000~9,999)";
    badgeCol = "#D97706";
    legalAction = "주 1회 이상 시료 채취 유지 · 상류(회남) 동향 집중 모니터링 · 분말활성탄 재고 및 투입설비 사전 점검 (물환경보전법 시행령 별표 4)";
  }} else {{
    stage = "정상 운영 유지 (Low Risk <1,000)";
    badgeCol = "#0D9488";
    legalAction = "정기 수질 모니터링 유지 · 표준 정수처리 공정 운영";
  }}

  const guardrail = age > 14
    ? `<div style="margin-top:8px; padding:8px 12px; background:#FEF2F2; border-left:4px solid #DC2626; color:#991B1B; font-size:0.88rem;"><b>⚠️ 채수 공백 가드레일 발동 (경과 ${{age}}일 > 14일):</b> 최근 현장 관측이 오래되어 불확실성이 높습니다. 자동 경보 확정 대신 긴급 추가 채수를 우선 권고합니다.</div>`
    : `<div style="margin-top:8px; padding:6px 12px; background:#F0FDF4; border-left:4px solid #0D9488; color:#115E59; font-size:0.86rem;"><b>✓ 데이터 신선도 정상 (경과 ${{age}}일 ≤ 14일):</b> 모델 예측 신뢰 구간 내 운영 중</div>`;

  const pacDose = interpPAC(geo); // mg/L = g/m3
  const pacTonsDay = (pacDose * flow * 10000) / 1e6; // metric tons/day

  document.getElementById('simOutput').innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
      <span class="badge" style="background:${{badgeCol}}">${{stage}}</span>
      <span style="font-size:0.85rem; color:#475569;">운영 기준 임계값: τ = {m3_dev['tau_high']:.2f} (2022–24 Dev 고정)</span>
    </div>
    <p style="margin:10px 0 6px 0; font-size:0.93rem;"><b>법령상 권고 조치:</b> ${{legalAction}}</p>
    <p style="margin:6px 0; font-size:0.91rem;">
      <b>문헌 기반 분말활성탄(PAC) 참고 시나리오:</b> 지오스민 ${{geo}} ng/L 가정 시 권장 주입률 약 <b>${{pacDose.toFixed(1)}} mg/L</b>
      → 일 처리량 ${{flow}}만 톤 기준 일 소요량 약 <b>${{pacTonsDay.toFixed(2)}} 톤/일</b>
      <span style="color:#64748B;">(근거: Kim & Choi 2015 암사정수장 실공정 조견표 R²=0.96 · 한강 원수 기준 참고치이며 대청호 실운영 주입량은 정보공개청구 확보 후 보정)</span>
    </p>
    ${{guardrail}}
  `;
}}
updateSim();
</script>
```

::: {{.warning-box}}
**투명한 연구 한계 명시 (심사 Q&A 방어 포인트)** — K-water 및 대전시 상수도사업본부의 실제 정수장 약품 주입·단가·슬러지 운영 기록은 비공개이므로, 본 시뮬레이터는 **법령 조치(별표 3·4)와 피어리뷰 문헌 조견표(Kim & Choi 2015; 오창석 외 2026 파일럿 -34.1%)** 에 기반한 시나리오 도구입니다. 실제 대청호 절감 금액·탄소량은 정보공개청구 자료 확보 전까지 과장 산출하지 않습니다.
:::

---

## 5. 한밭대 경진대회 고득점 전략 · 영어 본선 치트시트 · Quarto 배포 안내

::: {{.panel-tabset}}

#### 대회 심사표 & 팀 역할 시너지
- **대회명**: 2026년도(동계) 국립한밭대학교 지속가능공학 미니프로젝트 경진대회 (**본선 2027.01.19~20 예정 · 영어 발표 포함**)
- **SDGs 정렬**: **SDG 6** (대전·충청 상수원 안전), **SDG 13** (기후변화 폭염·집중호우 대응), **SDG 12** (선제적 약품·슬러지 과투입 방지)
- **팀원 시너지 구조**:
  - `junseong/week1-data` (박준성): 436개 공식 원본 수집·검증 파이프라인, 비누수 주간 패널, 기초 EDA & 기준선
  - `beomdo/week1-insights` (박범도): 8TB 데이터 레이크 동기화, 시공간 전파·물리 피처, 신규 진입 특화 GBDT+TreeSHAP, 10년 타임랩스 영상, 인터랙티브 Quarto 리포트 & 영어 본선 기술 스토리텔링
  - **2주차 공동 액션**: (1) `data.go.kr` K15·K16(T-N/T-P/DO/탁도)·ASOS API 승인 → 추가 수질 변수 투입, (2) 대전시/K-water 정보공개청구 발송, (3) 한밭대 건설환경공학과 **박정수 교수님** 자문 미팅 (본 리포트 HTML·영상을 들고 가면 즉석에서 고품질 피드백 확보 가능!)

#### English Finals 60-Second Pitch & Q&A Defense
> **60-Second Opening Pitch (for Jan 19–20, 2027 Finals):**
> "Daecheong Reservoir supplies drinking water to over four million residents in Daejeon and Chungcheong, yet climate-driven heatwaves and intense monsoons trigger sudden toxic cyanobacterial blooms. While Korea's national agency launched a 7-day AI forecast in 2026, water treatment operators still face two critical gaps: standard persistence models miss most *sudden new onsets* above 10,000 cells/mL, and black-box forecasts do not explain *why* a bloom is coming or *what* legal action to take. Our system, **AQUA-I**, combines 10 years of public hydro-meteorological data with two limnological discoveries—upstream-to-downstream propagation from Hoenam to the Chudong intake and post-monsoon heat stagnation—inside a strictly leak-free ensemble with TreeSHAP explanations and a statutory water-treatment guide directly aligned with UN SDG 6 and SDG 13."

- **Q1. Why not use 2026 data for tuning?** → *"To guarantee zero temporal leakage, we strictly froze 2026 as a blind retrospective holdout and restricted all feature design and threshold selection to expanding-window validation on 2022–2024."*
- **Q2. Why are chemical savings presented as literature scenarios?** → *"Actual utility dosing logs are non-public national infrastructure data. Rather than fabricating unverified cost figures, we anchor our decision guide in Korea's Enforcement Decree (Annex 3 & 4) and peer-reviewed PAC lookup curves (Kim & Choi, 2015), while initiating formal FOIA requests for operational calibration."*

#### Quarto 배포는 쉬운가? (3-Step Guide)
1. **지금 바로 팀 공유 (0초)**: 이 파일(`beomdo/report/index.html`)은 `embed-resources: true`로 빌드된 **단일 자립형 HTML**입니다. 카톡·노션·디스코드에 올리면 팀원 누구나 더블클릭만으로 인터랙티브 차트·영상·시뮬레이터를 100% 실행합니다.
2. **GitHub Pages 영구 URL 배포 (3분)**: `main` 병합 후 `gsw07141/aqua-i` 저장소 `Settings → Pages`에서 `docs/` 폴더(또는 `gh-pages` 브랜치)를 활성화하면 `https://gsw07141.github.io/aqua-i/` 주소가 자동 생성됩니다.
3. **명령어 한 줄 재빌드**:
   ```bash
   quarto render beomdo/report/index.qmd
   ```

:::
"""

    qmd_path = REPORT_DIR / "index.qmd"
    qmd_path.write_text(qmd, encoding="utf-8")
    print(f"Wrote Quarto source: {qmd_path} ({qmd_path.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    build_qmd()
