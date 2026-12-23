"""10 | Generate Fig 5: Official NIER K16 Depth Stratification/Nutrients & 15-Year K-water Sludge Surge."""

from __future__ import annotations

import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import CACHE_8TB, OUT_FIGS, OUT_TABLES, PALETTE, SITE_COLORS, SITES, setup_mpl_style


def main():
    setup_mpl_style()
    full = pd.read_csv(CACHE_8TB / "weekly_master_with_k16.csv")
    k16_cls = pd.read_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv")
    sludge = pd.read_csv(OUT_TABLES / "kwater_daecheong_sludge_summary.csv")

    fig = plt.figure(figsize=(17.2, 5.4))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.05, 1.15, 1.05], wspace=0.32)

    # Panel A: Real K16 Vertical Thermal Stratification (Delta-T) & Bottom DO by Site (Summer Jun-Oct)
    ax1 = fig.add_subplot(gs[0])
    summer = full[full["target_band"].notna() & full["month"].between(6, 10)]
    med = summer.groupby("site_id")[["k16_strat_dt", "k16_bottom_do", "k16_np_ratio"]].median().loc[SITES]

    x = np.arange(len(SITES))
    w = 0.34
    b1 = ax1.bar(x - w / 2, med["k16_strat_dt"], width=w, color="#DC2626", alpha=0.88, label="표층-심층 수온차 ΔT (°C)")
    b2 = ax1.bar(x + w / 2, med["k16_bottom_do"], width=w, color="#0284C7", alpha=0.88, label="심층 최저 용존산소 DO (mg/L)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{s}\n(N:P={med.loc[s, 'k16_np_ratio']:.0f})" for s in SITES], fontsize=9.2, fontweight="bold")
    ax1.set_ylabel("여름철(6~10월) 실측 중앙값", fontweight="bold")
    ax1.set_ylim(0, max(med["k16_strat_dt"].max(), med["k16_bottom_do"].max()) * 1.32)
    ax1.set_title("A. K16 실측 수직 성층(ΔT) & 심층 저산소 (3,530건)", pad=11, color=PALETTE["navy"])
    ax1.legend(loc="upper right", fontsize=8.0)

    for rect in b1:
        ax1.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 0.3, f"{rect.get_height():.1f}°C", ha="center", fontsize=8.4, fontweight="bold", color="#991B1B")
    for rect in b2:
        ax1.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 0.3, f"{rect.get_height():.1f}", ha="center", fontsize=8.4, fontweight="bold", color="#0369A1")

    # Panel B: K16 Integration Impact — FPR Reduction vs New Onset Recall (Rolling 2022-2025)
    ax2 = fig.add_subplot(gs[1])
    roll = k16_cls[k16_cls["split"] == "Rolling_2022_2025"].set_index("feature_set")
    b0_fpr, b0_f1, b0_hit = 7.66, 0.602, 2

    items = [
        ("B0 기준선\n(최근값)", b0_fpr, b0_f1, "신규 2/13\n치명 4", "#94A3B8"),
        ("Top-15\n(K16 이전)", 100 * roll.loc["Prev_Top15_NoK16", "high_FPR"], roll.loc["Prev_Top15_NoK16", "pooled_macro_f1"],
         f"신규 {int(roll.loc['Prev_Top15_NoK16','new_high_onset_hit'])}/13\n치명 0", "#D97706"),
        ("Top-15\n+K16 실측", 100 * roll.loc["Master_Top15_WithK16", "high_FPR"], roll.loc["Master_Top15_WithK16", "pooled_macro_f1"],
         f"신규 {int(roll.loc['Master_Top15_WithK16','new_high_onset_hit'])}/13\n치명 0", "#0D9488"),
        ("Top-20★\n+K16 정밀", 100 * roll.loc["Master_Top20_WithK16", "high_FPR"], roll.loc["Master_Top20_WithK16", "pooled_macro_f1"],
         f"신규 {int(roll.loc['Master_Top20_WithK16','new_high_onset_hit'])}/13\nAUROC 0.957", "#1D4ED8"),
    ]
    x2 = np.arange(len(items))
    w2 = 0.34
    bars_f1 = ax2.bar(x2 - w2 / 2, [it[2] * 100 for it in items], width=w2, color=[it[4] for it in items], alpha=0.92, label="3구간 Macro-F1 (×100)")
    bars_fpr = ax2.bar(x2 + w2 / 2, [it[1] * 4.0 for it in items], width=w2, color="#E2E8F0", edgecolor="#475569", lw=1.0, hatch="//", label="고농도 오탐률 FPR (×4 스케일)")

    ax2.set_xticks(x2)
    ax2.set_xticklabels([it[0] for it in items], fontsize=8.6, fontweight="bold")
    ax2.set_ylabel("Macro-F1 (점) / 오탐률 상대 크기", fontweight="bold")
    ax2.set_ylim(0, 102)
    ax2.set_title("B. K16 영양염·성층 결합 효과 (오탐률 42%↓ · F1 최고)", pad=11, color=PALETTE["navy"])
    ax2.legend(loc="upper right", fontsize=7.8)

    for idx, (r1, r2, it) in enumerate(zip(bars_f1, bars_fpr, items)):
        ax2.text(r1.get_x() + r1.get_width() / 2, r1.get_height() + 1.5, f"F1\n{it[2]:.3f}", ha="center", fontsize=7.9, fontweight="bold", color="#0F172A")
        ax2.text(r2.get_x() + r2.get_width() / 2, r2.get_height() + 1.5, f"FPR\n{it[1]:.1f}%", ha="center", fontsize=7.8, fontweight="bold", color="#334155")
        ax2.text(idx, 6.0, it[3], ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#0F172A",
                 bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#CBD5E1", alpha=0.92))

    # Panel C: 15-Year Real K-water Sludge Cake Surge (Cheonan A060 & Cheongju A061)
    ax3 = fig.add_subplot(gs[2])
    cc = sludge[sludge["_fcode"].isin(["A060", "A061"])].pivot(index="_plant_label", columns="season", values="mean").loc[["천안정수장", "청주정수장"]]
    x3 = np.arange(2)
    w3 = 0.32
    bw = ax3.bar(x3 - w3 / 2, cc["Winter_Dec_Mar"], width=w3, color="#64748B", alpha=0.88, label="겨울 평시 (12~3월)")
    bb = ax3.bar(x3 + w3 / 2, cc["Bloom_Jul_Oct"], width=w3, color="#DC2626", alpha=0.88, label="녹조·홍수기 (7~10월)")

    ax3.set_xticks(x3)
    ax3.set_xticklabels(["천안정수장 (A060)\n대청취수장 직결", "청주정수장 (A061)\n현도취수장(대청하류)"], fontsize=9.2, fontweight="bold")
    ax3.set_ylabel("월평균 슬러지 케이크 발생량 (톤/월)", fontweight="bold")
    ax3.set_ylim(0, 920)
    ax3.set_title("C. 대청수계 15년 실측 슬러지 급증 (SDG 12 근거)", pad=11, color=PALETTE["navy"])
    ax3.legend(loc="upper right", fontsize=8.2)

    for i, plant in enumerate(["천안정수장", "청주정수장"]):
        wv = cc.loc[plant, "Winter_Dec_Mar"]
        bv = cc.loc[plant, "Bloom_Jul_Oct"]
        pct = 100.0 * (bv - wv) / wv
        ax3.text(i - w3 / 2, wv + 18, f"{wv:.0f} t", ha="center", fontsize=8.6, fontweight="bold", color="#334155")
        ax3.text(i + w3 / 2, bv + 18, f"{bv:.0f} t\n(+{pct:.1f}%)", ha="center", fontsize=8.8, fontweight="bold", color="#991B1B")

    fig.savefig(OUT_FIGS / "fig5_k16_stratification_and_sludge.png", dpi=240, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig5_k16_stratification_and_sludge.png")


if __name__ == "__main__":
    main()
