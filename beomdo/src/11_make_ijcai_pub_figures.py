"""11 | IJCAI / Nature Water 스타일 국문 논문 피규어 5종 (Zero AI-Slop, Zero 사족 텍스트).

- IJCAI 2027 Paper 5 시각 표준: 실측폭 7.0 in, NanumMyeongjo 세리프 + STIX 수식, 순수 잉크 텍스트(#0b0b0b)
- 0.6pt 옅은 회색 축(#b9b8b2), 회색 음영/기준선은 유지하되 플롯 내부 사족 주석 전면 제거
- 벡터 PDF + 300 DPI PNG 동시 출력 (beomdo/outputs/figures_pub/)
"""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from common import BEOMDO_ROOT, CACHE_8TB, OUT_TABLES, SITES

PUB_DIR = BEOMDO_ROOT / "outputs" / "figures_pub"
PUB_DIR.mkdir(parents=True, exist_ok=True)

TEXT_W = 7.0
VERM = "#d95f02"
TEAL = "#1b9e77"
BLUE = "#2a78d6"
PURP = "#7570b3"
INK = "#0b0b0b"
MUTED = "#52514e"
REF = "#8a8984"
AXIS = "#b9b8b2"
FILL = "#f1f0eb"

SITE_COL = {"회남": VERM, "문의": TEAL, "추동": BLUE}
QMAP_SEQ = LinearSegmentedColormap.from_list("ink_warm", ["#f7f6f2", "#d8d5cc", "#8c897f", "#2b2a27"])


def apply_ijcai_ko_style():
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["NanumMyeongjo", "UnBatang", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "axes.unicode_minus": False,
            "font.size": 8.6,
            "axes.labelsize": 8.6,
            "axes.titlesize": 9.0,
            "axes.titleweight": "normal",
            "legend.fontsize": 7.6,
            "xtick.labelsize": 7.8,
            "ytick.labelsize": 7.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": AXIS,
            "axes.linewidth": 0.6,
            "xtick.color": AXIS,
            "ytick.color": AXIS,
            "xtick.labelcolor": INK,
            "ytick.labelcolor": INK,
            "axes.labelcolor": INK,
            "text.color": INK,
            "axes.grid": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.dpi": 300,
        }
    )


def save_pub(fig, stem: str):
    fig.savefig(PUB_DIR / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(PUB_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {stem}.pdf/.png")


def make_fig1_overview():
    """Fig 1: (a) 비누수 주간 예측 구조, (b) 회남 선행 시 추동 진입 위험 급증, (c) 신규 진입 대 오탐률."""
    apply_ijcai_ko_style()
    risk = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")
    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")
    dl_cmp = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.55))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.32, 0.95, 1.0], wspace=0.38)

    # (a) 군더더기 없는 비누수 주간 구조도
    ax = fig.add_subplot(gs[0])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")
    ax.set_title("(a) 비누수 주간 예측 구조", loc="left", pad=6)

    ax.plot([0.2, 9.8], [5.15, 5.15], color=INK, lw=0.85)
    ax.plot([5.95, 5.95], [0.6, 5.55], color=MUTED, lw=0.75, ls="--")
    ax.text(5.95, 5.82, "월요일 00:00 발행", ha="center", fontsize=7.4)

    ax.plot([0.3, 5.3], [5.15, 5.15], color=TEAL, lw=2.3)
    ax.text(2.75, 5.48, "입력 ($t{-}21\\sim t{-}2$일)", ha="center", fontsize=7.2)
    ax.plot([6.6, 9.7], [5.15, 5.15], color=VERM, lw=2.3)
    ax.text(8.15, 5.48, "예측 ($t{+}7$일)", ha="center", fontsize=7.2)

    nodes = [(1.0, 4.0, "회남", VERM), (2.8, 4.0, "문의", TEAL), (4.6, 4.0, "추동", BLUE)]
    ax.plot([1.0, 4.6], [4.0, 4.0], color=AXIS, lw=1.1, zorder=1)
    for nx, ny, lbl, col in nodes:
        ax.scatter(nx, ny, s=34, color=col, edgecolor="white", lw=0.6, zorder=3)
        ax.text(nx, ny - 0.52, lbl, ha="center", fontsize=7.5)
    ax.annotate("", xy=(2.42, 4.0), xytext=(1.38, 4.0), arrowprops=dict(arrowstyle="-|>", lw=0.8, color=MUTED))
    ax.annotate("", xy=(4.22, 4.0), xytext=(3.18, 4.0), arrowprops=dict(arrowstyle="-|>", lw=0.8, color=MUTED))

    streams = [(2.65, "기상 · 대청댐 수문"), (1.85, "수질DB (성층·영양염)"), (1.05, "지점 세포수 · 경과일")]
    for sy, stxt in streams:
        ax.text(0.15, sy, stxt, ha="left", va="center", fontsize=6.9)
        ax.annotate("", xy=(6.25, sy), xytext=(5.30, sy), arrowprops=dict(arrowstyle="-|>", lw=0.7, color=TEAL))

    pred_box = mpatches.FancyBboxPatch(
        (6.4, 1.35), 3.3, 2.35,
        boxstyle="round,pad=0.12,rounding_size=0.15",
        facecolor=FILL, edgecolor=INK, lw=0.8,
    )
    ax.add_patch(pred_box)
    ax.text(8.05, 2.95, "선별 GBDT", ha="center", fontsize=7.8)
    ax.text(8.05, 2.30, "+ TreeSHAP", ha="center", fontsize=7.6)
    ax.text(8.05, 1.68, "별표 4 대응", ha="center", fontsize=7.4)

    # (b) 회남 선행 시 추동 진입 위험 급증
    ax2 = fig.add_subplot(gs[1])
    sub_w = risk[(risk["source_site"] == "회남") & (risk["target_site"] == "추동") & (risk["threshold"].str.contains("1,000"))].iloc[0]
    sub_h = risk[(risk["source_site"] == "회남") & (risk["target_site"] == "추동") & (risk["threshold"].str.contains("10,000"))].iloc[0]

    for yi, lv, hv, rr, cnt in [
        (1.0, 100 * sub_w["prob_given_src_low"], 100 * sub_w["prob_given_src_high"], sub_w["risk_ratio"], f"{int(sub_w['onset_given_src_high'])}/{int(sub_w['n_src_high'])}"),
        (0.0, 100 * sub_h["prob_given_src_low"], 100 * sub_h["prob_given_src_high"], sub_h["risk_ratio"], f"{int(sub_h['onset_given_src_high'])}/{int(sub_h['n_src_high'])}"),
    ]:
        ax2.plot([lv, hv], [yi, yi], color=INK, lw=1.3, zorder=2)
        ax2.scatter(lv, yi, s=36, facecolors="white", edgecolors=INK, lw=1.0, zorder=3)
        ax2.scatter(hv, yi, s=44, color=VERM, edgecolors="white", lw=0.6, zorder=4)
        ax2.text((lv + hv) / 2, yi + 0.16, f"${rr:.1f}\\times$ ({cnt})", ha="center", fontsize=7.6)

    ax2.set_yticks([0.0, 1.0])
    ax2.set_yticklabels(["경계\n($\\geq 10^4$)", "관심\n($\\geq 10^3$)"])
    ax2.set_xlim(-2, 46)
    ax2.set_ylim(-0.55, 1.55)
    ax2.set_xlabel("다음 주 추동 신규 진입 (%)")
    ax2.set_title("(b) 회남 선행 시 위험 증폭", loc="left", pad=6)
    h_b = [
        Line2D([], [], marker="o", ls="", mfc="white", mec=INK, mew=1.0, ms=5, label="회남 기준 미만"),
        Line2D([], [], marker="o", ls="", mfc=VERM, mec="white", ms=5.5, label="회남 기준 이상"),
    ]
    ax2.legend(handles=h_b, frameon=False, loc="lower right", fontsize=7.0, handletextpad=0.25, borderaxespad=0.15)

    # (c) 신규 진입 탐지 대 오탐률 (2022-2025)
    ax3 = fig.add_subplot(gs[2])
    r_dl = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"].set_index("model")
    r_k16 = k16_cls[k16_cls["split"] == "Rolling_2022_2025"].set_index("feature_set")

    pts = [
        ("최근값 유지", 100 * r_dl.loc["B0_Persistence", "high_FPR"], 100 * r_dl.loc["B0_Persistence", "new_high_onset_recall"], MUTED, "s", (0, -12), "center"),
        ("1D-CNN", 100 * r_dl.loc["DL_1DCNN", "high_FPR"], 100 * r_dl.loc["DL_1DCNN", "new_high_onset_recall"], PURP, "^", (6, -2), "left"),
        ("정밀형\n(수질DB)", 100 * r_k16.loc["Master_Top20_WithK16", "high_FPR"], 100 * r_k16.loc["Master_Top20_WithK16", "new_high_onset_recall"], BLUE, "D", (6, -2), "left"),
        ("고감도형\n(15변수)", 100 * r_dl.loc["Ens_Top15_Pruned", "high_FPR"], 100 * r_dl.loc["Ens_Top15_Pruned", "new_high_onset_recall"], TEAL, "o", (-6, 3), "right"),
    ]
    ax3.axhline(100 * r_dl.loc["B0_Persistence", "new_high_onset_recall"], color=REF, lw=0.8, ls="--")
    ax3.axvline(100 * r_dl.loc["B0_Persistence", "high_FPR"], color=REF, lw=0.8, ls=":")
    for lbl, x_v, y_v, col, mk, (dx, dy), ha in pts:
        ax3.scatter(x_v, y_v, s=46, marker=mk, color=col, edgecolor="white", lw=0.6, zorder=4)
        ax3.annotate(lbl, (x_v, y_v), xytext=(dx, dy), textcoords="offset points", fontsize=7.4, ha=ha, va="center")

    ax3.set_xlim(0, 12.2)
    ax3.set_ylim(0, 95)
    ax3.set_xlabel("경계 오탐률 FPR (%)")
    ax3.set_ylabel("신규 진입 재현율 (%)")
    ax3.set_title("(c) 신규 진입 대 오탐률", loc="left", pad=6)

    save_pub(fig, "fig1_overview")


def make_fig2_spatial():
    """Fig 2: (a) 1주 선행 시차 상관, (b) 방향별 조건부 진입 위험배율 (사족 제거)."""
    apply_ijcai_ko_style()
    corr = pd.read_csv(OUT_TABLES / "spatial_leadlag_corr.csv")
    risk = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.55))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.0, 1.3], wspace=0.62)

    ax1 = fig.add_subplot(gs[0])
    l1 = corr[corr["lag_weeks"] == 1].pivot(index="source_site", columns="target_site", values="spearman_rho").loc[SITES, SITES]
    l0 = corr[corr["lag_weeks"] == 0].pivot(index="source_site", columns="target_site", values="spearman_rho").loc[SITES, SITES]

    im = ax1.imshow(l1.values, cmap=QMAP_SEQ, vmin=0.50, vmax=0.92)
    ax1.set_xticks(range(3))
    ax1.set_yticks(range(3))
    ax1.set_xticklabels(SITES)
    ax1.set_yticklabels(SITES)
    ax1.set_xlabel("다음 주 목표 지점 ($t{+}1$주)")
    ax1.set_ylabel("현재 관측 지점 ($t$주)")
    ax1.set_title("(a) 1주 선행 Spearman $\\rho_1$ (동시 $\\rho_0$)", loc="left", pad=6)
    for sp in ("top", "right", "bottom", "left"):
        ax1.spines[sp].set_visible(True)
        ax1.spines[sp].set_color(AXIS)

    for i in range(3):
        for j in range(3):
            v1, v0 = l1.values[i, j], l0.values[i, j]
            tc = "white" if v1 > 0.78 else INK
            ax1.text(j, i, f"{v1:.2f}\n({v0:.2f})", ha="center", va="center", fontsize=7.8, color=tc)

    cb = fig.colorbar(im, ax=ax1, fraction=0.048, pad=0.04)
    cb.outline.set_edgecolor(AXIS)
    cb.outline.set_linewidth(0.6)
    cb.ax.tick_params(labelsize=7.5, color=AXIS, labelcolor=INK)

    ax2 = fig.add_subplot(gs[1])
    pairs = [
        ("회남", "추동", "회남 $\\to$ 추동"),
        ("문의", "추동", "문의 $\\to$ 추동"),
        ("회남", "문의", "회남 $\\to$ 문의"),
        ("문의", "회남", "문의 $\\to$ 회남"),
        ("추동", "문의", "추동 $\\to$ 문의"),
        ("추동", "회남", "추동 $\\to$ 회남"),
    ]
    w_map = risk[risk["threshold"].str.contains("1,000")].set_index(["source_site", "target_site"])
    h_map = risk[risk["threshold"].str.contains("10,000")].set_index(["source_site", "target_site"])

    ax2.axvline(1.0, color=REF, lw=0.8, ls="--")
    ax2.axhspan(2.5, 5.5, color=FILL, zorder=0)

    for idx, (src, dst, lbl) in enumerate(reversed(pairs)):
        rw = float(w_map.loc[(src, dst), "risk_ratio"])
        rh = float(h_map.loc[(src, dst), "risk_ratio"])
        ax2.plot([1.0, max(rw, rh)], [idx, idx], color=AXIS, lw=0.9, zorder=1)
        ax2.scatter(rw, idx, s=34, facecolors="white", edgecolors=TEAL, lw=1.2, zorder=3)
        ax2.scatter(rh, idx, s=40, color=VERM, edgecolors="white", lw=0.5, zorder=4)
        if src == "회남" and dst == "추동":
            ax2.text(rh * 1.15, idx, f"{rh:.1f}$\\times$", va="center", fontsize=7.6)

    ax2.set_xscale("log")
    ax2.set_xlim(0.85, 115)
    ax2.set_yticks(range(len(pairs)))
    ax2.set_yticklabels([p[2] for p in reversed(pairs)], fontsize=8.0)
    ax2.set_xlabel("조건부 신규 진입 위험배율 (로그 스케일)")
    ax2.set_title("(b) 하류(음영) 대 상류 전파 비대칭", loc="left", pad=6)

    handles = [
        Line2D([], [], marker="o", ls="", mfc="white", mec=TEAL, mew=1.2, ms=5, label="관심 ($\\geq 10^3$)"),
        Line2D([], [], marker="o", ls="", mfc=VERM, mec="white", ms=5.5, label="경계 ($\\geq 10^4$)"),
    ]
    ax2.legend(handles=handles, frameon=False, loc="lower right", handletextpad=0.3)

    save_pub(fig, "fig2_spatial")


def make_fig3_models_shap():
    """Fig 3: (a) 2022-24 개발 프론티어, (b) 전체 모형 계열 비교, (c) 지점별 TreeSHAP."""
    apply_ijcai_ko_style()
    frontier = pd.read_csv(OUT_TABLES / "threshold_frontier_dev22_24.csv")
    dl_cmp = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")
    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.75))
    gs = gridspec.GridSpec(1, 3, width_ratios=[0.90, 1.24, 1.06], wspace=0.62)

    # (a) 개발 프론티어
    ax1 = fig.add_subplot(gs[0])
    dev_dl = dl_cmp[dl_cmp["split"] == "Dev_2022_2024"].set_index("model")
    dev_k16 = k16_cls[k16_cls["split"] == "Dev_2022_2024"].set_index("feature_set")

    ax1.plot(100 * frontier["high_FPR"], 100 * frontier["new_high_onset_recall"], color=TEAL, lw=1.5, zorder=2)
    ax1.scatter(100 * frontier["high_FPR"], 100 * frontier["new_high_onset_recall"], s=14, color=TEAL, zorder=3)
    ax1.axhline(100 * dev_dl.loc["B0_Persistence", "new_high_onset_recall"], color=REF, lw=0.8, ls="--")

    b0_x, b0_y = 100 * dev_dl.loc["B0_Persistence", "high_FPR"], 100 * dev_dl.loc["B0_Persistence", "new_high_onset_recall"]
    k_x, k_y = 100 * dev_k16.loc["Master_Top20_WithK16", "high_FPR"], 100 * dev_k16.loc["Master_Top20_WithK16", "new_high_onset_recall"]
    t_x, t_y = 100 * dev_dl.loc["Ens_Top15_Pruned", "high_FPR"], 100 * dev_dl.loc["Ens_Top15_Pruned", "new_high_onset_recall"]

    ax1.scatter(b0_x, b0_y, s=42, marker="s", color=MUTED, edgecolor="white", lw=0.6, zorder=5)
    ax1.scatter(k_x, k_y, s=44, marker="D", color=BLUE, edgecolor="white", lw=0.6, zorder=5)
    ax1.scatter(t_x, t_y, s=46, marker="o", color=VERM, edgecolor="white", lw=0.6, zorder=5)

    ax1.annotate("최근값 유지", (b0_x, b0_y), xytext=(0, -12), textcoords="offset points", fontsize=7.0, ha="center")
    ax1.annotate("수질DB 결합", (k_x, k_y), xytext=(-2, 9), textcoords="offset points", fontsize=7.0, ha="left")
    ax1.annotate("15변수 선별", (t_x, t_y), xytext=(-8, 0), textcoords="offset points", fontsize=7.0, ha="right", va="center")

    ax1.set_xlim(-0.5, 11.5)
    ax1.set_ylim(-4, 82)
    ax1.set_xlabel("경계 오탐률 FPR (%)")
    ax1.set_ylabel("신규 진입 재현율 (%)")
    ax1.set_title("(a) 개발 프론티어 (2022–24)", loc="left", pad=6)

    # (b) 전체 모형 계열 비교 (2022-25)
    ax2 = fig.add_subplot(gs[1])
    roll = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"].set_index("model")
    rk16 = k16_cls[k16_cls["split"] == "Rolling_2022_2025"].set_index("feature_set")

    rows_b = [
        ("최근값 유지", roll.loc["B0_Persistence", "pooled_macro_f1"], "2/13", 4, MUTED),
        ("로지스틱", roll.loc["B2_Logistic", "pooled_macro_f1"], "1/13", 3, MUTED),
        ("GRU (4주)", roll.loc["DL_GRU", "pooled_macro_f1"], "1/13", 1, PURP),
        ("LSTM (4주)", roll.loc["DL_LSTM", "pooled_macro_f1"], "2/13", 2, PURP),
        ("1D-CNN (4주)", roll.loc["DL_1DCNN", "pooled_macro_f1"], "5/13", 0, PURP),
        ("LightGBM", roll.loc["LGBM_Core38", "pooled_macro_f1"], "4/13", 2, TEAL),
        ("XGBoost", roll.loc["XGB_Core38", "pooled_macro_f1"], "4/13", 3, TEAL),
        ("선별 앙상블(15)", roll.loc["Ens_Top15_Pruned", "pooled_macro_f1"], "10/13", 0, VERM),
        ("수질DB 결합(20)", rk16.loc["Master_Top20_WithK16", "pooled_macro_f1"], "7/13", 1, BLUE),
    ]
    for i, (lbl, f1, hit, fat, col) in enumerate(rows_b):
        ax2.plot([0.50, f1], [i, i], color=AXIS, lw=0.9, zorder=1)
        ax2.scatter(f1, i, s=36, color=col, edgecolor="white", lw=0.5, zorder=3)
        ax2.text(f1 + 0.012, i, f"{f1:.3f} ({hit}, {fat})", va="center", fontsize=6.9)

    ax2.axvline(roll.loc["B0_Persistence", "pooled_macro_f1"], color=REF, lw=0.7, ls=":")
    ax2.set_yticks(range(len(rows_b)))
    ax2.set_yticklabels([r[0] for r in rows_b], fontsize=7.4)
    ax2.set_xlim(0.50, 1.03)
    ax2.set_xlabel("Macro-F1 (신규적중, 치명미탐)")
    ax2.set_title("(b) 2022–25 모형 비교", loc="left", pad=6)

    # (c) 지점별 TreeSHAP
    ax3 = fig.add_subplot(gs[2])
    feat_ko = {
        "log_cells_last": "직전 세포수",
        "air_temp_21d_mean": "3주 평균기온",
        "log_cells_회남": "회남 세포수",
        "log_inflow_7d": "7일 댐 유입량",
        "air_water_grad": "기온-수온 차",
        "log_cells_문의": "문의 세포수",
        "sunshine_7d": "7일 일조시간",
        "upstream_gap": "상류 농도차",
    }
    full_shap = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv")
    shap_plot = pd.concat([full_shap.head(7), full_shap[full_shap["feature"] == "upstream_gap"]], ignore_index=True).iloc[::-1].reset_index(drop=True)

    for i, r in shap_plot.iterrows():
        vals = [r["mean_abs_shap_회남"], r["mean_abs_shap_문의"], r["mean_abs_shap_추동"]]
        ax3.plot([min(vals), max(vals)], [i, i], color=AXIS, lw=1.0, zorder=1)
        ax3.scatter(r["mean_abs_shap_회남"], i, s=26, color=VERM, edgecolor="white", lw=0.4, zorder=3)
        ax3.scatter(r["mean_abs_shap_문의"], i, s=26, color=TEAL, edgecolor="white", lw=0.4, zorder=3)
        ax3.scatter(r["mean_abs_shap_추동"], i, s=26, color=BLUE, edgecolor="white", lw=0.4, zorder=3)

    ax3.set_yticks(range(len(shap_plot)))
    ax3.set_yticklabels([feat_ko.get(f, f) for f in shap_plot["feature"]], fontsize=7.5)
    ax3.set_xlabel("평균 |SHAP| (경계 클래스)")
    ax3.set_xlim(0, 0.62)
    ax3.set_title("(c) 지점별 핵심 요인", loc="left", pad=6)
    h3 = [
        Line2D([], [], marker="o", ls="", color=VERM, ms=4.5, label="회남"),
        Line2D([], [], marker="o", ls="", color=TEAL, ms=4.5, label="문의"),
        Line2D([], [], marker="o", ls="", color=BLUE, ms=4.5, label="추동"),
    ]
    ax3.legend(handles=h3, frameon=False, loc="lower right", handletextpad=0.25, borderaxespad=0.2)

    save_pub(fig, "fig3_models_shap")


def make_fig4_regression():
    """Fig 4: (a) 7일 세포수 회귀, (b) 추동 7일 Chl-a 영양염 결합 효과 (사족 제거)."""
    apply_ijcai_ko_style()
    oof_c = pd.read_csv(CACHE_8TB / "oof_reg_cells_2022_2025.csv")
    k16_r = pd.read_csv(OUT_TABLES / "k16_nutrient_regression_benchmark.csv")
    reg_b = pd.read_csv(OUT_TABLES / "auxiliary_regression_benchmark.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.6))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.05, 1.12], wspace=0.38)

    ax1 = fig.add_subplot(gs[0])
    for s in SITES:
        g = oof_c[oof_c["site_id"] == s]
        ax1.scatter(g["log_target_cells"], g["pred_Ensemble"], s=18, color=SITE_COL[s], alpha=0.75, edgecolor="white", lw=0.3, label=s)
    ax1.plot([0, 12.5], [0, 12.5], color=REF, lw=0.9, ls="--")
    th = np.log1p(10000)
    ax1.axvline(th, color=AXIS, lw=0.7, ls=":")
    ax1.axhline(th, color=AXIS, lw=0.7, ls=":")

    ch = reg_b[(reg_b["target"] == "log1p_cells") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "AQUA_I_Ensemble")].iloc[0]
    b0 = reg_b[(reg_b["target"] == "log1p_cells") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "B0_Persistence")].iloc[0]
    ax1.text(0.4, 11.7, f"추동: $R^2={ch['R2']:.3f},\\ \\rho={ch['Spearman_r']:.3f}$\n(기준선: $R^2={b0['R2']:.3f}$)", fontsize=7.5, va="top")

    ax1.set_xlim(0, 12.5)
    ax1.set_ylim(0, 12.5)
    ax1.set_xlabel("실측 $\\log(1 + \\mathrm{cells/mL})$")
    ax1.set_ylabel("7일 예측 $\\log(1 + \\mathrm{cells/mL})$")
    ax1.set_title("(a) 유해남조류 7일 회귀", loc="left", pad=6)
    ax1.legend(frameon=False, loc="lower right", handletextpad=0.25)

    ax2 = fig.add_subplot(gs[1])
    c_b0 = reg_b[(reg_b["target"] == "chla_mg_m3") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "B0_Persistence")].iloc[0]
    c_no = k16_r[(k16_r["target"] == "chla_mg_m3") & (k16_r["scope"] == "Chudong_추동_2022_2025") & (k16_r["feature_set"] == "No_K16_Top15")].iloc[0]
    c_wk = k16_r[(k16_r["target"] == "chla_mg_m3") & (k16_r["scope"] == "Chudong_추동_2022_2025") & (k16_r["feature_set"] == "With_K16_Nutrients")].iloc[0]

    specs = [
        ("최근값 유지", c_b0["RMSE"], c_b0["R2"], c_b0["Spearman_r"], MUTED),
        ("기상·수문", c_no["RMSE"], c_no["R2"], c_no["Spearman_r"], TEAL),
        ("+ 수질DB 영양염", c_wk["RMSE"], c_wk["R2"], c_wk["Spearman_r"], BLUE),
    ]
    ax2.axvspan(2.44, 2.72, color=FILL, zorder=0)

    for i, (lbl, rmse, r2, rho, col) in enumerate(specs):
        ax2.plot([2.0, rmse], [i, i], color=AXIS, lw=1.1, zorder=1)
        ax2.scatter(rmse, i, s=48, color=col, edgecolor="white", lw=0.6, zorder=3)
        ax2.text(rmse + 0.16, i, f"{rmse:.2f} ($R^2={r2:+.2f},\\ \\rho={rho:.2f}$)", va="center", fontsize=7.4)

    ax2.set_yticks(range(len(specs)))
    ax2.set_yticklabels([s[0] for s in specs], fontsize=7.8)
    ax2.set_xlim(2.0, 12.2)
    ax2.set_ylim(-0.5, 2.55)
    ax2.set_xlabel("추동 7일 Chl-$a$ RMSE (mg/m$^3$)")
    ax2.set_title("(b) 수질DB 결합 시 추동 Chl-$a$ 개선", loc="left", pad=6)

    save_pub(fig, "fig4_regression")


def make_fig5_biogeochem_sludge():
    """Fig 5: (a) 여름 수직성층, (b) 심층 DO & N:P (사족 글씨 제거), (c) 15년 실측 슬러지 급증."""
    apply_ijcai_ko_style()
    full = pd.read_csv(CACHE_8TB / "weekly_master_with_k16.csv")
    sludge_raw = pd.read_csv("/mnt/archive/home/beomdo/raw/aqua-i/extra_sources/kwater_daecheong_sludge_2012_2026.csv")
    sludge_raw["procqty"] = pd.to_numeric(sludge_raw["procqty"], errors="coerce")
    sludge_raw["month"] = pd.to_numeric(sludge_raw["sludgePrcsDe"].astype(str).str[4:6], errors="coerce")

    summer = full[full["target_band"].notna() & full["month"].between(6, 10)].copy()

    fig = plt.figure(figsize=(TEXT_W, 2.65))
    gs = gridspec.GridSpec(1, 3, width_ratios=[0.98, 0.98, 1.24], wspace=0.46)
    rng = np.random.default_rng(42)

    # (a) 여름 수직 열성층 ΔT
    ax1 = fig.add_subplot(gs[0])
    for i, s in enumerate(SITES):
        v = summer.loc[summer["site_id"] == s, "k16_strat_dt"].dropna().to_numpy()
        jitter = rng.uniform(-0.14, 0.14, size=len(v))
        ax1.scatter(i - 0.12 + jitter, v, s=9, color=SITE_COL[s], alpha=0.45, edgecolors="none", zorder=2)
        q25, q50, q75 = np.percentile(v, [25, 50, 75])
        ax1.plot([i + 0.18, i + 0.18], [q25, q75], color=INK, lw=1.4, zorder=3)
        ax1.scatter(i + 0.18, q50, s=36, marker="D", facecolors="white", edgecolors=INK, lw=1.0, zorder=4)
        ax1.text(i + 0.18, q75 + 0.9, f"{q50:.1f}", ha="center", fontsize=7.4)

    ax1.set_xticks(range(3))
    ax1.set_xticklabels(SITES)
    ax1.set_ylabel("여름 수온차 $\\Delta T$ ($^\\circ$C)")
    ax1.set_ylim(-1, 21)
    ax1.set_title("(a) 수직 열성층", loc="left", pad=6)

    # (b) 심층 최저 DO & N:P 비 (깔끔한 회색 음영 + 점선만, 내부 사족 텍스트 제거!)
    ax2 = fig.add_subplot(gs[1])
    ax2.axhspan(0, 4.0, color=FILL, zorder=0)
    ax2.axhline(4.0, color=REF, lw=0.75, ls="--")

    for i, s in enumerate(SITES):
        v = summer.loc[summer["site_id"] == s, "k16_bottom_do"].dropna().to_numpy()
        npr = summer.loc[summer["site_id"] == s, "k16_np_ratio"].median()
        jitter = rng.uniform(-0.14, 0.14, size=len(v))
        ax2.scatter(i - 0.12 + jitter, v, s=9, color=SITE_COL[s], alpha=0.45, edgecolors="none", zorder=2)
        q25, q50, q75 = np.percentile(v, [25, 50, 75])
        ax2.plot([i + 0.18, i + 0.18], [q25, q75], color=INK, lw=1.4, zorder=3)
        ax2.scatter(i + 0.18, q50, s=36, marker="D", facecolors="white", edgecolors=INK, lw=1.0, zorder=4)
        ax2.text(i, 12.1, f"N:P {npr:.0f}", ha="center", fontsize=7.3)

    ax2.set_xticks(range(3))
    ax2.set_xticklabels(SITES)
    ax2.set_ylabel("심층 용존산소 DO (mg/L)")
    ax2.set_ylim(0, 13.5)
    ax2.set_title("(b) 심층 DO 및 N:P 비", loc="left", pad=6)

    # (c) 15년 실측 슬러지 급증
    ax3 = fig.add_subplot(gs[2])
    plants = [("A060", "천안정수장\n(대청취수)"), ("A061", "청주정수장\n(현도취수)")]
    pos_map = []
    for p_idx, (fc, pname) in enumerate(plants):
        sub = sludge_raw[sludge_raw["_fcode"] == fc]
        w_vals = sub[sub["month"].isin([12, 1, 2, 3])]["procqty"].dropna().to_numpy()
        b_vals = sub[sub["month"].isin([7, 8, 9, 10])]["procqty"].dropna().to_numpy()

        x_w = p_idx * 2.2 + 0.0
        x_b = p_idx * 2.2 + 0.85
        for xv, vals, col in [(x_w, w_vals, MUTED), (x_b, b_vals, VERM)]:
            jit = rng.uniform(-0.14, 0.14, size=len(vals))
            ax3.scatter(xv + jit, vals, s=8, color=col, alpha=0.38, edgecolors="none", zorder=2)
            q25, q50, q75 = np.percentile(vals, [25, 50, 75])
            ax3.plot([xv + 0.25, xv + 0.25], [q25, q75], color=INK, lw=1.4, zorder=3)
            ax3.scatter(xv + 0.25, q50, s=34, marker="D", facecolors="white", edgecolors=INK, lw=1.0, zorder=4)
        pct = 100.0 * (b_vals.mean() - w_vals.mean()) / w_vals.mean()
        if p_idx == 0:
            ax3.annotate(
                f"+{pct:.0f}%",
                xy=(x_b + 0.25, np.percentile(b_vals, 75) + 40),
                xytext=(x_w + 0.15, 1340),
                ha="center", fontsize=7.6,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6),
            )
        else:
            ax3.annotate(
                f"+{pct:.0f}%",
                xy=(x_b + 0.25, np.percentile(b_vals, 75) + 40),
                xytext=(x_b + 0.20, 1140),
                ha="center", fontsize=7.6,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6),
            )
        pos_map.append(((x_w + x_b) / 2 + 0.12, pname))

    ax3.set_xticks([p[0] for p in pos_map])
    ax3.set_xticklabels([p[1] for p in pos_map])
    ax3.set_xlim(-0.5, 3.65)
    ax3.set_ylim(0, 1780)
    ax3.set_ylabel("월 슬러지 케이크 (톤)")
    ax3.set_title("(c) 대청수계 15년 슬러지", loc="left", pad=6)
    h3 = [
        Line2D([], [], marker="o", ls="", color=MUTED, ms=4.5, label="겨울 (12–3월)"),
        Line2D([], [], marker="o", ls="", color=VERM, ms=4.5, label="녹조기 (7–10월)"),
        Line2D([], [], marker="D", ls="", mfc="white", mec=INK, ms=4.5, label="중앙값, IQR"),
    ]
    ax3.legend(handles=h3, frameon=False, loc="upper right", handletextpad=0.25, fontsize=7.0)

    save_pub(fig, "fig5_biogeochem_sludge")


def main():
    make_fig1_overview()
    make_fig2_spatial()
    make_fig3_models_shap()
    make_fig4_regression()
    make_fig5_biogeochem_sludge()
    print("ALL 5 KOREAN IJCAI-STYLE FIGURES GENERATED!")


if __name__ == "__main__":
    main()
