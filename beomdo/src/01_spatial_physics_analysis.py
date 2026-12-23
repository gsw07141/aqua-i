"""01 | Spatio-Temporal Propagation & Physical Limnology Feature Engineering.

Strictly causal feature pipeline built on top of weekly_integrated.csv:
- Tests upstream-to-downstream propagation (Hoenam -> Munui -> Chudong)
- Quantifies physical precursors of NEW high-concentration onsets (>=10,000 cells/mL)
- Produces engineered weekly dataset saved to 8TB cache + compact research tables in beomdo/outputs/tables/
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr

from common import CACHE_8TB, OUT_TABLES, SITES, find_data_root


def build_engineered_features(w: pd.DataFrame) -> pd.DataFrame:
    """Create 100% causal physical, hydrological, and cross-site spatial features."""
    df = w.copy().sort_values(["site_id", "issue_at"]).reset_index(drop=True)

    # 1. Core log-transformed biological history (strictly <= issue_at via available_at < issue_at)
    df["log_cells_last"] = np.log1p(df["cells_last"])
    df["log_target_cells"] = np.log1p(df["target_cells"])
    df["log_chla_last"] = np.log1p(df["chla_last"])

    # Prior week's published observation (1-week momentum, strictly causal)
    df["log_cells_prev1w"] = df.groupby("site_id")["log_cells_last"].shift(1)
    df["log_cells_prev2w"] = df.groupby("site_id")["log_cells_last"].shift(2)
    df["cells_momentum_1w"] = df["log_cells_last"] - df["log_cells_prev1w"]
    df["cells_momentum_2w"] = df["log_cells_last"] - df["log_cells_prev2w"]

    # Previous actual target_band for onset transition diagnostics ONLY (never used as model feature!)
    prev_target = df[["site_id", "issue_at", "target_band", "target_cells"]].copy()
    prev_target["issue_at"] = prev_target["issue_at"] + pd.Timedelta(days=7)
    prev_target = prev_target.rename(
        columns={"target_band": "actual_prev_band", "target_cells": "actual_prev_cells"}
    )
    df = df.merge(prev_target, on=["site_id", "issue_at"], how="left", validate="1:1")

    # 2. Cross-site spatial context (using ONLY values published strictly before issue_at!)
    piv_cells = df.pivot(index="issue_at", columns="site_id", values="log_cells_last")
    piv_wtemp = df.pivot(index="issue_at", columns="site_id", values="water_temp_last")
    piv_band = df.pivot(index="issue_at", columns="site_id", values="last_band")

    spatial = pd.DataFrame(index=piv_cells.index)
    for s in SITES:
        spatial[f"log_cells_{s}"] = piv_cells[s]
        spatial[f"wtemp_{s}"] = piv_wtemp[s]
        spatial[f"band_{s}"] = piv_band[s]
    spatial["lake_max_log_cells"] = piv_cells[SITES].max(axis=1)
    spatial["lake_mean_log_cells"] = piv_cells[SITES].mean(axis=1)
    spatial["lake_high_sites_cnt"] = (piv_band[SITES] >= 2).sum(axis=1)
    spatial["lake_watch_sites_cnt"] = (piv_band[SITES] >= 1).sum(axis=1)
    spatial = spatial.reset_index()

    df = df.merge(spatial, on="issue_at", how="left", validate="m:1")

    # Upstream reference per site: Hoenam -> Munui -> Chudong
    def upstream_signal(row):
        if row["site_id"] == "추동":
            vals = [row["log_cells_회남"], row["log_cells_문의"]]
            valid = [v for v in vals if pd.notna(v)]
            return max(valid) if valid else np.nan
        if row["site_id"] == "문의":
            return row["log_cells_회남"]
        return row["log_cells_회남"]

    df["upstream_log_cells"] = df.apply(upstream_signal, axis=1)
    df["upstream_gap"] = df["upstream_log_cells"] - df["log_cells_last"]
    df["hoenam_minus_self"] = df["log_cells_회남"] - df["log_cells_last"]

    # 3. Thermal regime & stratification proxies (causal D-8..D-2 and prior)
    df["water_temp_trend"] = df["water_temp_last"] - df["water_temp_mean2"]
    df["air_water_grad"] = df["air_temp_7d"] - df["water_temp_last"]
    df["air_temp_delta_1w"] = df["air_temp_7d"] - df["air_temp_7d_prev"]
    df["air_temp_21d_mean"] = df[["air_temp_7d", "air_temp_7d_prev", "air_temp_7d_lag2"]].mean(
        axis=1
    )
    df["air_heat_excess_24"] = np.maximum(0.0, df["air_temp_7d"] - 24.0)
    df["water_heat_excess_25"] = np.maximum(0.0, df["water_temp_last"] - 25.0)
    df["water_opt_band"] = np.exp(-0.5 * ((df["water_temp_last"] - 28.0) / 4.0) ** 2)

    # 4. Hydraulic flushing & post-monsoon stagnation ("장마 유출 -> 폭염 정체")
    rain_cur = df["rain_checked_7d"].fillna(df["rain_7d"]).fillna(df["dam_rain_7d"])
    rain_prev = df["rain_7d_prev"].fillna(0.0)
    rain_lag2 = df["rain_7d_lag2"].fillna(0.0)
    df["rain_eff_7d"] = rain_cur
    df["rain_antecedent_14d"] = rain_prev + rain_lag2
    df["log_rain_7d"] = np.log1p(np.maximum(0.0, rain_cur))
    df["log_rain_antecedent_14d"] = np.log1p(np.maximum(0.0, df["rain_antecedent_14d"]))

    df["log_inflow_7d"] = np.log1p(np.maximum(0.0, df["inflow_7d"]))
    df["log_outflow_7d"] = np.log1p(np.maximum(0.0, df["outflow_7d"]))
    df["log_inflow_prev"] = np.log1p(np.maximum(0.0, df["inflow_7d_prev"]))
    df["log_outflow_prev"] = np.log1p(np.maximum(0.0, df["outflow_7d_prev"]))

    # Flushing & recession ratios
    df["inflow_recession_ratio"] = np.log1p(np.maximum(0.0, df["inflow_7d_prev"])) - np.log1p(
        np.maximum(0.0, df["inflow_7d"])
    )  # Positive = flood receded into calm reservoir!
    df["outflow_to_inflow"] = np.log1p(np.maximum(0.0, df["outflow_7d"])) - np.log1p(
        np.maximum(0.0, df["inflow_7d"])
    )
    df["residence_proxy"] = df["storage_pct_7d"] / (df["outflow_7d"].clip(lower=1.0) + 10.0)

    # Composite limnology indices
    # (a) Post-monsoon heat stagnation: antecedent rainfall (nutrient loading) + current warm/dry calm
    df["post_monsoon_bloom_idx"] = (
        df["log_rain_antecedent_14d"]
        * np.maximum(0.0, df["air_temp_7d"] - 20.0)
        / (df["log_rain_7d"] + 1.0)
    )
    # (b) Solar-calm stratification index
    df["solar_calm_idx"] = (
        df["sunshine_7d"].fillna(0.0)
        * np.maximum(0.0, df["air_temp_7d"] - 18.0)
        / (df["wind_7d"].fillna(1.5) + 0.5)
    )
    # (c) Washout risk index (current heavy inflow/rain suppresses bloom)
    df["washout_idx"] = df["log_inflow_7d"] * (1.0 + 0.25 * df["log_rain_7d"])

    # Site one-hot + calendar
    for s in SITES:
        df[f"is_{s}"] = (df["site_id"] == s).astype(int)
    df["month"] = df["issue_at"].dt.month
    df["year"] = df["issue_at"].dt.year
    df["doy"] = df["issue_at"].dt.dayofyear

    return df


def analyze_spatial_propagation(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quantify directed lead-lag correlations and conditional onset amplification across sites."""
    piv = df.pivot(index="issue_at", columns="site_id", values="log_target_cells")
    piv_band = df.pivot(index="issue_at", columns="site_id", values="target_band")

    # 1. Directed Spearman cross-correlation matrix for lag = 0, +1w, +2w
    corr_rows = []
    for lag in [0, 1, 2]:
        for src in SITES:
            for dst in SITES:
                x = piv[src]
                y = piv[dst].shift(-lag)
                mask = x.notna() & y.notna()
                n = int(mask.sum())
                if n >= 20:
                    rho, pval = spearmanr(x[mask], y[mask])
                else:
                    rho, pval = np.nan, np.nan
                corr_rows.append(
                    {
                        "lag_weeks": lag,
                        "source_site": src,
                        "target_site": dst,
                        "n_pairs": n,
                        "spearman_rho": rho,
                        "p_value": pval,
                    }
                )
    corr_df = pd.DataFrame(corr_rows)

    # 2. Conditional Onset Risk Amplification:
    # Given target_site is BELOW threshold at week t, how much higher is P(target >= thresh at t+1)
    # if source_site is ALREADY >= thresh at week t?
    risk_rows = []
    for thresh, label in [(1, "관심이상 (≥1,000)"), (2, "경계이상 (≥10,000)")]:
        for src in SITES:
            for dst in SITES:
                if src == dst:
                    continue
                cur_src = piv_band[src]
                cur_dst = piv_band[dst]
                nxt_dst = piv_band[dst].shift(-1)
                valid = cur_src.notna() & cur_dst.notna() & nxt_dst.notna() & (cur_dst < thresh)
                sub_pos = valid & (cur_src >= thresh)
                sub_neg = valid & (cur_src < thresh)
                n_pos = int(sub_pos.sum())
                n_neg = int(sub_neg.sum())
                hit_pos = int((nxt_dst[sub_pos] >= thresh).sum()) if n_pos else 0
                hit_neg = int((nxt_dst[sub_neg] >= thresh).sum()) if n_neg else 0
                p_pos = hit_pos / n_pos if n_pos else np.nan
                p_neg = hit_neg / n_neg if n_neg else np.nan
                rr = (p_pos / p_neg) if (n_pos and n_neg and p_neg > 0) else np.nan
                risk_rows.append(
                    {
                        "threshold": label,
                        "source_site": src,
                        "target_site": dst,
                        "n_src_high": n_pos,
                        "onset_given_src_high": hit_pos,
                        "prob_given_src_high": p_pos,
                        "n_src_low": n_neg,
                        "onset_given_src_low": hit_neg,
                        "prob_given_src_low": p_neg,
                        "risk_ratio": rr,
                    }
                )
    risk_df = pd.DataFrame(risk_rows)
    return corr_df, risk_df


def analyze_onset_precursors(df: pd.DataFrame) -> pd.DataFrame:
    """Compare physical precursors between New High-Concentration Onsets vs Calm Summer Weeks."""
    # Focus on June-October weeks where previous actual band < 2 and next week target is observed
    sub = df[
        df["month"].between(6, 10)
        & df["target_band"].notna()
        & df["actual_prev_band"].notna()
        & (df["actual_prev_band"] < 2)
    ].copy()
    sub["is_new_high_onset"] = (sub["target_band"] >= 2).astype(int)

    features = [
        ("water_temp_last", "최근 수온 (°C)"),
        ("air_temp_7d", "직전 7일 평균기온 (°C)"),
        ("air_temp_delta_1w", "기온 상승폭 (1주 변화, °C)"),
        ("sunshine_7d", "직전 7일 일조시간 (hr)"),
        ("wind_7d", "직전 7일 평균풍속 (m/s)"),
        ("rain_eff_7d", "직전 7일 강수량 (mm)"),
        ("rain_antecedent_14d", "선행 2~3주 누적강수 (mm)"),
        ("inflow_7d", "직전 7일 댐 유입량 (m³/s)"),
        ("inflow_7d_prev", "2주 전 댐 유입량 (m³/s)"),
        ("outflow_7d", "직전 7일 총방류량 (m³/s)"),
        ("storage_pct_7d", "댐 저수율 (%)"),
        ("inflow_recession_ratio", "홍수 감수 지수 (전주대비 유입 감소)"),
        ("post_monsoon_bloom_idx", "장마후 폭염·정체 복합지수"),
        ("solar_calm_idx", "일조·무풍 성층지수"),
        ("log_cells_last", "직전 채수 log(세포수+1)"),
        ("upstream_log_cells", "상류(회남/문의) log(세포수+1)"),
    ]

    rows = []
    pos = sub[sub["is_new_high_onset"] == 1]
    neg = sub[sub["is_new_high_onset"] == 0]
    for col, label in features:
        vp = pos[col].dropna()
        vn = neg[col].dropna()
        if len(vp) >= 5 and len(vn) >= 5:
            stat, pval = mannwhitneyu(vp, vn, alternative="two-sided")
            # Rank-biserial correlation (effect size in [-1, 1])
            rbc = 2.0 * stat / (len(vp) * len(vn)) - 1.0
        else:
            pval, rbc = np.nan, np.nan
        rows.append(
            {
                "feature": col,
                "label_ko": label,
                "n_onset": len(vp),
                "n_calm": len(vn),
                "median_onset": vp.median() if len(vp) else np.nan,
                "iqr_onset": (vp.quantile(0.75) - vp.quantile(0.25)) if len(vp) else np.nan,
                "median_calm": vn.median() if len(vn) else np.nan,
                "iqr_calm": (vn.quantile(0.75) - vn.quantile(0.25)) if len(vn) else np.nan,
                "rank_biserial_r": rbc,
                "mwu_p_value": pval,
            }
        )
    return pd.DataFrame(rows).sort_values("mwu_p_value")


def summarize_site_regimes(df: pd.DataFrame) -> pd.DataFrame:
    """Create rich per-site summary including onset counts and peak statistics."""
    rows = []
    for site in SITES:
        g = df[(df["site_id"] == site) & df["target_cells"].notna()]
        paired = g[g["actual_prev_band"].notna()]
        onset_watch = int(((paired["actual_prev_band"] < 1) & (paired["target_band"] >= 1)).sum())
        onset_high = int(((paired["actual_prev_band"] < 2) & (paired["target_band"] >= 2)).sum())
        rows.append(
            {
                "site_id": site,
                "labeled_weeks": len(g),
                "watch_plus_weeks": int((g["target_band"] >= 1).sum()),
                "high_weeks": int((g["target_band"] >= 2).sum()),
                "high_rate_pct": round(100.0 * (g["target_band"] >= 2).mean(), 2),
                "new_watch_onsets": onset_watch,
                "new_high_onsets": onset_high,
                "median_cells": round(float(g["target_cells"].median()), 1),
                "p90_cells": round(float(g["target_cells"].quantile(0.90)), 1),
                "max_cells": int(g["target_cells"].max()),
                "max_date": str(g.loc[g["target_cells"].idxmax(), "target_sample_date"])[:10],
            }
        )
    return pd.DataFrame(rows)


def main():
    data_root = find_data_root()
    w = pd.read_csv(
        data_root / "processed" / "weekly_integrated.csv",
        parse_dates=[
            "issue_at",
            "target_date",
            "target_sample_date",
            "target_available_at",
            "sample_date",
            "cells_available_at",
            "water_temp_available_at",
            "chla_available_at",
        ],
    )
    print(f"Loaded weekly_integrated.csv: {w.shape} from {data_root}")

    eng = build_engineered_features(w)
    eng.to_csv(CACHE_8TB / "weekly_engineered.csv", index=False, encoding="utf-8-sig")
    print(f"Saved engineered weekly dataset to {CACHE_8TB / 'weekly_engineered.csv'}: {eng.shape}")

    corr_df, risk_df = analyze_spatial_propagation(eng)
    precursors_df = analyze_onset_precursors(eng)
    site_df = summarize_site_regimes(eng)

    corr_df.to_csv(OUT_TABLES / "spatial_leadlag_corr.csv", index=False, encoding="utf-8-sig")
    risk_df.to_csv(OUT_TABLES / "spatial_conditional_risk.csv", index=False, encoding="utf-8-sig")
    precursors_df.to_csv(OUT_TABLES / "onset_physical_precursors.csv", index=False, encoding="utf-8-sig")
    site_df.to_csv(OUT_TABLES / "site_regime_summary.csv", index=False, encoding="utf-8-sig")

    print("\n=== SITE REGIME SUMMARY ===")
    print(site_df.to_string(index=False))
    print("\n=== SPATIAL CONDITIONAL ONSET RISK (t -> t+1) ===")
    print(risk_df.to_string(index=False))
    print("\n=== TOP PHYSICAL PRECURSORS OF NEW HIGH ONSETS (>=10k) ===")
    print(
        precursors_df[
            ["label_ko", "n_onset", "median_onset", "median_calm", "rank_biserial_r", "mwu_p_value"]
        ]
        .head(12)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
