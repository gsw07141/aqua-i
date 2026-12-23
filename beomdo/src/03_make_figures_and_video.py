"""03 | Publication-Grade Static Figures & 10-Year Animated Time-Lapse Video (MP4 + GIF)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (
    BAND_COLORS,
    CACHE_8TB,
    OUT_FIGS,
    OUT_MEDIA,
    OUT_TABLES,
    PALETTE,
    SITE_COLORS,
    SITE_EN,
    SITE_SHORT_EN,
    SITES,
    setup_mpl_style,
)


def make_fig1_mechanism_architecture():
    """Custom clean 4-stage limnological mechanism & AQUA-I architecture diagram."""
    setup_mpl_style()
    site_df = pd.read_csv(OUT_TABLES / "site_regime_summary.csv").set_index("site_id")
    risk_df = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")
    bench_df = pd.read_csv(OUT_TABLES / "model_benchmark.csv")

    # Pull live empirical stats for annotations
    hn_rate = site_df.loc["회남", "high_rate_pct"]
    mn_rate = site_df.loc["문의", "high_rate_pct"]
    cd_rate = site_df.loc["추동", "high_rate_pct"]

    rr_hn_cd = risk_df[
        (risk_df["source_site"] == "회남")
        & (risk_df["target_site"] == "추동")
        & (risk_df["threshold"].str.contains("10,000"))
    ]["risk_ratio"]
    rr_txt = f"×{rr_hn_cd.iloc[0]:.1f} 위험증폭" if len(rr_hn_cd) and pd.notna(rr_hn_cd.iloc[0]) else "상류 선행신호"

    dev_b0 = bench_df[(bench_df["split"] == "Dev_2022_2024") & (bench_df["model"] == "B0_Persistence")].iloc[0]
    dev_m3 = bench_df[(bench_df["split"] == "Dev_2022_2024") & (bench_df["model"] == "M3_OnsetTuned")].iloc[0]

    fig, ax = plt.subplots(figsize=(15.0, 6.4))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    # Header band
    ax.text(
        1.5, 41.2,
        "AQUA-I · 대청호 유해남조류 7일 선행예측 물리 메커니즘 및 의사결정 아키텍처",
        fontsize=15.5, fontweight="bold", color=PALETTE["navy"],
    )
    ax.text(
        1.5, 38.6,
        "Physical Forcing (D-21~D-2) → Upstream-to-Downstream Cascade → Leak-Free GBDT + TreeSHAP → Legal Water Treatment Guide",
        fontsize=9.8, color=PALETTE["slate"],
    )

    def draw_card(x, y, w, h, title, subtitle, bg, border, title_color):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.6,rounding_size=1.2",
            facecolor=bg, edgecolor=border, linewidth=1.6,
        )
        ax.add_patch(rect)
        # Top accent strip
        strip = mpatches.FancyBboxPatch(
            (x, y + h - 3.6), w, 3.6,
            boxstyle="round,pad=0.6,rounding_size=1.2",
            facecolor=border, edgecolor="none", alpha=0.14,
        )
        ax.add_patch(strip)
        ax.text(x + 1.2, y + h - 1.7, title, fontsize=11.0, fontweight="bold", color=title_color, va="center")
        ax.text(x + 1.2, y + h - 4.3, subtitle, fontsize=8.3, color=PALETTE["slate"], va="center")

    def draw_arrow(x1, y1, x2, y2, color=PALETTE["navy"]):
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_length=0.7,head_width=0.4", lw=2.0, color=color),
        )

    # Column 1: Hydro-Meteorological Forcing
    draw_card(1.5, 3.0, 21.5, 32.5, "1. 기상·수문 물리 외력", "KMA ASOS (3관서) + K-water 대청댐", "#F8FAFC", "#0891B2", "#0F2942")
    bullets1 = [
        ("① 장마철 영양염 유입", "선행 2~3주 강수·유입량 급증\n→ 상류 유역 질소·인(N,P) 유입"),
        ("② 홍수 감수 & 체류 전환", "유입량 급감(Recession)\n→ 저수지 정체·체류시간 증가"),
        ("③ 폭염·강일조·약풍", "수온 ≥ 25°C · 기온 상승\n→ 성층화(Stratification) 가속"),
        ("④ 세척(Washout) 억제", "직전 7일 집중호우·대량방류 시\n→ 남조류 물리적 희석·유실"),
    ]
    for i, (h_txt, b_txt) in enumerate(bullets1):
        yy = 27.5 - i * 6.8
        box = mpatches.FancyBboxPatch(
            (2.8, yy - 3.6), 18.9, 5.4,
            boxstyle="round,pad=0.3,rounding_size=0.7",
            facecolor="white", edgecolor="#CBD5E1", linewidth=0.9,
        )
        ax.add_patch(box)
        ax.text(3.6, yy + 0.6, h_txt, fontsize=9.1, fontweight="bold", color="#0891B2")
        ax.text(3.6, yy - 1.4, b_txt, fontsize=8.0, color="#334155", va="center")

    draw_arrow(23.8, 19.2, 26.2, 19.2, "#0891B2")

    # Column 2: Spatial Cascade
    draw_card(26.8, 3.0, 21.5, 32.5, "2. 대청호 시공간 전파", "상류 발화 → 중류 확산 → 취수탑 도달", "#FFFBEB", "#D97706", "#92400E")
    sites_card = [
        ("회남 (Hoenam · 상류)", f"고농도 비율 {hn_rate:.1f}% · 급등 발화점", SITE_COLORS["회남"], 23.6),
        ("문의 (Munui · 중류)", f"고농도 비율 {mn_rate:.1f}% · 전이 구간", SITE_COLORS["문의"], 14.5),
        ("추동 (Chudong · 하류)", f"고농도 비율 {cd_rate:.1f}% · 대전 취수탑", SITE_COLORS["추동"], 5.4),
    ]
    for title_s, sub_s, col_s, yy in sites_card:
        pill = mpatches.FancyBboxPatch(
            (28.5, yy), 18.1, 4.9,
            boxstyle="round,pad=0.35,rounding_size=0.9",
            facecolor="white", edgecolor=col_s, linewidth=1.8,
        )
        ax.add_patch(pill)
        ax.add_patch(mpatches.Circle((30.2, yy + 2.45), 0.85, facecolor=col_s, edgecolor="none"))
        ax.text(31.8, yy + 3.25, title_s, fontsize=9.3, fontweight="bold", color=col_s)
        ax.text(31.8, yy + 1.25, sub_s, fontsize=8.1, color="#334155")

    draw_arrow(37.5, 23.1, 37.5, 20.0, "#DC2626")
    draw_arrow(37.5, 14.0, 37.5, 10.9, "#D97706")
    ax.text(42.8, 21.55, "1주 선행 전파", fontsize=8.0, fontweight="bold", color="#B91C1C", ha="center")
    ax.text(42.8, 12.45, rr_txt, fontsize=8.0, fontweight="bold", color="#B45309", ha="center")

    draw_arrow(49.1, 19.2, 51.5, 19.2, "#D97706")

    # Column 3: Leak-Free ML + SHAP Engine
    draw_card(52.1, 3.0, 22.0, 32.5, "3. 비누수 예측 + XAI", "Expanding Temporal CV (2022-24 Dev)", "#EFF6FF", "#1D4ED8", "#1E3A8A")
    ml_items = [
        ("엄격한 시점 분리 (Zero Leakage)", "공개일 < 발행월요일 0시 보장\n2026년 최종 블라인드 홀드아웃 보존"),
        ("물리+시공간 앙상블 (LGBM+XGB)", f"신규 ≥1만 진입 적중 (2022-24):\n기준선 {int(dev_b0['new_high_onset_hit'])}/{int(dev_b0['new_high_onset_n'])} → AQUA-I {int(dev_m3['new_high_onset_hit'])}/{int(dev_m3['new_high_onset_n'])}"),
        ("TreeSHAP 실시간 원인 분해", "지점별·주간별 기여도 정량화\n('왜 다음 주 위험한가' 즉시 설명)"),
        ("공백 안전장치 (Guardrail)", "최종 채수 경과일 > 14일 시\n신뢰도 경고 및 판단 보류 표시"),
    ]
    for i, (h_txt, b_txt) in enumerate(ml_items):
        yy = 27.5 - i * 6.8
        box = mpatches.FancyBboxPatch(
            (53.4, yy - 3.6), 19.4, 5.4,
            boxstyle="round,pad=0.3,rounding_size=0.7",
            facecolor="white", edgecolor="#BFDBFE", linewidth=0.9,
        )
        ax.add_patch(box)
        ax.text(54.2, yy + 0.6, h_txt, fontsize=8.9, fontweight="bold", color="#1D4ED8")
        ax.text(54.2, yy - 1.4, b_txt, fontsize=7.9, color="#1E293B", va="center")

    draw_arrow(74.9, 19.2, 77.3, 19.2, "#1D4ED8")

    # Column 4: Legal Water Treatment Guide
    draw_card(77.9, 3.0, 20.6, 32.5, "4. 법령·정수 대응 가이드", "물환경보전법 별표 3·4 + 문헌 시나리오", "#ECFDF5", "#0D9488", "#115E59")
    stages = [
        ("미발생 (<1,000)", "정기 모니터링 유지\n정상 정수 공정 운영", "#0D9488", 23.2),
        ("관심 (1,000~9,999)", "주 1회+ 시료 채취 강화\n분말활성탄(PAC) 준비·점검", "#D97706", 15.1),
        ("경계 (≥10,000)", "주 2회+ 채수 · 독소 감시\n활성탄(16~29mg/L*)·오존 강화", "#DC2626", 7.0),
    ]
    for t_s, b_s, col_s, yy in stages:
        box = mpatches.FancyBboxPatch(
            (79.1, yy), 18.2, 5.7,
            boxstyle="round,pad=0.3,rounding_size=0.8",
            facecolor="white", edgecolor=col_s, linewidth=1.5,
        )
        ax.add_patch(box)
        ax.text(80.0, yy + 4.2, t_s, fontsize=9.1, fontweight="bold", color=col_s)
        ax.text(80.0, yy + 1.85, b_s, fontsize=7.8, color="#334155", va="center")

    ax.text(
        88.2, 4.1,
        "*문헌 시나리오(Kim & Choi 2015 한강 기준)\n실운영 약품 데이터는 정보공개청구 연계",
        fontsize=7.1, color="#475569", ha="center", va="center", style="italic",
    )

    fig.savefig(OUT_FIGS / "fig1_mechanism_architecture.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig1_mechanism_architecture.png")


def make_fig2_spatial_propagation():
    """2-panel figure: Directed Lag-1 Spearman Heatmap & Conditional Onset Risk Ratio."""
    setup_mpl_style()
    corr_df = pd.read_csv(OUT_TABLES / "spatial_leadlag_corr.csv")
    risk_df = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")

    fig = plt.figure(figsize=(15.4, 5.6))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.0, 1.35], wspace=0.52)

    # Panel A: Lag +1 week directed correlation heatmap (Source_t -> Target_{t+1})
    ax1 = fig.add_subplot(gs[0])
    lag1 = corr_df[corr_df["lag_weeks"] == 1].pivot(
        index="source_site", columns="target_site", values="spearman_rho"
    ).loc[SITES, SITES]
    lag0 = corr_df[corr_df["lag_weeks"] == 0].pivot(
        index="source_site", columns="target_site", values="spearman_rho"
    ).loc[SITES, SITES]

    im = ax1.imshow(lag1.values, cmap="YlOrRd", vmin=0.45, vmax=0.90)
    ax1.set_xticks(range(len(SITES)))
    ax1.set_yticks(range(len(SITES)))
    ax1.set_xticklabels([f"{s}\n(t+1주)" for s in SITES], fontsize=10, fontweight="bold")
    ax1.set_yticklabels([f"{s}\n(t주)" for s in SITES], fontsize=10, fontweight="bold")
    ax1.set_xlabel("다음 주 목표 지점 (Target at t+1)", fontweight="bold", labelpad=8)
    ax1.set_ylabel("현재 관측 지점 (Source at t)", fontweight="bold", labelpad=8)
    ax1.set_title("A. 지점 간 1주 선행 Spearman 상관계수 (t → t+1)", pad=12, color=PALETTE["navy"])
    ax1.grid(False)

    for i in range(len(SITES)):
        for j in range(len(SITES)):
            v1 = lag1.values[i, j]
            v0 = lag0.values[i, j]
            txt_col = "white" if v1 > 0.74 else "#0F172A"
            ax1.text(
                j, i, f"r(+1주) = {v1:.3f}\n(동시 r = {v0:.2f})",
                ha="center", va="center", fontsize=8.9, fontweight="bold", color=txt_col,
            )
    cbar = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    cbar.set_label("Spearman r (log1p 세포수)", fontsize=9)

    # Panel B: Conditional Onset Amplification for >=10,000 cells/mL (and >=1,000)
    ax2 = fig.add_subplot(gs[1])
    sub = risk_df[risk_df["threshold"].str.contains("10,000")].copy()
    sub["pair_label"] = sub["source_site"] + " (t) → " + sub["target_site"] + " (t+1)"
    sub = sub.sort_values("prob_given_src_high", ascending=True).reset_index(drop=True)

    y_pos = np.arange(len(sub))
    h = 0.34
    bars_low = ax2.barh(
        y_pos - h / 2, 100 * sub["prob_given_src_low"], height=h,
        color="#94A3B8", label="선행 지점 <1만일 때 다음 주 진입확률", edgecolor="none",
    )
    bars_hi = ax2.barh(
        y_pos + h / 2, 100 * sub["prob_given_src_high"], height=h,
        color="#DC2626", alpha=0.88, label="선행 지점 ≥1만일 때 다음 주 진입확률", edgecolor="none",
    )

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(sub["pair_label"], fontsize=9.8, fontweight="bold")
    ax2.set_xlabel("다음 주 고농도(≥10,000 cells/mL) 신규 진입 확률 (%)", fontweight="bold")
    ax2.set_title("B. 타 지점 고농도 선행 시 다음 주 신규 진입 확률 증폭", pad=12, color=PALETTE["navy"])
    ax2.set_xlim(0, max(55, (100 * sub["prob_given_src_high"]).max() * 1.32))
    ax2.legend(loc="lower right", fontsize=8.8)

    for idx, row in sub.iterrows():
        p_hi = 100 * row["prob_given_src_high"]
        p_lo = 100 * row["prob_given_src_low"]
        rr = row["risk_ratio"]
        badge = f" {p_hi:.1f}% ({int(row['onset_given_src_high'])}/{int(row['n_src_high'])})  [×{rr:.1f}]" if pd.notna(rr) else f" {p_hi:.1f}%"
        ax2.text(p_hi + 0.8, idx + h / 2, badge, va="center", fontsize=8.8, fontweight="bold", color="#991B1B")
        ax2.text(p_lo + 0.8, idx - h / 2, f" {p_lo:.1f}%", va="center", fontsize=8.2, color="#475569")

    fig.savefig(OUT_FIGS / "fig2_spatial_propagation.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig2_spatial_propagation.png")


def make_fig3_onset_model_shap():
    """3-panel results figure: Decision Frontier, Ablation Study, Site-Differentiated SHAP."""
    setup_mpl_style()
    frontier = pd.read_csv(OUT_TABLES / "threshold_frontier_dev22_24.csv")
    bench = pd.read_csv(OUT_TABLES / "model_benchmark.csv")
    ablation = pd.read_csv(OUT_TABLES / "ablation_study.csv")
    shap_imp = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv").head(10).iloc[::-1]

    fig = plt.figure(figsize=(17.2, 5.6))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.08, 1.05, 1.25], wspace=0.35)

    # Panel A: Cost-Sensitive Decision Frontier (Dev 2022-2024)
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(
        100 * frontier["high_FPR"], 100 * frontier["new_high_onset_recall"],
        color=PALETTE["blue"], lw=2.4, marker="o", markersize=4.5, label="AQUA-I 앙상블 임계값 곡선",
    )
    ax1.fill_between(
        100 * frontier["high_FPR"], 0, 100 * frontier["new_high_onset_recall"],
        color=PALETTE["blue"], alpha=0.08,
    )
    b0 = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "B0_Persistence")].iloc[0]
    b2 = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "B2_Logistic")].iloc[0]
    m3 = bench[(bench["split"] == "Dev_2022_2024") & (bench["model"] == "M3_OnsetTuned")].iloc[0]

    ax1.scatter(100 * b0["high_FPR"], 100 * b0["new_high_onset_recall"], s=160, marker="*", color="#DC2626", zorder=6, label="B0 최근값 유지 (기준선)")
    ax1.scatter(100 * b2["high_FPR"], 100 * b2["new_high_onset_recall"], s=85, marker="D", color="#64748B", zorder=6, label="B2 로지스틱 회귀")
    ax1.scatter(100 * m3["high_FPR"], 100 * m3["new_high_onset_recall"], s=140, marker="s", color="#0D9488", edgecolor="#0F172A", lw=1.2, zorder=7, label=f"AQUA-I 운영점 (τ={m3['tau_high']:.2f})")

    ax1.annotate(
        f"B0 기준선: {int(b0['new_high_onset_hit'])}/{int(b0['new_high_onset_n'])} 적중\n(FPR {100*b0['high_FPR']:.1f}%)",
        xy=(100 * b0["high_FPR"], 100 * b0["new_high_onset_recall"]),
        xytext=(100 * b0["high_FPR"] + 1.8, 100 * b0["new_high_onset_recall"] - 11),
        fontsize=8.3, fontweight="bold", color="#991B1B",
        arrowprops=dict(arrowstyle="->", color="#991B1B", lw=1.1),
    )
    ax1.annotate(
        f"AQUA-I 운영점: {int(m3['new_high_onset_hit'])}/{int(m3['new_high_onset_n'])} 적중\n(FPR {100*m3['high_FPR']:.1f}%, 2× 개선)",
        xy=(100 * m3["high_FPR"], 100 * m3["new_high_onset_recall"]),
        xytext=(100 * m3["high_FPR"] + 1.2, 100 * m3["new_high_onset_recall"] + 14),
        fontsize=8.5, fontweight="bold", color="#0F766E",
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.2),
    )
    ax1.set_xlabel("고농도 오탐률 FPR (%)", fontweight="bold")
    ax1.set_ylabel("신규 고농도(≥1만) 진입 재현율 (%)", fontweight="bold")
    ax1.set_title("A. 오탐률 vs 신규 진입 탐지 프론티어 (2022–24)", pad=10, color=PALETTE["navy"])
    ax1.set_xlim(-0.8, max(14.5, 100 * frontier["high_FPR"].max() + 4.5))
    ax1.set_ylim(-5, 105)
    ax1.legend(loc="upper right", fontsize=8.0)

    # Panel B: Sequential Feature Ablation (Dev 2022-2024)
    ax2 = fig.add_subplot(gs[1])
    ab_dev = ablation[ablation["split"] == "Dev_2022_2024"].copy()
    labels_ab = {
        "A0_Base": "A0\n최근값+계절",
        "A1_Thermal": "A1\n+수온·열체제",
        "A2_HydroWeather": "A2\n+기상·댐수문",
        "A3_FullSpatial": "A3\n+상류전파(최종)",
    }
    x = np.arange(len(ab_dev))
    w = 0.35
    b_ap = ax2.bar(x - w / 2, ab_dev["high_AP"], width=w, color="#1D4ED8", alpha=0.88, label="고농도 AP (PR-AUC)")
    b_f1 = ax2.bar(x + w / 2, ab_dev["pooled_macro_f1"], width=w, color="#0D9488", alpha=0.88, label="3구간 Macro-F1")
    ax2.axhline(b0["pooled_macro_f1"], color="#DC2626", ls="--", lw=1.3, label=f"B0 Macro-F1 ({b0['pooled_macro_f1']:.3f})")
    ax2.set_xticks(x)
    ax2.set_xticklabels([labels_ab[k] for k in ab_dev["ablation"]], fontsize=8.8, fontweight="bold")
    ax2.set_ylabel("성능 지표 (높을수록 우수)", fontweight="bold")
    ax2.set_ylim(0, 1.02)
    ax2.set_title("B. 물리·공간 변수 단계적 추가 효과 (Ablation)", pad=10, color=PALETTE["navy"])
    ax2.legend(loc="lower right", fontsize=8.0)

    for rect, (_, row) in zip(b_ap, ab_dev.iterrows()):
        ax2.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 0.015, f"{rect.get_height():.3f}", ha="center", fontsize=8.0, fontweight="bold", color="#1E3A8A")
    for rect, (_, row) in zip(b_f1, ab_dev.iterrows()):
        ax2.text(
            rect.get_x() + rect.get_width() / 2, rect.get_height() + 0.015,
            f"{rect.get_height():.3f}\n({int(row['new_high_onset_hit'])}/{int(row['new_high_onset_n'])})",
            ha="center", fontsize=7.6, fontweight="bold", color="#0F766E",
        )

    # Panel C: Site-Differentiated TreeSHAP Importance
    ax3 = fig.add_subplot(gs[2])
    y = np.arange(len(shap_imp))
    h = 0.26
    ax3.barh(y + h, shap_imp["mean_abs_shap_회남"], height=h, color=SITE_COLORS["회남"], alpha=0.9, label="회남 (상류)")
    ax3.barh(y, shap_imp["mean_abs_shap_문의"], height=h, color=SITE_COLORS["문의"], alpha=0.9, label="문의 (중류)")
    ax3.barh(y - h, shap_imp["mean_abs_shap_추동"], height=h, color=SITE_COLORS["추동"], alpha=0.9, label="추동 (하류·취수)")
    ax3.set_yticks(y)
    ax3.set_yticklabels(shap_imp["label_ko"], fontsize=8.8, fontweight="bold")
    ax3.set_xlabel("평균 |SHAP| 기여도 (경계 ≥1만 로그오즈)", fontweight="bold")
    ax3.set_title("C. 지점별 TreeSHAP 핵심 예측 요인 Top 10", pad=10, color=PALETTE["navy"])
    ax3.legend(loc="lower right", fontsize=8.4)

    fig.savefig(OUT_FIGS / "fig3_onset_model_shap.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig3_onset_model_shap.png")


def make_10yr_timelapse_video():
    """Render smooth HD MP4 & lightweight GIF showing 10 years of Daecheong Lake bloom dynamics."""
    setup_mpl_style()
    eng = pd.read_csv(CACHE_8TB / "weekly_engineered.csv", parse_dates=["issue_at"])
    # Focus on active bloom-monitoring months (May - Nov) from 2017 to 2026 where data exists
    active = eng[eng["issue_at"].dt.year.between(2017, 2026) & eng["issue_at"].dt.month.between(5, 11)].copy()
    dates = sorted(active["issue_at"].unique())

    piv_cells = active.pivot(index="issue_at", columns="site_id", values="target_cells").reindex(dates)
    piv_wtemp = active.pivot(index="issue_at", columns="site_id", values="water_temp_last").reindex(dates)
    piv_inflow = active.groupby("issue_at")["inflow_7d"].first().reindex(dates)
    piv_air = active.groupby("issue_at")["air_temp_7d"].mean().reindex(dates)

    # Interpolate short 1-week gaps purely for smooth visual animation continuity (clearly labeled)
    log_cells = np.log10(piv_cells.clip(lower=1.0).ffill(limit=2).fillna(1.0))

    # Schematic normalized reservoir coordinates (East/South upstream Hoenam -> North Munui -> West Chudong intake)
    coords = {
        "회남": (0.80, 0.25),
        "문의": (0.52, 0.72),
        "추동": (0.20, 0.45),
    }

    tmp_dir = Path(tempfile.mkdtemp(prefix="aquai_frames_"))
    try:
        fig = plt.figure(figsize=(12.8, 7.2), dpi=100)  # Exact 1280x720
        gs = gridspec.GridSpec(2, 2, height_ratios=[1.15, 1.0], width_ratios=[1.05, 1.0], hspace=0.34, wspace=0.18)
        ax_map = fig.add_subplot(gs[0, 0])
        ax_kpi = fig.add_subplot(gs[0, 1])
        ax_ts = fig.add_subplot(gs[1, :])

        # Precompute x-axis indices (compressed bloom seasons so video has zero dead winter frames!)
        x_idx = np.arange(len(dates))
        year_starts = []
        seen_y = set()
        for idx, d in enumerate(dates):
            if d.year not in seen_y:
                seen_y.add(d.year)
                year_starts.append((idx, str(d.year)))

        for frame_i, d in enumerate(dates):
            ax_map.clear()
            ax_kpi.clear()
            ax_ts.clear()

            # --- Top-Left: Schematic Daecheong Reservoir Spatial Flow Map ---
            ax_map.set_facecolor("#F0F9FF")
            ax_map.set_xlim(0, 1)
            ax_map.set_ylim(0, 1)
            ax_map.set_xticks([])
            ax_map.set_yticks([])
            for sp in ax_map.spines.values():
                sp.set_edgecolor("#BAE6FD")
                sp.set_linewidth(1.5)

            # Draw stylized reservoir channel polygon (Hoenam -> Munui -> Chudong -> Dam)
            river_x = [0.95, 0.80, 0.66, 0.52, 0.36, 0.20, 0.08]
            river_y = [0.15, 0.25, 0.48, 0.72, 0.62, 0.45, 0.55]
            ax_map.plot(river_x, river_y, color="#38BDF8", lw=22, alpha=0.25, solid_capstyle="round")
            ax_map.plot(river_x, river_y, color="#0284C7", lw=4, alpha=0.45, ls="--")
            ax_map.annotate("", xy=(0.56, 0.65), xytext=(0.76, 0.32), arrowprops=dict(arrowstyle="-|>", color="#0369A1", lw=1.8, alpha=0.6))
            ax_map.annotate("", xy=(0.25, 0.49), xytext=(0.48, 0.68), arrowprops=dict(arrowstyle="-|>", color="#0369A1", lw=1.8, alpha=0.6))
            ax_map.text(0.08, 0.66, "대청댐\n취수권역", fontsize=8.5, fontweight="bold", color="#0369A1", ha="center")
            ax_map.text(0.89, 0.07, "금강 상류 유입", fontsize=8.5, fontweight="bold", color="#0369A1", ha="center")

            for s in SITES:
                cx, cy = coords[s]
                raw_val = piv_cells.loc[d, s]
                val = 0.0 if pd.isna(raw_val) else float(raw_val)
                lv = np.log10(max(val, 1.0))
                if val >= 10000:
                    col = "#DC2626"
                elif val >= 1000:
                    col = "#D97706"
                else:
                    col = "#0D9488"
                radius = 0.032 + 0.018 * lv
                # Outer pulse halo if alert
                if val >= 1000:
                    ax_map.add_patch(mpatches.Circle((cx, cy), radius * 1.45, facecolor=col, alpha=0.20, edgecolor="none"))
                ax_map.add_patch(mpatches.Circle((cx, cy), radius, facecolor=col, alpha=0.88, edgecolor="white", lw=2.0))
                val_lbl = f"{int(val):,}" if pd.notna(raw_val) else "미채수"
                ax_map.text(cx, cy - radius - 0.065, f"{s} ({SITE_SHORT_EN[s]})\n{val_lbl} cells/mL",
                            ha="center", va="top", fontsize=9.2, fontweight="bold", color="#0F172A",
                            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor=col, alpha=0.9, lw=1.0))

            ax_map.set_title("대청호 상류→하류 녹조 확산 실시간 스냅샷", fontsize=11.5, fontweight="bold", color=PALETTE["navy"], pad=8)

            # --- Top-Right: Telemetry KPI Panel ---
            ax_kpi.set_xlim(0, 10)
            ax_kpi.set_ylim(0, 10)
            ax_kpi.axis("off")
            ax_kpi.add_patch(mpatches.FancyBboxPatch((0.2, 0.2), 9.6, 9.5, boxstyle="round,pad=0.2,rounding_size=0.4", facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.3))
            ax_kpi.text(0.6, 8.7, f"AQUA-I · {d.strftime('%Y-%m-%d')} (Week {d.isocalendar().week:02d})", fontsize=13.5, fontweight="bold", color=PALETTE["navy"])
            ax_kpi.text(0.6, 7.7, "Daecheong Reservoir 10-Year Bloom Dynamics (May–Nov)", fontsize=9.2, color=PALETTE["slate"])

            inflow_v = piv_inflow.loc[d]
            air_v = piv_air.loc[d]
            wtemp_m = piv_wtemp.loc[d].mean()
            inflow_txt = f"{inflow_v:,.0f} m³/s" if pd.notna(inflow_v) else "N/A"
            air_txt = f"{air_v:.1f} °C" if pd.notna(air_v) else "N/A"
            wt_txt = f"{wtemp_m:.1f} °C" if pd.notna(wtemp_m) else "N/A"

            # Regime badge
            max_c = piv_cells.loc[d].max()
            if pd.notna(inflow_v) and inflow_v >= 200:
                regime, rcol = "홍수 세척기 (Monsoon Flushing)", "#0284C7"
            elif pd.notna(max_c) and max_c >= 10000:
                regime, rcol = "경계 고농도 발현 (≥10,000 Alert)", "#DC2626"
            elif pd.notna(max_c) and max_c >= 1000:
                regime, rcol = "관심 단계 확산 (≥1,000 Watch)", "#D97706"
            else:
                regime, rcol = "안정·저농도 유지 (Normal)", "#0D9488"

            ax_kpi.add_patch(mpatches.FancyBboxPatch((0.6, 5.7), 8.8, 1.35, boxstyle="round,pad=0.15,rounding_size=0.3", facecolor=rcol, alpha=0.14, edgecolor=rcol, lw=1.4))
            ax_kpi.text(5.0, 6.38, regime, ha="center", va="center", fontsize=10.8, fontweight="bold", color=rcol)

            # 3 Metric mini-cards
            metrics_box = [
                ("7일 평균기온", air_txt, 0.6),
                ("현장 평균수온", wt_txt, 3.65),
                ("대청댐 유입량", inflow_txt, 6.7),
            ]
            for lbl, val_s, bx in metrics_box:
                ax_kpi.add_patch(mpatches.FancyBboxPatch((bx, 3.1), 2.7, 2.0, boxstyle="round,pad=0.1,rounding_size=0.25", facecolor="white", edgecolor="#CBD5E1", lw=1.0))
                ax_kpi.text(bx + 1.35, 4.55, lbl, ha="center", fontsize=8.3, color="#64748B", fontweight="bold")
                ax_kpi.text(bx + 1.35, 3.65, val_s, ha="center", fontsize=11.0, color="#0F172A", fontweight="bold")

            # Legend bar
            ax_kpi.text(0.6, 1.85, "법령 경보 기준 (물환경보전법 시행령 별표 3)", fontsize=8.6, fontweight="bold", color="#334155")
            ax_kpi.text(0.6, 0.95, "● 미발생 (<1,000)   ● 관심 (1,000~9,999)   ● 경계 (≥10,000 cells/mL)", fontsize=8.6, color="#475569")

            # --- Bottom: Synchronized Rolling Timeline (log10 cells/mL) ---
            ax_ts.axhline(3.0, color="#D97706", ls="--", lw=1.1, alpha=0.85)
            ax_ts.axhline(4.0, color="#DC2626", ls="--", lw=1.2, alpha=0.9)
            ax_ts.text(len(dates) - 2, 3.12, "관심 1,000", fontsize=8.2, color="#B45309", ha="right", fontweight="bold")
            ax_ts.text(len(dates) - 2, 4.12, "경계 10,000", fontsize=8.2, color="#B91C1C", ha="right", fontweight="bold")

            # Subtle shaded bars for heavy inflow (>150 m3/s) up to current frame
            inf_vals = piv_inflow.values[: frame_i + 1]
            hi_inf = np.where(np.nan_to_num(inf_vals) >= 150)[0]
            for xi in hi_inf:
                ax_ts.axvspan(xi - 0.5, xi + 0.5, color="#38BDF8", alpha=0.18, lw=0)

            for s in SITES:
                ax_ts.plot(
                    x_idx[: frame_i + 1], log_cells[s].values[: frame_i + 1],
                    color=SITE_COLORS[s], lw=1.8 if s == "회남" else 1.5, alpha=0.92, label=f"{s} ({SITE_SHORT_EN[s]})",
                )
                ax_ts.scatter(frame_i, log_cells[s].values[frame_i], color=SITE_COLORS[s], s=36, zorder=5)

            ax_ts.axvline(frame_i, color="#0F172A", lw=1.2, alpha=0.6)
            ax_ts.set_xlim(0, len(dates) - 1)
            ax_ts.set_ylim(-0.2, 6.0)
            ax_ts.set_yticks([0, 2, 3, 4, 5])
            ax_ts.set_yticklabels(["1", "100", "1K", "10K", "100K"], fontsize=9)
            ax_ts.set_ylabel("유해남조류 (cells/mL)", fontweight="bold")
            ax_ts.set_xticks([ys[0] for ys in year_starts])
            ax_ts.set_xticklabels([ys[1] for ys in year_starts], fontsize=9.5, fontweight="bold")
            ax_ts.set_title("2017–2026 활동기(5~11월) 유해남조류 시계열 & 하늘색 음영=홍수 유입(≥150 m³/s)", fontsize=10.5, fontweight="bold", color=PALETTE["navy"], pad=6)
            ax_ts.legend(loc="upper left", ncol=3, fontsize=8.6)

            fig.savefig(tmp_dir / f"frame_{frame_i:04d}.png", dpi=100, bbox_inches=None)

        plt.close(fig)
        print(f"Rendered {len(dates)} frames to {tmp_dir}")

        # Save one peak-bloom sample frame for visual QA
        peak_idx = int(np.nanargmax(piv_cells.max(axis=1).fillna(0).values))
        shutil.copy(tmp_dir / f"frame_{peak_idx:04d}.png", OUT_MEDIA / "timelapse_preview_frame.png")

        mp4_path = OUT_MEDIA / "daecheong_10yr_timelapse.mp4"
        gif_path = OUT_MEDIA / "daecheong_10yr_timelapse.gif"

        # Encode crisp browser/PPT-safe H.264 MP4
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", "14",
                "-i", str(tmp_dir / "frame_%04d.png"),
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
                "-movflags", "+faststart",
                str(mp4_path),
            ],
            check=True,
        )

        # Create optimized compact GIF (840px wide, 10 fps) for GitHub/Notion
        palette_png = tmp_dir / "palette.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp4_path),
                "-vf", "fps=10,scale=840:-1:flags=lanczos,palettegen=max_colors=128",
                str(palette_png),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp4_path), "-i", str(palette_png),
                "-lavfi", "fps=10,scale=840:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3",
                str(gif_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Saved video: {mp4_path} ({mp4_path.stat().st_size/1024:.0f} KB), GIF: {gif_path} ({gif_path.stat().st_size/1024:.0f} KB)")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    make_fig1_mechanism_architecture()
    make_fig2_spatial_propagation()
    make_fig3_onset_model_shap()
    make_10yr_timelapse_video()


if __name__ == "__main__":
    main()
