"""11 | Publication-Grade IJCAI / Nature Water Figure Suite (Zero AI-Slop).

Directly follows the IJCAI 2027 Paper 5 visual standard:
- Exact print width (TEXT_W = 7.0 in, 2-column full width), 9pt/8pt STIX serif typography
- Pure ink text (#0b0b0b) — color reserved strictly for data marks
- Ultra-thin warm gray spines (#b9b8b2, 0.6pt), no top/right spines, no heavy grids
- No SaaS cards, no colored text, no internal experiment codes (B0/M3/K16/K18)
- Direct inline annotations, strip+IQR/diamond overlays, both vector PDF and 300-dpi PNG
"""

from __future__ import annotations

from pathlib import Path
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

# Exact IJCAI Paper 5 validated palette & neutral ink system
TEXT_W = 7.0  # inches (2-column \textwidth)
VERM = "#d95f02"   # primary warm accent (Hoenam / Warning / Bloom)
TEAL = "#1b9e77"   # primary cool accent (Selected model / Munui)
BLUE = "#2a78d6"   # secondary cool accent (Chudong / NIER depth)
PURP = "#7570b3"   # neural baseline accent
INK = "#0b0b0b"    # all text
MUTED = "#52514e"  # secondary lines / subtle labels
REF = "#8a8984"    # reference lines
AXIS = "#b9b8b2"   # thin spines & ticks
FILL = "#f1f0eb"   # restrained neutral band

SITE_COL = {"회남": VERM, "문의": TEAL, "추동": BLUE}
SITE_EN = {"회남": "Hoenam", "문의": "Munui", "추동": "Chudong"}

QMAP_SEQ = LinearSegmentedColormap.from_list("ink_warm", ["#f7f6f2", "#d8d5cc", "#8c897f", "#2b2a27"])


def apply_ijcai_style():
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["STIXGeneral", "DejaVu Serif", "Times New Roman"],
            "mathtext.fontset": "stix",
            "font.size": 8.8,
            "axes.labelsize": 8.8,
            "axes.titlesize": 9.0,
            "axes.titleweight": "normal",
            "legend.fontsize": 7.8,
            "xtick.labelsize": 8.0,
            "ytick.labelsize": 8.0,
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
    """Fig 1 (7.0 x 2.55 in): (a) Causal forecasting setup, (b) Downstream risk jump, (c) Onset detection vs persistence."""
    apply_ijcai_style()
    risk = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")
    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")
    dl_cmp = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.55))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.35, 0.95, 1.0], wspace=0.36)

    # --- (a) Minimal technical schematic (styled after paper5_w56_fig1a) ---
    ax = fig.add_subplot(gs[0])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.4)
    ax.axis("off")
    ax.set_title("(a) Leak-free weekly setup", loc="left", pad=6)

    # Top timeline bar
    ax.plot([0.3, 9.7], [5.3, 5.3], color=INK, lw=0.9)
    ax.plot([5.8, 5.8], [0.5, 5.7], color=MUTED, lw=0.75, ls="--")
    ax.text(5.8, 5.95, "issue Mon 00:00", ha="center", fontsize=7.6)

    # Causal windows
    ax.plot([0.3, 5.2], [5.3, 5.3], color=TEAL, lw=2.4)
    ax.text(2.6, 5.62, "inputs ($t{-}21..t{-}2$ d)", ha="center", fontsize=7.3)
    ax.plot([6.5, 9.7], [5.3, 5.3], color=VERM, lw=2.4)
    ax.text(8.15, 5.62, "target ($t{+}7$ d)", ha="center", fontsize=7.3)

    # Reservoir spatial flow (3 clean nodes, zero SaaS cards)
    nodes = [(0.9, 4.15, "Hoenam", VERM), (2.75, 4.15, "Munui", TEAL), (4.6, 4.15, "Chudong", BLUE)]
    ax.plot([0.9, 4.6], [4.15, 4.15], color=AXIS, lw=1.2, zorder=1)
    for nx, ny, lbl, col in nodes:
        ax.scatter(nx, ny, s=34, color=col, edgecolor="white", lw=0.6, zorder=3)
        ax.text(nx, ny - 0.50, lbl, ha="center", fontsize=7.1)
    ax.annotate("", xy=(2.35, 4.15), xytext=(1.3, 4.15), arrowprops=dict(arrowstyle="-|>", lw=0.8, color=MUTED))
    ax.annotate("", xy=(4.2, 4.15), xytext=(3.15, 4.15), arrowprops=dict(arrowstyle="-|>", lw=0.8, color=MUTED))
    ax.text(2.75, 4.66, "upstream cascade", ha="center", fontsize=7.2, style="italic")

    # Input streams feeding predictor box
    streams = [(2.68, "weather & dam"), (1.88, "NIER depth ($\\Delta T$)"), (1.08, "counts & age")]
    for sy, stxt in streams:
        ax.text(0.2, sy, stxt, ha="left", va="center", fontsize=7.0)
        ax.annotate("", xy=(6.05, sy), xytext=(4.85, sy), arrowprops=dict(arrowstyle="-|>", lw=0.7, color=TEAL))

    # Clean predictor rectangle on right
    pred_box = mpatches.FancyBboxPatch((6.25, 1.55), 3.45, 2.35, boxstyle="round,pad=0.12,rounding_size=0.15",
                                       facecolor=FILL, edgecolor=INK, lw=0.8)
    ax.add_patch(pred_box)
    ax.text(7.98, 3.22, "Pruned GBDT", ha="center", fontsize=7.8)
    ax.text(7.98, 2.58, "+ TreeSHAP", ha="center", fontsize=7.6)
    ax.text(7.98, 1.92, "Annex 4 guide", ha="center", fontsize=7.2, style="italic")

    ax.text(7.98, 0.80, "2026 frozen\nas blind test", ha="center", va="center", fontsize=7.0)

    # --- (b) Conditional onset jump at Chudong intake ---
    ax2 = fig.add_subplot(gs[1])
    sub_w = risk[(risk["source_site"] == "회남") & (risk["target_site"] == "추동") & (risk["threshold"].str.contains("1,000"))].iloc[0]
    sub_h = risk[(risk["source_site"] == "회남") & (risk["target_site"] == "추동") & (risk["threshold"].str.contains("10,000"))].iloc[0]

    lo_vals = np.array([100 * sub_w["prob_given_src_low"], 100 * sub_h["prob_given_src_low"]])
    hi_vals = np.array([100 * sub_w["prob_given_src_high"], 100 * sub_h["prob_given_src_high"]])

    for yi, lv, hv, rr, cnt in [
        (1.0, lo_vals[0], hi_vals[0], sub_w["risk_ratio"], f"{int(sub_w['onset_given_src_high'])}/{int(sub_w['n_src_high'])}"),
        (0.0, lo_vals[1], hi_vals[1], sub_h["risk_ratio"], f"{int(sub_h['onset_given_src_high'])}/{int(sub_h['n_src_high'])}"),
    ]:
        ax2.plot([lv, hv], [yi, yi], color=INK, lw=1.3, zorder=2)
        ax2.scatter(lv, yi, s=36, facecolors="white", edgecolors=INK, lw=1.0, zorder=3)
        ax2.scatter(hv, yi, s=44, color=VERM, edgecolors="white", lw=0.6, zorder=4)
        ax2.text((lv + hv) / 2, yi + 0.16, f"${rr:.1f}\\times$ ({cnt})", ha="center", fontsize=7.7)

    ax2.set_yticks([0.0, 1.0])
    ax2.set_yticklabels(["Warning\n($\\geq 10^4$)", "Watch\n($\\geq 10^3$)"])
    ax2.set_xlim(-2, 46)
    ax2.set_ylim(-0.55, 1.55)
    ax2.set_xlabel("Next-week Chudong onset (%)")
    ax2.set_title("(b) Hoenam-led risk jump", loc="left", pad=6)
    h_b = [
        Line2D([], [], marker="o", ls="", mfc="white", mec=INK, mew=1.0, ms=5, label="Hoenam below"),
        Line2D([], [], marker="o", ls="", mfc=VERM, mec="white", ms=5.5, label="Hoenam above"),
    ]
    ax2.legend(handles=h_b, frameon=False, loc="lower right", fontsize=7.1, handletextpad=0.25, borderaxespad=0.15)

    # --- (c) New high-onset hits & false alarm reduction (2022-2025) ---
    ax3 = fig.add_subplot(gs[2])
    r_dl = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"].set_index("model")
    r_k16 = k16_cls[k16_cls["split"] == "Rolling_2022_2025"].set_index("feature_set")

    pts = [
        ("Persistence", 100 * r_dl.loc["B0_Persistence", "high_FPR"], 100 * r_dl.loc["B0_Persistence", "new_high_onset_recall"], MUTED, "s", (-2, -13), "left"),
        ("1D-CNN", 100 * r_dl.loc["DL_1DCNN", "high_FPR"], 100 * r_dl.loc["DL_1DCNN", "new_high_onset_recall"], PURP, "^", (6, -3), "left"),
        ("Selected\n+ NIER", 100 * r_k16.loc["Master_Top20_WithK16", "high_FPR"], 100 * r_k16.loc["Master_Top20_WithK16", "new_high_onset_recall"], BLUE, "D", (6, -2), "left"),
        ("High-recall\n(15 vars)", 100 * r_dl.loc["Ens_Top15_Pruned", "high_FPR"], 100 * r_dl.loc["Ens_Top15_Pruned", "new_high_onset_recall"], TEAL, "o", (-6, 5), "right"),
    ]
    ax3.axhline(100 * r_dl.loc["B0_Persistence", "new_high_onset_recall"], color=REF, lw=0.8, ls="--")
    ax3.axvline(100 * r_dl.loc["B0_Persistence", "high_FPR"], color=REF, lw=0.8, ls=":")
    for lbl, x_v, y_v, col, mk, (dx, dy), ha in pts:
        ax3.scatter(x_v, y_v, s=46, marker=mk, color=col, edgecolor="white", lw=0.6, zorder=4)
        ax3.annotate(lbl, (x_v, y_v), xytext=(dx, dy), textcoords="offset points", fontsize=7.5, ha=ha, va="center")

    ax3.set_xlim(0, 12.2)
    ax3.set_ylim(0, 95)
    ax3.set_xlabel("High-alert FPR (%)")
    ax3.set_ylabel("New onset recall (%)")
    ax3.set_title("(c) Onset vs. false alarms", loc="left", pad=6)

    save_pub(fig, "fig1_overview")


def make_fig2_spatial():
    """Fig 2 (7.0 x 2.55 in): (a) Lag-1 cross-correlation heatmap, (b) Directional Risk Ratio asymmetry."""
    apply_ijcai_style()
    corr = pd.read_csv(OUT_TABLES / "spatial_leadlag_corr.csv")
    risk = pd.read_csv(OUT_TABLES / "spatial_conditional_risk.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.55))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.0, 1.25], wspace=0.78)

    # (a) Neutral single-hue sequential heatmap
    ax1 = fig.add_subplot(gs[0])
    l1 = corr[corr["lag_weeks"] == 1].pivot(index="source_site", columns="target_site", values="spearman_rho").loc[SITES, SITES]
    l0 = corr[corr["lag_weeks"] == 0].pivot(index="source_site", columns="target_site", values="spearman_rho").loc[SITES, SITES]

    im = ax1.imshow(l1.values, cmap=QMAP_SEQ, vmin=0.50, vmax=0.92)
    en_labels = [SITE_EN[s] for s in SITES]
    ax1.set_xticks(range(3))
    ax1.set_yticks(range(3))
    ax1.set_xticklabels(en_labels)
    ax1.set_yticklabels(en_labels)
    ax1.set_xlabel("Target site at $t{+}1$ wk")
    ax1.set_ylabel("Source site at $t$")
    ax1.set_title("(a) Lag-1 Spearman $\\rho_1$ (and $\\rho_0$)", loc="left", pad=6)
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

    # (b) Log-scale directional Risk Ratio Cleveland dot plot (Watch vs Warning)
    ax2 = fig.add_subplot(gs[1])
    pairs = [
        ("회남", "추동", "Hoenam $\\to$ Chudong"),
        ("문의", "추동", "Munui $\\to$ Chudong"),
        ("회남", "문의", "Hoenam $\\to$ Munui"),
        ("문의", "회남", "Munui $\\to$ Hoenam"),
        ("추동", "문의", "Chudong $\\to$ Munui"),
        ("추동", "회남", "Chudong $\\to$ Hoenam"),
    ]
    w_map = risk[risk["threshold"].str.contains("1,000")].set_index(["source_site", "target_site"])
    h_map = risk[risk["threshold"].str.contains("10,000")].set_index(["source_site", "target_site"])

    ax2.axvline(1.0, color=REF, lw=0.8, ls="--")
    ax2.axhspan(2.5, 5.5, color=FILL, zorder=0)
    ax2.text(1.12, 5.42, "downstream", ha="left", va="top", fontsize=7.2, style="italic", color=MUTED)
    ax2.text(1.12, 2.38, "upstream", ha="left", va="top", fontsize=7.2, style="italic", color=MUTED)

    for idx, (src, dst, lbl) in enumerate(reversed(pairs)):
        rw = float(w_map.loc[(src, dst), "risk_ratio"])
        rh = float(h_map.loc[(src, dst), "risk_ratio"])
        ax2.plot([1.0, max(rw, rh)], [idx, idx], color=AXIS, lw=0.9, zorder=1)
        ax2.scatter(rw, idx, s=34, facecolors="white", edgecolors=TEAL, lw=1.2, zorder=3)
        ax2.scatter(rh, idx, s=40, color=VERM, edgecolors="white", lw=0.5, zorder=4)
        if src == "회남" and dst == "추동":
            ax2.text(rh * 1.15, idx, f"{rh:.1f}$\\times$", va="center", fontsize=7.5)

    ax2.set_xscale("log")
    ax2.set_xlim(0.85, 115)
    ax2.set_yticks(range(len(pairs)))
    ax2.set_yticklabels([p[2] for p in reversed(pairs)], fontsize=7.8)
    ax2.set_xlabel("Conditional onset risk ratio (log scale)")
    ax2.set_title("(b) Downstream vs. upstream asymmetry", loc="left", pad=6)

    handles = [
        Line2D([], [], marker="o", ls="", mfc="white", mec=TEAL, mew=1.2, ms=5, label="Watch ($\\geq 10^3$)"),
        Line2D([], [], marker="o", ls="", mfc=VERM, mec="white", ms=5.5, label="Warning ($\\geq 10^4$)"),
    ]
    ax2.legend(handles=handles, frameon=False, loc="lower right", handletextpad=0.3)

    save_pub(fig, "fig2_spatial")


def make_fig3_models_shap():
    """Fig 3 (7.0 x 2.75 in): (a) Frontier curve, (b) Full model families (GBDT vs DL), (c) Site-differentiated TreeSHAP."""
    apply_ijcai_style()
    frontier = pd.read_csv(OUT_TABLES / "threshold_frontier_dev22_24.csv")
    dl_cmp = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")
    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")
    shap_imp = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv").head(8).iloc[::-1]

    fig = plt.figure(figsize=(TEXT_W, 2.75))
    gs = gridspec.GridSpec(1, 3, width_ratios=[0.92, 1.15, 1.10], wspace=0.58)

    # --- (a) Dev 2022-2024 decision frontier ---
    ax1 = fig.add_subplot(gs[0])
    dev_dl = dl_cmp[dl_cmp["split"] == "Dev_2022_2024"].set_index("model")
    dev_k16 = k16_cls[k16_cls["split"] == "Dev_2022_2024"].set_index("feature_set")

    ax1.plot(100 * frontier["high_FPR"], 100 * frontier["new_high_onset_recall"], color=TEAL, lw=1.5, zorder=2)
    ax1.scatter(100 * frontier["high_FPR"], 100 * frontier["new_high_onset_recall"], s=14, color=TEAL, zorder=3)
    ax1.axhline(100 * dev_dl.loc["B0_Persistence", "new_high_onset_recall"], color=REF, lw=0.8, ls="--")

    # Key operating points
    b0_x, b0_y = 100 * dev_dl.loc["B0_Persistence", "high_FPR"], 100 * dev_dl.loc["B0_Persistence", "new_high_onset_recall"]
    k_x, k_y = 100 * dev_k16.loc["Master_Top20_WithK16", "high_FPR"], 100 * dev_k16.loc["Master_Top20_WithK16", "new_high_onset_recall"]
    t_x, t_y = 100 * dev_dl.loc["Ens_Top15_Pruned", "high_FPR"], 100 * dev_dl.loc["Ens_Top15_Pruned", "new_high_onset_recall"]

    ax1.scatter(b0_x, b0_y, s=42, marker="s", color=MUTED, edgecolor="white", lw=0.6, zorder=5)
    ax1.scatter(k_x, k_y, s=44, marker="D", color=BLUE, edgecolor="white", lw=0.6, zorder=5)
    ax1.scatter(t_x, t_y, s=46, marker="o", color=VERM, edgecolor="white", lw=0.6, zorder=5)

    ax1.annotate("Persistence (2/9)", (b0_x, b0_y), xytext=(0, -12), textcoords="offset points", fontsize=7.1, ha="center")
    ax1.annotate("+NIER\n(4/9, 3.3%)", (k_x, k_y), xytext=(-2, 10), textcoords="offset points", fontsize=7.1, ha="left")
    ax1.annotate("15-var\n(6/9)", (t_x, t_y), xytext=(-8, 0), textcoords="offset points", fontsize=7.1, ha="right", va="center")

    ax1.set_xlim(-0.5, 11.5)
    ax1.set_ylim(-4, 82)
    ax1.set_xlabel("High-alert FPR (%)")
    ax1.set_ylabel("New onset recall (%)")
    ax1.set_title("(a) Dev frontier (2022–24)", loc="left", pad=6)

    # --- (b) Full model families (Rolling 2022-2025) ---
    ax2 = fig.add_subplot(gs[1])
    roll = dl_cmp[dl_cmp["split"] == "Rolling_2022_2025"].set_index("model")
    rk16 = k16_cls[k16_cls["split"] == "Rolling_2022_2025"].set_index("feature_set")

    rows_b = [
        ("Persistence", roll.loc["B0_Persistence", "pooled_macro_f1"], "2/13", 4, MUTED),
        ("Logistic", roll.loc["B2_Logistic", "pooled_macro_f1"], "1/13", 3, MUTED),
        ("GRU (4w)", roll.loc["DL_GRU", "pooled_macro_f1"], "1/13", 1, PURP),
        ("LSTM (4w)", roll.loc["DL_LSTM", "pooled_macro_f1"], "2/13", 2, PURP),
        ("1D-CNN (4w)", roll.loc["DL_1DCNN", "pooled_macro_f1"], "5/13", 0, PURP),
        ("LightGBM", roll.loc["LGBM_Core38", "pooled_macro_f1"], "4/13", 2, TEAL),
        ("XGBoost", roll.loc["XGB_Core38", "pooled_macro_f1"], "4/13", 3, TEAL),
        ("GBDT (15 vars)", roll.loc["Ens_Top15_Pruned", "pooled_macro_f1"], "10/13", 0, VERM),
        ("GBDT+NIER (20)", rk16.loc["Master_Top20_WithK16", "pooled_macro_f1"], "7/13", 1, BLUE),
    ]
    for i, (lbl, f1, hit, fat, col) in enumerate(rows_b):
        ax2.plot([0.50, f1], [i, i], color=AXIS, lw=0.9, zorder=1)
        ax2.scatter(f1, i, s=36, color=col, edgecolor="white", lw=0.5, zorder=3)
        ax2.text(f1 + 0.012, i, f"{f1:.3f} ({hit}, {fat})", va="center", fontsize=6.9)

    ax2.axvline(roll.loc["B0_Persistence", "pooled_macro_f1"], color=REF, lw=0.7, ls=":")
    ax2.set_yticks(range(len(rows_b)))
    ax2.set_yticklabels([r[0] for r in rows_b], fontsize=7.5)
    ax2.set_xlim(0.50, 0.96)
    ax2.set_xlabel("Macro-F1 (onsets, fatal)")
    ax2.set_title("(b) Rolling 2022–25 models", loc="left", pad=6)

    # --- (c) Site-differentiated TreeSHAP (clean dot-range plot, zero chunky bars) ---
    ax3 = fig.add_subplot(gs[2])
    feat_en = {
        "log_cells_last": "last count",
        "air_temp_21d_mean": "21d air temp",
        "log_cells_회남": "Hoenam count",
        "log_inflow_7d": "7d dam inflow",
        "air_water_grad": "air−water ΔT",
        "log_cells_문의": "Munui count",
        "sunshine_7d": "7d sunshine",
        "wind_7d": "7d wind",
        "storage_pct_7d": "dam storage",
        "upstream_gap": "upstream gap",
    }
    # Ensure upstream_gap is included as row 0 for the spatial physics story
    top7 = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv").head(7)
    ug = pd.read_csv(OUT_TABLES / "shap_importance_by_site.csv")
    ug = ug[ug["feature"] == "upstream_gap"]
    shap_plot = pd.concat([top7, ug], ignore_index=True).iloc[::-1].reset_index(drop=True)

    for i, r in shap_plot.iterrows():
        vals = [r["mean_abs_shap_회남"], r["mean_abs_shap_문의"], r["mean_abs_shap_추동"]]
        ax3.plot([min(vals), max(vals)], [i, i], color=AXIS, lw=1.0, zorder=1)
        ax3.scatter(r["mean_abs_shap_회남"], i, s=26, color=VERM, edgecolor="white", lw=0.4, zorder=3)
        ax3.scatter(r["mean_abs_shap_문의"], i, s=26, color=TEAL, edgecolor="white", lw=0.4, zorder=3)
        ax3.scatter(r["mean_abs_shap_추동"], i, s=26, color=BLUE, edgecolor="white", lw=0.4, zorder=3)

    ax3.set_yticks(range(len(shap_plot)))
    ax3.set_yticklabels([feat_en.get(f, f) for f in shap_plot["feature"]], fontsize=7.6)
    ax3.set_xlabel("Mean |SHAP| (high class)")
    ax3.set_xlim(0, 0.62)
    ax3.set_title("(c) Site-specific SHAP", loc="left", pad=6)
    h3 = [
        Line2D([], [], marker="o", ls="", color=VERM, ms=4.5, label="Hoenam"),
        Line2D([], [], marker="o", ls="", color=TEAL, ms=4.5, label="Munui"),
        Line2D([], [], marker="o", ls="", color=BLUE, ms=4.5, label="Chudong"),
    ]
    ax3.legend(handles=h3, frameon=False, loc="lower right", handletextpad=0.25, borderaxespad=0.2)

    save_pub(fig, "fig3_models_shap")


def make_fig4_regression():
    """Fig 4 (7.0 x 2.65 in): (a) 7-day log(1+cells) parity, (b) Chudong 7-day Chl-a with vs without NIER nutrients."""
    apply_ijcai_style()
    oof_c = pd.read_csv(CACHE_8TB / "oof_reg_cells_2022_2025.csv")
    oof_a = pd.read_csv(CACHE_8TB / "oof_reg_chla_2022_2025.csv")
    k16_r = pd.read_csv(OUT_TABLES / "k16_nutrient_regression_benchmark.csv")
    reg_b = pd.read_csv(OUT_TABLES / "auxiliary_regression_benchmark.csv")

    fig = plt.figure(figsize=(TEXT_W, 2.65))
    gs = gridspec.GridSpec(1, 2, width_ratios=[1.05, 1.10], wspace=0.34)

    # (a) 7-day log1p(cells) parity
    ax1 = fig.add_subplot(gs[0])
    for s in SITES:
        g = oof_c[oof_c["site_id"] == s]
        ax1.scatter(g["log_target_cells"], g["pred_Ensemble"], s=18, color=SITE_COL[s], alpha=0.75, edgecolor="white", lw=0.3, label=SITE_EN[s])
    ax1.plot([0, 12.5], [0, 12.5], color=REF, lw=0.9, ls="--")
    th = np.log1p(10000)
    ax1.axvline(th, color=AXIS, lw=0.7, ls=":")
    ax1.axhline(th, color=AXIS, lw=0.7, ls=":")
    ax1.text(th + 0.18, 11.75, "$10^4$", fontsize=7.3, color=MUTED)

    ch = reg_b[(reg_b["target"] == "log1p_cells") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "AQUA_I_Ensemble")].iloc[0]
    b0 = reg_b[(reg_b["target"] == "log1p_cells") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "B0_Persistence")].iloc[0]
    ax1.text(0.4, 11.7, f"Chudong: $R^2={ch['R2']:.3f}$, $\\rho={ch['Spearman_r']:.3f}$\n(Persistence: $R^2={b0['R2']:.3f}$)", fontsize=7.6, va="top")

    ax1.set_xlim(0, 12.5)
    ax1.set_ylim(0, 12.5)
    ax1.set_xlabel("Observed $\\log(1 + \\mathrm{cells/mL})$")
    ax1.set_ylabel("7-day forecast $\\log(1 + \\mathrm{cells/mL})$")
    ax1.set_title("(a) 7-day cyanobacteria regression", loc="left", pad=6)
    ax1.legend(frameon=False, loc="lower right", handletextpad=0.25)

    # (b) Chudong 7-day Chl-a error reduction with NIER nutrients (dot-and-stem + inset note)
    ax2 = fig.add_subplot(gs[1])
    c_b0 = reg_b[(reg_b["target"] == "chla_mg_m3") & (reg_b["scope"] == "Chudong_추동_2022_2025") & (reg_b["model"] == "B0_Persistence")].iloc[0]
    c_no = k16_r[(k16_r["target"] == "chla_mg_m3") & (k16_r["scope"] == "Chudong_추동_2022_2025") & (k16_r["feature_set"] == "No_K16_Top15")].iloc[0]
    c_wk = k16_r[(k16_r["target"] == "chla_mg_m3") & (k16_r["scope"] == "Chudong_추동_2022_2025") & (k16_r["feature_set"] == "With_K16_Nutrients")].iloc[0]

    # Left-to-right comparison of Chudong RMSE (lower is better) with direct R2 & rho labels
    specs = [
        ("Persistence\n(7d ahead)", c_b0["RMSE"], c_b0["R2"], c_b0["Spearman_r"], MUTED),
        ("Weather+Dam\n(no nutrients)", c_no["RMSE"], c_no["R2"], c_no["Spearman_r"], TEAL),
        ("+ NIER depth\n& nutrients", c_wk["RMSE"], c_wk["R2"], c_wk["Spearman_r"], BLUE),
    ]
    ax2.axvspan(2.44, 2.72, color=FILL, zorder=0)
    ax2.text(2.86, 0.62, "Lee & Kim (2021)\nsame-day 10 vars\n(2.44–2.72)", fontsize=7.0, va="center", color=MUTED)

    for i, (lbl, rmse, r2, rho, col) in enumerate(specs):
        ax2.plot([2.0, rmse], [i, i], color=AXIS, lw=1.1, zorder=1)
        ax2.scatter(rmse, i, s=48, color=col, edgecolor="white", lw=0.6, zorder=3)
        ax2.text(rmse + 0.16, i, f"{rmse:.2f}  ($R^2={r2:+.2f},\\ \\rho={rho:.2f}$)", va="center", fontsize=7.4)

    ax2.set_yticks(range(len(specs)))
    ax2.set_yticklabels([s[0] for s in specs], fontsize=7.8)
    ax2.set_xlim(2.0, 11.8)
    ax2.set_ylim(-0.5, 2.55)
    ax2.set_xlabel("Chudong 7-day Chl-$a$ RMSE (mg/m$^3$, lower is better)")
    ax2.set_title("(b) Nutrient gain on Chudong Chl-$a$", loc="left", pad=6)

    save_pub(fig, "fig4_regression")


def make_fig5_biogeochem_sludge():
    """Fig 5 (7.0 x 2.65 in): (a) Strip+IQR vertical stratification, (b) Deep hypoxia & N:P, (c) 15-yr K-water sludge surge."""
    apply_ijcai_style()
    full = pd.read_csv(CACHE_8TB / "weekly_master_with_k16.csv")
    sludge_raw = pd.read_csv("/mnt/archive/home/beomdo/raw/aqua-i/extra_sources/kwater_daecheong_sludge_2012_2026.csv")
    sludge_raw["procqty"] = pd.to_numeric(sludge_raw["procqty"], errors="coerce")
    sludge_raw["month"] = pd.to_numeric(sludge_raw["sludgePrcsDe"].astype(str).str[4:6], errors="coerce")

    summer = full[full["target_band"].notna() & full["month"].between(6, 10)].copy()

    fig = plt.figure(figsize=(TEXT_W, 2.65))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.0, 1.0, 1.2], wspace=0.40)

    rng = np.random.default_rng(42)

    # --- (a) Real summer vertical thermal stratification ΔT (strip + IQR + median diamond) ---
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
    ax1.set_xticklabels([SITE_EN[s] for s in SITES])
    ax1.set_ylabel("Summer $\\Delta T = T_{\\mathrm{surf}} - T_{\\mathrm{deep}}$ ($^\\circ$C)")
    ax1.set_ylim(-1, 21)
    ax1.set_title("(a) Vertical stratification", loc="left", pad=6)

    # --- (b) Deep-water DO (hypoxia zone shaded < 4 mg/L) + N:P ratio annotations ---
    ax2 = fig.add_subplot(gs[1])
    ax2.axhspan(0, 4.0, color=FILL, zorder=0)
    ax2.axhline(4.0, color=REF, lw=0.75, ls="--")
    ax2.text(1.0, 3.65, "hypoxia (<4)", ha="center", va="top", fontsize=6.9, style="italic", color=MUTED)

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
    ax2.set_xticklabels([SITE_EN[s] for s in SITES])
    ax2.set_ylabel("Bottom-layer DO (mg/L)")
    ax2.set_ylim(0, 13.5)
    ax2.set_title("(b) Bottom DO & N:P ratio", loc="left", pad=6)

    # --- (c) 15-Year K-water Sludge Cake Surge (strip + median/IQR, zero chunky bars) ---
    ax3 = fig.add_subplot(gs[2])
    plants = [("A060", "Cheonan\n(Daecheong)"), ("A061", "Cheongju\n(Hyeondo)")]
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
        y_ann = 1420 if p_idx == 0 else 1120
        ax3.annotate(
            f"+{pct:.0f}%",
            xy=(x_b + 0.25, np.percentile(b_vals, 75) + 45),
            xytext=(x_b + 0.15, y_ann),
            ha="center", fontsize=7.7,
            arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6),
        )
        pos_map.append(((x_w + x_b) / 2 + 0.12, pname))

    ax3.set_xticks([p[0] for p in pos_map])
    ax3.set_xticklabels([p[1] for p in pos_map])
    ax3.set_xlim(-0.5, 3.65)
    ax3.set_ylim(0, 1680)
    ax3.set_ylabel("Monthly sludge cake (tons)")
    ax3.set_title("(c) 15-yr sludge surge (SDG 12)", loc="left", pad=6)
    h3 = [
        Line2D([], [], marker="o", ls="", color=MUTED, ms=4.5, label="Dec–Mar"),
        Line2D([], [], marker="o", ls="", color=VERM, ms=4.5, label="Jul–Oct"),
        Line2D([], [], marker="D", ls="", mfc="white", mec=INK, ms=4.5, label="median, IQR"),
    ]
    ax3.legend(handles=h3, frameon=False, loc="upper right", handletextpad=0.25, fontsize=7.2)

    save_pub(fig, "fig5_biogeochem_sludge")


def main():
    make_fig1_overview()
    make_fig2_spatial()
    make_fig3_models_shap()
    make_fig4_regression()
    make_fig5_biogeochem_sludge()
    print("ALL 5 IJCAI/NATURE PUBLICATION FIGURES GENERATED!")


if __name__ == "__main__":
    main()
