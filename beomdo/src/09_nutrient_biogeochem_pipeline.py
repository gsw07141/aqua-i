"""09 | Integrate Official NIER K16 Biogeochemistry & Vertical Stratification (2016-2026).

Strictly causal integration (lab publication buffer: obs_date <= issue_at - 7 days) of:
  - Surface nutrients: TN, TP, N:P ratio, PO4-P (bioavailable phosphorus), NH3-N, NO3-N, DTN, DTP
  - Surface biogeochemistry: pH, DO, SS, EC, TOC, BOD, COD, Chl-a
  - REAL measured vertical reservoir physics:
      * Thermal stratification delta-T = surface_temp - deep_temp (deg C)
      * Deep-water hypoxia = minimum bottom-layer DO (mg/L, triggers internal P release!)
Then runs strict leak-free expanding-window CV (2022-2024 Dev; 2025 Logged; 2026 UNTOUCHED)
for both Classification (New Onset Detection) and Auxiliary 7-Day Regression (log(cells) & Chl-a).
"""

from __future__ import annotations

import warnings
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.stats import spearmanr
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import CACHE_8TB, OUT_TABLES, SITES

warnings.filterwarnings("ignore")

API_DIR = Path("/mnt/archive/home/beomdo/raw/aqua-i/datago_apis")

_spec = spec_from_file_location("m02", Path(__file__).resolve().parent / "02_onset_modeling_shap.py")
m02 = module_from_spec(_spec)
_spec.loader.exec_module(m02)

# Official B-network station mapping nearest to each G-network alert site
SITE_TO_B = {"회남": "3008B30", "추동": "3008B40", "문의": "3008B50"}


def build_k16_biogeochem_table() -> pd.DataFrame:
    """Parse K16 depth-resolved XML/CSV into per-(ptNo, obs_date) surface + vertical stratification records."""
    k16_csv = API_DIR / "K16_daecheong_water_quality_2016_2026.csv"
    df = pd.read_csv(k16_csv)
    df["obs_date"] = pd.to_datetime(df["wmcymd"].astype(str).str.replace(".", "-", regex=False), errors="coerce")
    df = df.dropna(subset=["obs_date", "ptNo"]).copy()

    num_cols = [
        "wmdep", "itemTemp", "itemPh", "itemDoc", "itemBod", "itemCod", "itemSs",
        "itemTn", "itemTp", "itemCloa", "itemEc", "itemNo3n", "itemNh3n",
        "itemPop", "itemDtn", "itemDtp", "itemToc",
    ]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # Group by (ptNo, obs_date) to separate surface (min depth) vs deep/bottom (max depth)
    recs = []
    for (pt, dt), g in df.groupby(["ptNo", "obs_date"]):
        g_sorted = g.sort_values("wmdep", na_position="last")
        surf = g_sorted.iloc[0]
        deep = g_sorted.iloc[-1]

        strat_dt = (
            float(surf["itemTemp"] - deep["itemTemp"])
            if len(g_sorted) >= 2 and pd.notna(surf["itemTemp"]) and pd.notna(deep["itemTemp"])
            else np.nan
        )
        bottom_do = float(g_sorted["itemDoc"].min()) if g_sorted["itemDoc"].notna().any() else np.nan
        tn = float(surf["itemTn"]) if pd.notna(surf["itemTn"]) else np.nan
        tp = float(surf["itemTp"]) if pd.notna(surf["itemTp"]) else np.nan
        np_ratio = (tn / tp) if (pd.notna(tn) and pd.notna(tp) and tp > 0.001) else np.nan

        recs.append(
            {
                "ptNo": pt,
                "obs_date": dt,
                "k16_tn": tn,
                "k16_tp": tp,
                "k16_np_ratio": np_ratio,
                "k16_po4p": float(surf["itemPop"]) if "itemPop" in surf and pd.notna(surf["itemPop"]) else np.nan,
                "k16_nh3n": float(surf["itemNh3n"]) if "itemNh3n" in surf and pd.notna(surf["itemNh3n"]) else np.nan,
                "k16_no3n": float(surf["itemNo3n"]) if "itemNo3n" in surf and pd.notna(surf["itemNo3n"]) else np.nan,
                "k16_surf_do": float(surf["itemDoc"]) if pd.notna(surf["itemDoc"]) else np.nan,
                "k16_bottom_do": bottom_do,
                "k16_strat_dt": strat_dt,
                "k16_surf_ph": float(surf["itemPh"]) if pd.notna(surf["itemPh"]) else np.nan,
                "k16_surf_ss": float(surf["itemSs"]) if pd.notna(surf["itemSs"]) else np.nan,
                "k16_surf_ec": float(surf["itemEc"]) if pd.notna(surf["itemEc"]) else np.nan,
                "k16_surf_toc": float(surf["itemToc"]) if "itemToc" in surf and pd.notna(surf["itemToc"]) else np.nan,
                "k16_surf_chla": float(surf["itemCloa"]) if pd.notna(surf["itemCloa"]) else np.nan,
            }
        )
    out = pd.DataFrame(recs).sort_values(["ptNo", "obs_date"]).reset_index(drop=True)
    out.to_csv(CACHE_8TB / "k16_daecheong_biogeochem_clean.csv", index=False, encoding="utf-8-sig")
    print(f"Parsed K16 biogeochem table: {out.shape}, dates {out.obs_date.min().date()} ~ {out.obs_date.max().date()}")
    return out


def attach_causal_k16(eng: pd.DataFrame, k16: pd.DataFrame, lag_days: int = 7) -> tuple[pd.DataFrame, list[str]]:
    """As-of merge latest K16 observation strictly <= issue_at - lag_days (zero lab-turnaround leakage!)."""
    k16_cols = [c for c in k16.columns if c.startswith("k16_")]

    # Lake-wide mean across all 6 B-stations per obs_date as fallback when site's exact B-station is missing
    lake_k16 = k16.groupby("obs_date")[k16_cols].mean().reset_index().sort_values("obs_date")
    lake_k16["avail_at"] = lake_k16["obs_date"] + pd.Timedelta(days=lag_days)

    parts = []
    for site in SITES:
        b_code = SITE_TO_B[site]
        g_eng = eng[eng["site_id"] == site].sort_values("issue_at").copy()
        g_k16 = k16[k16["ptNo"] == b_code].sort_values("obs_date").copy()
        g_k16["avail_at"] = g_k16["obs_date"] + pd.Timedelta(days=lag_days)

        merged = pd.merge_asof(
            g_eng,
            g_k16[["avail_at", "obs_date"] + k16_cols].rename(columns={"obs_date": "k16_obs_date"}),
            left_on="issue_at",
            right_on="avail_at",
            direction="backward",
            tolerance=pd.Timedelta(days=65),
        )
        # Fill any remaining sparse gaps with lake-wide causal mean
        merged_lake = pd.merge_asof(
            g_eng[["issue_at"]],
            lake_k16[["avail_at"] + k16_cols],
            left_on="issue_at",
            right_on="avail_at",
            direction="backward",
            tolerance=pd.Timedelta(days=65),
        )
        for c in k16_cols:
            merged[c] = merged[c].fillna(pd.Series(merged_lake[c].values, index=merged.index))
        merged["k16_age_days"] = (merged["issue_at"] - merged["k16_obs_date"]).dt.days
        merged = merged.drop(columns=["avail_at"], errors="ignore")
        parts.append(merged)

    full = pd.concat(parts, ignore_index=True).sort_values(["site_id", "issue_at"]).reset_index(drop=True)
    # Derived limnological ratios
    full["k16_log_tp"] = np.log1p(full["k16_tp"].clip(lower=0) * 1000.0)  # ug/L log
    full["k16_log_ss"] = np.log1p(full["k16_surf_ss"].clip(lower=0))
    full["k16_hypoxia_flag"] = (full["k16_bottom_do"] < 3.0).astype(float)
    k16_feats = k16_cols + ["k16_log_tp", "k16_log_ss", "k16_hypoxia_flag"]
    return full, k16_feats


def eval_classification(data: pd.DataFrame, feat_cols: list[str], tune_tau: bool = True):
    parts = []
    gains = []
    for year in [2022, 2023, 2024, 2025]:
        cutoff = pd.Timestamp(year, 1, 1)
        tr = data[(data["issue_at"] + pd.Timedelta(days=9) < cutoff) & (data["target_available_at"] < cutoff)]
        va = data[data["issue_at"].dt.year == year].copy()
        lgb_m, pl = m02.fit_predict_lgb(tr, va, feat_cols, seed=42)
        _, px = m02.fit_predict_xgb(tr, va, feat_cols, seed=42)
        _, plr = m02.fit_predict_logreg(tr, va, feat_cols)
        pe = 0.45 * pl + 0.45 * px + 0.10 * plr
        va["p0"], va["p1"], va["p2"] = pe[:, 0], pe[:, 1], pe[:, 2]
        parts.append(va)
        if year <= 2024:
            gains.append(pd.Series(lgb_m.booster_.feature_importance(importance_type="gain"), index=feat_cols))

    oof = pd.concat(parts, ignore_index=True)
    dev = oof[oof["year"].isin([2022, 2023, 2024])].copy()
    b0_fpr = m02.evaluate_predictions(dev, "last_band")["high_FPR"]

    best_tau = 0.18
    if tune_tau:
        best_sc = -1.0
        p_mat = dev[["p0", "p1", "p2"]].to_numpy()
        for tau in np.round(np.arange(0.14, 0.50, 0.02), 2):
            dev["_tmp"] = m02.probs_to_band(p_mat, tau_high=tau, tau_watch=0.42)
            m = m02.evaluate_predictions(dev, "_tmp", "p2")
            if m["high_FPR"] <= b0_fpr + 0.025:
                sc = m["new_high_onset_hit"] * 0.15 + m["pooled_macro_f1"]
                if sc > best_sc:
                    best_sc, best_tau = sc, float(tau)

    full_mat = oof[["p0", "p1", "p2"]].to_numpy()
    oof["pred"] = m02.probs_to_band(full_mat, tau_high=best_tau, tau_watch=0.42)
    r_dev = m02.evaluate_predictions(oof[oof["year"].isin([2022, 2023, 2024])], "pred", "p2")
    r_all = m02.evaluate_predictions(oof, "pred", "p2")
    mean_gain = pd.concat(gains, axis=1).mean(axis=1).sort_values(ascending=False)
    return r_dev, r_all, best_tau, mean_gain


def eval_regressions_with_k16(full: pd.DataFrame, base_feats: list[str], k16_feats: list[str]):
    from common import find_data_root
    samples = pd.read_csv(find_data_root() / "processed" / "samples.csv", parse_dates=["date"])
    chla_lkp = samples[["site", "date", "chla"]].dropna(subset=["chla"]).rename(
        columns={"site": "site_id", "date": "target_sample_date", "chla": "target_chla"}
    ).drop_duplicates(["site_id", "target_sample_date"])
    df = full.merge(chla_lkp, on=["site_id", "target_sample_date"], how="left", validate="m:1")

    rows = []
    for fset_name, fcols in [
        ("No_K16_Top15", list(dict.fromkeys(base_feats + ["chla_last", "log_chla_last"]))),
        ("With_K16_Nutrients", list(dict.fromkeys(base_feats + ["chla_last", "log_chla_last"] + k16_feats))),
    ]:
        for tname, tcol, lcol, use_log in [
            ("log1p_cells", "log_target_cells", "log_cells_last", False),
            ("chla_mg_m3", "target_chla", "chla_last", True),
        ]:
            sub = df.dropna(subset=[tcol, lcol]).copy()
            parts = []
            for year in [2022, 2023, 2024, 2025]:
                cutoff = pd.Timestamp(year, 1, 1)
                tr = sub[(sub["issue_at"] + pd.Timedelta(days=9) < cutoff) & (sub["target_available_at"] < cutoff)]
                va = sub[sub["issue_at"].dt.year == year].copy()
                y_tr = np.log1p(np.maximum(0.0, tr[tcol].to_numpy(dtype=float))) if use_log else tr[tcol].to_numpy(dtype=float)

                ridge = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=20.0))
                ridge.fit(tr[fcols], y_tr)
                m_l = lgb.LGBMRegressor(n_estimators=120, learning_rate=0.035, max_depth=3, num_leaves=7, min_child_samples=15, subsample=0.8, colsample_bytree=0.75, reg_alpha=0.5, reg_lambda=3.0, random_state=42, verbose=-1, n_jobs=1)
                m_l.fit(tr[fcols], y_tr)
                m_x = xgb.XGBRegressor(n_estimators=120, learning_rate=0.035, max_depth=3, min_child_weight=8, subsample=0.8, colsample_bytree=0.75, reg_alpha=0.5, reg_lambda=4.0, random_state=42, n_jobs=1)
                m_x.fit(tr[fcols], y_tr)
                p = 0.45 * m_l.predict(va[fcols]) + 0.45 * m_x.predict(va[fcols]) + 0.10 * ridge.predict(va[fcols])
                va["pred"] = np.expm1(np.clip(p, 0, 6)) if use_log else np.clip(p, 0, 14)
                parts.append(va)
            oof = pd.concat(parts, ignore_index=True)
            for sc_name, g in [("All_Sites_2022_2025", oof), ("Chudong_추동_2022_2025", oof[oof["site_id"] == "추동"])]:
                yt, yp = g[tcol].to_numpy(float), g["pred"].to_numpy(float)
                rows.append({
                    "target": tname, "scope": sc_name, "feature_set": fset_name, "n": len(g),
                    "RMSE": round(float(np.sqrt(mean_squared_error(yt, yp))), 4),
                    "MAE": round(float(mean_absolute_error(yt, yp)), 4),
                    "R2": round(float(r2_score(yt, yp)), 4),
                    "Spearman_r": round(float(spearmanr(yt, yp)[0]), 4),
                })
    return pd.DataFrame(rows)


def main():
    eng = pd.read_csv(
        CACHE_8TB / "weekly_expanded_all_sources.csv",
        parse_dates=["issue_at", "target_date", "target_sample_date", "target_available_at"],
    )
    k16 = build_k16_biogeochem_table()
    full, k16_feats = attach_causal_k16(eng, k16, lag_days=7)
    full.to_csv(CACHE_8TB / "weekly_master_with_k16.csv", index=False, encoding="utf-8-sig")

    # Summary stats of newly acquired K16 real stratification & nutrients
    print("\n=== K16 COVERAGE & PHYSICAL STRATIFICATION SUMMARY (2017-2026) ===")
    sub_cov = full[full["target_band"].notna()]
    print("K16 match rate on labeled weeks:", round(100 * sub_cov["k16_tp"].notna().mean(), 1), "%")
    print(sub_cov.groupby("site_id")[["k16_tn", "k16_tp", "k16_np_ratio", "k16_strat_dt", "k16_bottom_do", "k16_surf_ph"]].median().round(3).to_string())

    data = full.dropna(subset=["target_band", "cells_last"]).copy()
    data["target_band"] = data["target_band"].astype(int)
    data["last_band"] = data["last_band"].astype(int)

    rank_prev = pd.read_csv(OUT_TABLES / "expanded_feature_ranking.csv")
    prev_top15 = list(rank_prev.head(15)["feature"])
    all_57 = list(rank_prev["feature"])
    all_with_k16 = list(dict.fromkeys(all_57 + k16_feats))

    rows = []
    # Compare Prev Top-15 vs Prev Top-15 + K16 vs Full 74 -> Pruned Top-15 / Top-18 / Top-22
    r_dev, r_all, tau, g_full = eval_classification(data, all_with_k16)
    for sp, r in [("Dev_2022_2024", r_dev), ("Rolling_2022_2025", r_all)]:
        rows.append({"feature_set": "All74_WithK16", "n_features": len(all_with_k16), "tau": tau, "split": sp, **r})

    for name, cols in [
        ("Prev_Top15_NoK16", prev_top15),
        ("Prev_Top15+K16_Key5", prev_top15 + ["k16_tp", "k16_np_ratio", "k16_strat_dt", "k16_bottom_do", "k16_surf_ph"]),
        ("Master_Top15_WithK16", list(g_full.head(15).index)),
        ("Master_Top20_WithK16", list(g_full.head(20).index)),
    ]:
        rd, ra, t, _ = eval_classification(data, cols)
        for sp, r in [("Dev_2022_2024", rd), ("Rolling_2022_2025", ra)]:
            rows.append({"feature_set": name, "n_features": len(cols), "tau": t, "split": sp, **r})

    cls_df = pd.DataFrame(rows)
    cls_df.to_csv(OUT_TABLES / "k16_nutrient_classification_benchmark.csv", index=False, encoding="utf-8-sig")

    gain_out = g_full.rename("dev22_24_lgb_gain").reset_index().rename(columns={"index": "feature"})
    gain_out.to_csv(OUT_TABLES / "master_74_feature_ranking.csv", index=False, encoding="utf-8-sig")

    reg_df = eval_regressions_with_k16(full, prev_top15, k16_feats)
    reg_df.to_csv(OUT_TABLES / "k16_nutrient_regression_benchmark.csv", index=False, encoding="utf-8-sig")

    show = ["split", "feature_set", "n_features", "tau", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP", "high_AUROC"]
    print("\n=== K16 NUTRIENT & STRATIFICATION CLASSIFICATION BENCHMARK ===")
    print(cls_df[show].to_string(index=False))
    print("\n=== TOP 20 FEATURES OUT OF ALL 74 (INCLUDING REAL K16 NUTRIENTS & STRATIFICATION) ===")
    print(gain_out.head(20).to_string(index=False))
    print("\n=== K16 IMPACT ON 7-DAY REGRESSION (log(cells) & Chl-a) ===")
    print(reg_df.to_string(index=False))


if __name__ == "__main__":
    main()
