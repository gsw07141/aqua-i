"""05 | Expanded Multi-Source Feature Lake & Rigorous Feature Selection ('취사선택').

Integrates newly harvested / unlocked 12-year datasets onto the strict causal weekly panel:
  (1) Full 18-col K-water Daecheong Dam daily hydrology (true physical HRT_days,
      local_inflow vs yongdam_release separation, floodgate spillway flushing, water level)
  (2) Open-Meteo site-specific daily solar radiation, FAO ET0, heatwave/tropical-night counts, VPD
  (3) NASA POWER satellite solar irradiance & relative humidity (RH2M)
Then runs strict leak-free expanding-window CV (2022-2024 Dev; 2025 Logged; 2026 UNTOUCHED)
to evaluate each data block and perform disciplined feature selection (Top-K & drop-noise).
"""

from __future__ import annotations

import warnings
from pathlib import Path
import numpy as np
import pandas as pd

from common import CACHE_8TB, OUT_TABLES, SITES, find_data_root
from importlib.util import spec_from_file_location, module_from_spec

warnings.filterwarnings("ignore")

EXTRA_DIR = Path("/mnt/archive/home/beomdo/raw/aqua-i/extra_sources")

# Import modeling helpers cleanly from 02_onset_modeling_shap.py
_spec = spec_from_file_location(
    "m02", Path(__file__).resolve().parent / "02_onset_modeling_shap.py"
)
m02 = module_from_spec(_spec)
_spec.loader.exec_module(m02)


def aggregate_causal_windows(daily_df: pd.DataFrame, date_col: str, agg_map: dict, issue_dates: pd.DatetimeIndex, group_col: str | None = None) -> pd.DataFrame:
    """Aggregate daily series on strict causal windows D-8..D-2 (7d) and D-15..D-9 (prev7d)."""
    daily = daily_df.copy()
    daily[date_col] = pd.to_datetime(daily[date_col])
    rows = []

    groups = [(None, daily)] if group_col is None else list(daily.groupby(group_col))
    for gval, gdf in groups:
        gdf = gdf.sort_values(date_col).set_index(date_col)
        for t in issue_dates:
            w1 = gdf.loc[t - pd.Timedelta(days=8) : t - pd.Timedelta(days=2)]
            w2 = gdf.loc[t - pd.Timedelta(days=15) : t - pd.Timedelta(days=9)]
            rec = {"issue_at": t}
            if group_col is not None:
                rec[group_col] = gval
            for col, fn in agg_map.items():
                if fn == "mean":
                    rec[f"{col}_7d"] = float(w1[col].mean()) if len(w1) else np.nan
                    rec[f"{col}_prev7d"] = float(w2[col].mean()) if len(w2) else np.nan
                elif fn == "sum":
                    rec[f"{col}_7d"] = float(w1[col].sum(min_count=1)) if len(w1) else np.nan
                    rec[f"{col}_prev7d"] = float(w2[col].sum(min_count=1)) if len(w2) else np.nan
                elif fn == "max":
                    rec[f"{col}_7d"] = float(w1[col].max()) if len(w1) else np.nan
                    rec[f"{col}_prev7d"] = float(w2[col].max()) if len(w2) else np.nan
            rows.append(rec)
    return pd.DataFrame(rows)


def build_expanded_dataset() -> tuple[pd.DataFrame, dict[str, list[str]]]:
    eng = pd.read_csv(
        CACHE_8TB / "weekly_engineered.csv",
        parse_dates=["issue_at", "target_date", "target_sample_date", "target_available_at"],
    )
    issue_dates = pd.DatetimeIndex(sorted(eng["issue_at"].unique()))
    data_root = find_data_root()

    # 1. Full K-water Daecheong Dam 18-col hydrology (true physical HRT, local_inflow, yongdam_release, gate)
    dam = pd.read_csv(data_root / "interim" / "dam_daily.csv", parse_dates=["date"])
    dam["hrt_days"] = (dam["storage"] * 1e6) / (dam["outflow"].clip(lower=1.0) * 86400.0)
    dam["local_inflow_share"] = dam["local_inflow"].clip(lower=0.0) / (dam["inflow"].clip(lower=0.1) + 0.1)
    dam["gate_active"] = ((dam["gate"].fillna(0) + dam["spillway"].fillna(0)) > 0).astype(float)
    dam_agg = aggregate_causal_windows(
        dam,
        "date",
        {
            "hrt_days": "mean",
            "local_inflow": "mean",
            "yongdam_release": "mean",
            "local_inflow_share": "mean",
            "level": "mean",
            "gate_active": "sum",
        },
        issue_dates,
    )
    dam_agg["log_hrt_days_7d"] = np.log1p(dam_agg["hrt_days_7d"].clip(lower=0))
    dam_agg["log_local_inflow_7d"] = np.log1p(dam_agg["local_inflow_7d"].clip(lower=0))
    dam_agg["log_local_inflow_prev7d"] = np.log1p(dam_agg["local_inflow_prev7d"].clip(lower=0))
    dam_agg["log_yongdam_7d"] = np.log1p(dam_agg["yongdam_release_7d"].clip(lower=0))
    dam_agg["level_delta_7d"] = dam_agg["level_7d"] - dam_agg["level_prev7d"]

    eng = eng.merge(dam_agg, on="issue_at", how="left", validate="m:1")

    feat_dam_extra = [
        "log_hrt_days_7d",
        "log_local_inflow_7d",
        "log_local_inflow_prev7d",
        "log_yongdam_7d",
        "local_inflow_share_7d",
        "level_7d",
        "level_delta_7d",
        "gate_active_7d",
    ]

    # 2. Open-Meteo site-specific solar radiation, ET0, heatwave/tropical-night, VPD
    feat_om = []
    om_path = EXTRA_DIR / "open_meteo_site_daily_2015_2026.csv"
    if om_path.exists():
        om = pd.read_csv(om_path, parse_dates=["time"])
        om["diurnal_range"] = om["temperature_2m_max"] - om["temperature_2m_min"]
        om["heatwave_day"] = (om["temperature_2m_max"] >= 31.0).astype(float)
        om["tropical_night"] = (om["temperature_2m_min"] >= 23.0).astype(float)
        om_agg = aggregate_causal_windows(
            om,
            "time",
            {
                "shortwave_radiation_sum": "mean",
                "et0_fao_evapotranspiration": "sum",
                "temperature_2m_max": "mean",
                "temperature_2m_min": "mean",
                "diurnal_range": "mean",
                "heatwave_day": "sum",
                "tropical_night": "sum",
                "vapour_pressure_deficit_max": "mean",
            },
            issue_dates,
            group_col="site_id",
        )
        # Rename cleanly with om_ prefix
        ren = {c: f"om_{c}" for c in om_agg.columns if c not in ("issue_at", "site_id")}
        om_agg = om_agg.rename(columns=ren)
        eng = eng.merge(om_agg, on=["site_id", "issue_at"], how="left", validate="1:1")
        feat_om = [
            "om_shortwave_radiation_sum_7d",
            "om_et0_fao_evapotranspiration_7d",
            "om_temperature_2m_max_7d",
            "om_temperature_2m_min_7d",
            "om_diurnal_range_7d",
            "om_heatwave_day_7d",
            "om_tropical_night_7d",
            "om_vapour_pressure_deficit_max_7d",
        ]

    # 3. NASA POWER satellite solar irradiance & RH2M
    feat_nasa = []
    nasa_path = EXTRA_DIR / "nasa_power_daecheong_daily_2015_2026.csv"
    if nasa_path.exists():
        nasa = pd.read_csv(nasa_path, parse_dates=["date"])
        nasa_agg = aggregate_causal_windows(
            nasa,
            "date",
            {"ALLSKY_SFC_SW_DWN": "mean", "RH2M": "mean"},
            issue_dates,
        )
        nasa_agg = nasa_agg.rename(
            columns={
                "ALLSKY_SFC_SW_DWN_7d": "nasa_sw_rad_7d",
                "ALLSKY_SFC_SW_DWN_prev7d": "nasa_sw_rad_prev7d",
                "RH2M_7d": "nasa_rh2m_7d",
                "RH2M_prev7d": "nasa_rh2m_prev7d",
            }
        )
        eng = eng.merge(nasa_agg, on="issue_at", how="left", validate="m:1")
        feat_nasa = ["nasa_sw_rad_7d", "nasa_sw_rad_prev7d", "nasa_rh2m_7d"]

    eng.to_csv(CACHE_8TB / "weekly_expanded_all_sources.csv", index=False, encoding="utf-8-sig")
    groups = {
        "Core38": list(m02.ALL_FEATURES),
        "Core38+Dam18": list(m02.ALL_FEATURES) + feat_dam_extra,
        "Core38+OpenMeteo": list(m02.ALL_FEATURES) + feat_om,
        "Core38+NASA": list(m02.ALL_FEATURES) + feat_nasa,
        "AllSources_Full": list(m02.ALL_FEATURES) + feat_dam_extra + feat_om + feat_nasa,
    }
    return eng, groups


def eval_feature_set(data: pd.DataFrame, feat_cols: list[str], tau_high: float = 0.18) -> tuple[dict, dict, pd.Series]:
    """Expanding-window temporal evaluation (2022-2024 Dev; 2025 Logged)."""
    parts = []
    imp_list = []
    for year in [2022, 2023, 2024, 2025]:
        cutoff = pd.Timestamp(year, 1, 1)
        tr = data[(data["issue_at"] + pd.Timedelta(days=9) < cutoff) & (data["target_available_at"] < cutoff)]
        va = data[data["issue_at"].dt.year == year].copy()
        lgb_m, pl = m02.fit_predict_lgb(tr, va, feat_cols, seed=42)
        _, px = m02.fit_predict_xgb(tr, va, feat_cols, seed=42)
        _, plr = m02.fit_predict_logreg(tr, va, feat_cols)
        pe = 0.45 * pl + 0.45 * px + 0.10 * plr
        va["prob_0"], va["prob_1"], va["prob_2"] = pe[:, 0], pe[:, 1], pe[:, 2]
        va["pred_arg"] = np.argmax(pe, axis=1)
        va["pred_tuned"] = m02.probs_to_band(pe, tau_high=tau_high, tau_watch=0.42)
        parts.append(va)
        if year <= 2024:
            imp_list.append(pd.Series(lgb_m.booster_.feature_importance(importance_type="gain"), index=feat_cols))
    oof = pd.concat(parts, ignore_index=True)
    dev = oof[oof["year"].isin([2022, 2023, 2024])]
    res_dev = m02.evaluate_predictions(dev, "pred_tuned", "prob_2")
    res_all = m02.evaluate_predictions(oof, "pred_tuned", "prob_2")
    mean_gain = pd.concat(imp_list, axis=1).mean(axis=1).sort_values(ascending=False)
    return res_dev, res_all, mean_gain


def main():
    eng, groups = build_expanded_dataset()
    data = eng.dropna(subset=["target_band", "cells_last"]).copy()
    data["target_band"] = data["target_band"].astype(int)
    data["last_band"] = data["last_band"].astype(int)

    rows = []
    full_gain = None
    for name, cols in groups.items():
        r_dev, r_all, gain = eval_feature_set(data, cols)
        if name == "AllSources_Full":
            full_gain = gain
        for sp, r in [("Dev_2022_2024", r_dev), ("Rolling_2022_2025", r_all)]:
            rows.append({"feature_set": name, "n_features": len(cols), "split": sp, **r})

    # Disciplined Top-K pruning strictly using 2022-2024 gain ranking!
    for k in [15, 22, 30]:
        top_cols = list(full_gain.head(k).index)
        r_dev, r_all, _ = eval_feature_set(data, top_cols)
        for sp, r in [("Dev_2022_2024", r_dev), ("Rolling_2022_2025", r_all)]:
            rows.append({"feature_set": f"Selected_Top{k}", "n_features": k, "split": sp, **r})

    res_df = pd.DataFrame(rows)
    res_df.to_csv(OUT_TABLES / "expanded_feature_selection.csv", index=False, encoding="utf-8-sig")

    gain_df = full_gain.rename("dev22_24_lgb_gain").reset_index().rename(columns={"index": "feature"})
    gain_df["selected_top22"] = gain_df.index < 22
    gain_df.to_csv(OUT_TABLES / "expanded_feature_ranking.csv", index=False, encoding="utf-8-sig")

    show = [
        "split", "feature_set", "n_features", "pooled_macro_f1", "site_macro_f1",
        "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP", "high_AUROC",
    ]
    print("\n=== EXPANDED DATA HARVEST & FEATURE SELECTION ('취사선택') BENCHMARK ===")
    print(res_df[show].to_string(index=False))
    print("\n=== TOP 22 SELECTED FEATURES (from All 57 Multi-Source Features, Dev 2022-24 Gain) ===")
    print(gain_df.head(22).to_string(index=False))


if __name__ == "__main__":
    main()
