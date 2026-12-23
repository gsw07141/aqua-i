"""07 | Generate Fig 4: Full Model Comparison (GBDT vs LSTM/GRU/1D-CNN) & Auxiliary Regression Parity."""

from __future__ import annotations

import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import CACHE_8TB, OUT_FIGS, OUT_TABLES, PALETTE, SITE_COLORS, SITES, setup_mpl_style


def main():
    setup_mpl_style()
    cmp_df = pd.read_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv")
    reg_df = pd.read_csv(OUT_TABLES / "auxiliary_regression_benchmark.csv")
    oof_cells = pd.read_csv(CACHE_8TB / "oof_reg_cells_2022_2025.csv")
    oof_chla = pd.read_csv(CACHE_8TB / "oof_reg_chla_2022_2025.csv")

    roll = cmp_df[cmp_df["split"] == "Rolling_2022_2025"].copy()
    order = [
        ("B0_Persistence", "B0 최근값 유지", "#94A3B8"),
        ("B2_Logistic", "B2 로지스틱", "#64748B"),
        ("DL_1DCNN", "1D-CNN (4주)", "#8B5CF6"),
        ("DL_GRU", "GRU (4주)", "#7C3AED"),
        ("DL_LSTM", "LSTM (4주)", "#6D28D9"),
        ("LGBM_Core38", "LightGBM", "#0284C7"),
        ("XGB_Core38", "XGBoost", "#0369A1"),
        ("Ens_Core38_Tuned", "AQUA-I Core38", "#0D9488"),
        ("Ens_Top15_Pruned", "AQUA-I Top-15★", "#DC2626"),
    ]
    roll = roll.set_index("model").loc[[o[0] for o in order]].reset_index()

    fig = plt.figure(figsize=(17.4, 5.6))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.30, 1.0, 1.0], wspace=0.30)

    # Panel A: Full Model Family Comparison (Rolling 2022-2025)
    ax1 = fig.add_subplot(gs[0])
    y = np.arange(len(order))
    colors = [o[2] for o in order]
    labels = [o[1] for o in order]
    bars = ax1.barh(y, roll["pooled_macro_f1"], height=0.62, color=colors, alpha=0.90)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9.2, fontweight="bold")
    ax1.set_xlabel("3구간 Pooled Macro-F1 (2022–2025 비누수 순차검증)", fontweight="bold")
    ax1.set_xlim(0, 1.22)
    ax1.set_title("A. 기준선 · 딥러닝(4주) · 트리 앙상블 전체 비교", pad=11, color=PALETTE["navy"])

    for idx, (rect, (_, r)) in enumerate(zip(bars, roll.iterrows())):
        miss_txt = f"치명미탐 {int(r['high_as_low_miss'])}"
        onset_txt = f"신규 {int(r['new_high_onset_hit'])}/{int(r['new_high_onset_n'])}"
        ax1.text(
            rect.get_width() + 0.012,
            rect.get_y() + rect.get_height() / 2,
            f"{r['pooled_macro_f1']:.3f}  ({onset_txt}, {miss_txt})",
            va="center",
            fontsize=8.0,
            fontweight="bold" if "Top-15" in labels[idx] or "Core38" in labels[idx] else "normal",
            color="#991B1B" if "Top-15" in labels[idx] else "#1E293B",
        )

    # Panel B: Auxiliary Regression — 7-day log1p(cells) Parity Plot
    ax2 = fig.add_subplot(gs[1])
    m_cells = reg_df[(reg_df["target"] == "log1p_cells") & (reg_df["scope"] == "All_Sites_2022_2025") & (reg_df["model"] == "AQUA_I_Ensemble")].iloc[0]
    b_cells = reg_df[(reg_df["target"] == "log1p_cells") & (reg_df["scope"] == "All_Sites_2022_2025") & (reg_df["model"] == "B0_Persistence")].iloc[0]

    for s in SITES:
        sub = oof_cells[oof_cells["site_id"] == s]
        ax2.scatter(sub["log_target_cells"], sub["pred_Ensemble"], s=24, alpha=0.72, color=SITE_COLORS[s], label=s, edgecolor="white", lw=0.4)
    lim = [0, 12.5]
    ax2.plot(lim, lim, ls="--", color="#334155", lw=1.2, label="완벽 예측선 (y=x)")
    # Legal log1p thresholds: log1p(1000)=6.91, log1p(10000)=9.21
    ax2.axvline(np.log1p(10000), color="#DC2626", ls=":", lw=1.0, alpha=0.7)
    ax2.axhline(np.log1p(10000), color="#DC2626", ls=":", lw=1.0, alpha=0.7)
    ax2.text(
        0.04, 0.94,
        f"AQUA-I 회귀 (n={int(m_cells['n'])})\n"
        f"R² = {m_cells['R2']:.3f} (B0: {b_cells['R2']:.3f})\n"
        f"RMSE = {m_cells['RMSE']:.2f} (B0: {b_cells['RMSE']:.2f})\n"
        f"Spearman r = {m_cells['Spearman_r']:.3f}",
        transform=ax2.transAxes, va="top", fontsize=8.4, fontweight="bold", color="#0F2942",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )
    ax2.set_xlim(lim)
    ax2.set_ylim(lim)
    ax2.set_xlabel("실측 log(1 + 유해남조류 세포수)", fontweight="bold")
    ax2.set_ylabel("7일 선행 예측 log(1 + 세포수)", fontweight="bold")
    ax2.set_title("B. 보조 회귀: 유해남조류 세포수 7일 예측", pad=11, color=PALETTE["navy"])
    ax2.legend(loc="lower right", fontsize=8.0)

    # Panel C: Auxiliary Regression — 7-day Chl-a Parity + Lee & Kim (2021) Chudong Benchmark
    ax3 = fig.add_subplot(gs[2])
    m_chla = reg_df[(reg_df["target"] == "chla_mg_m3") & (reg_df["scope"] == "Chudong_추동_2022_2025") & (reg_df["model"] == "AQUA_I_Ensemble")].iloc[0]
    b_chla = reg_df[(reg_df["target"] == "chla_mg_m3") & (reg_df["scope"] == "Chudong_추동_2022_2025") & (reg_df["model"] == "B0_Persistence")].iloc[0]
    m_chla_all = reg_df[(reg_df["target"] == "chla_mg_m3") & (reg_df["scope"] == "All_Sites_2022_2025") & (reg_df["model"] == "AQUA_I_Ensemble")].iloc[0]

    for s in SITES:
        sub = oof_chla[oof_chla["site_id"] == s]
        ax3.scatter(sub["target_chla"], sub["pred_Ensemble"], s=24, alpha=0.72, color=SITE_COLORS[s], label=s, edgecolor="white", lw=0.4)
    cap = float(min(65.0, max(oof_chla["target_chla"].quantile(0.98), oof_chla["pred_Ensemble"].quantile(0.98)) * 1.15))
    ax3.plot([0, cap], [0, cap], ls="--", color="#334155", lw=1.2)
    ax3.text(
        0.04, 0.94,
        f"전체 3지점: RMSE {m_chla_all['RMSE']:.2f}, r={m_chla_all['Spearman_r']:.3f}\n"
        f"추동(n={int(m_chla['n'])}): RMSE {m_chla['RMSE']:.2f}, R²={m_chla['R2']:.3f}\n"
        f"(B0 기준선 추동 RMSE {b_chla['RMSE']:.2f}, R²={b_chla['R2']:.3f})\n"
        f"참고: Lee&Kim(2021) 추동 RMSE 2.44~2.72",
        transform=ax3.transAxes, va="top", fontsize=8.0, fontweight="bold", color="#0F2942",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFBEB", edgecolor="#FDE68A"),
    )
    ax3.set_xlim(0, cap)
    ax3.set_ylim(0, cap)
    ax3.set_xlabel("실측 클로로필-a (mg/m³)", fontweight="bold")
    ax3.set_ylabel("7일 선행 예측 클로로필-a (mg/m³)", fontweight="bold")
    ax3.set_title("C. 보조 회귀: 클로로필-a 7일 예측 & 선행연구 비교", pad=11, color=PALETTE["navy"])
    ax3.legend(loc="lower right", fontsize=8.0)

    fig.savefig(OUT_FIGS / "fig4_dl_vs_gbdt_and_regression.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig4_dl_vs_gbdt_and_regression.png")


if __name__ == "__main__":
    main()
