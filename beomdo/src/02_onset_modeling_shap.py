"""02 | Leak-Free Temporal Modeling, Ablation, Cost-Sensitive Onset Tuning & TreeSHAP.

Strictly follows the zero-leakage temporal protocol:
- Train boundary: (issue_at + 9 days < eval_year_start) & (target_available_at < eval_year_start)
- Internal Dev: Expanding window 2022, 2023, 2024
- Logged Dev Check: 2025 (reported separately)
- Blind Holdout: 2026 (NEVER used for training, tuning, or evaluation here)
"""

from __future__ import annotations

import warnings
import numpy as np
import pandas as pd
import lightgbm as lgb
import xgboost as xgb
import shap
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

from common import CACHE_8TB, OUT_TABLES, SITES, macro_f1_3class

warnings.filterwarnings("ignore")

# Strictly live-operational feature groups (no ERA5 reanalysis, no future leakage)
FEAT_BASE = [
    "is_회남",
    "is_문의",
    "is_추동",
    "season_sin",
    "season_cos",
    "log_cells_last",
    "cells_age_days",
    "cells_momentum_1w",
]

FEAT_THERMAL = [
    "water_temp_last",
    "water_temp_mean2",
    "water_temp_trend",
    "air_temp_7d",
    "air_temp_delta_1w",
    "air_temp_21d_mean",
    "air_water_grad",
    "water_heat_excess_25",
    "water_opt_band",
]

FEAT_HYDRO_WEATHER = [
    "sunshine_7d",
    "wind_7d",
    "log_rain_7d",
    "log_rain_antecedent_14d",
    "log_inflow_7d",
    "log_outflow_7d",
    "log_inflow_prev",
    "storage_pct_7d",
    "inflow_recession_ratio",
    "residence_proxy",
    "post_monsoon_bloom_idx",
    "solar_calm_idx",
    "washout_idx",
]

FEAT_SPATIAL = [
    "log_cells_회남",
    "log_cells_문의",
    "log_cells_추동",
    "upstream_log_cells",
    "upstream_gap",
    "lake_max_log_cells",
    "lake_high_sites_cnt",
    "lake_watch_sites_cnt",
]

ALL_FEATURES = FEAT_BASE + FEAT_THERMAL + FEAT_HYDRO_WEATHER + FEAT_SPATIAL

FEATURE_LABELS_KO = {
    "log_cells_last": "직전 채수 log(세포수)",
    "cells_age_days": "최근 채수 경과일",
    "cells_momentum_1w": "1주 세포수 증감률",
    "water_temp_last": "최근 현장 수온 (°C)",
    "water_temp_mean2": "최근 2회 평균 수온",
    "water_temp_trend": "수온 상승 추세",
    "air_temp_7d": "직전 7일 평균기온",
    "air_temp_delta_1w": "1주 기온 변화",
    "air_temp_21d_mean": "최근 3주 평균기온",
    "air_water_grad": "기온-수온 차",
    "water_heat_excess_25": "수온 25°C 초과분",
    "water_opt_band": "남조류 최적수온 지수",
    "sunshine_7d": "7일 누적 일조시간",
    "wind_7d": "7일 평균 풍속",
    "log_rain_7d": "직전 7일 강수량(log)",
    "log_rain_antecedent_14d": "선행 2~3주 강수(log)",
    "log_inflow_7d": "7일 댐 유입량(log)",
    "log_outflow_7d": "7일 총방류량(log)",
    "log_inflow_prev": "2주전 댐 유입량(log)",
    "storage_pct_7d": "댐 저수율 (%)",
    "inflow_recession_ratio": "홍수 감수 지수",
    "residence_proxy": "체류시간 프록시",
    "post_monsoon_bloom_idx": "장마후 폭염·정체 지수",
    "solar_calm_idx": "일조·무풍 성층 지수",
    "washout_idx": "홍수 세척(Washout) 지수",
    "log_cells_회남": "상류 회남 세포수(log)",
    "log_cells_문의": "중류 문의 세포수(log)",
    "log_cells_추동": "하류 추동 세포수(log)",
    "upstream_log_cells": "상류 최대 세포수(log)",
    "upstream_gap": "상류-자지점 농도차",
    "lake_max_log_cells": "대청호 전체 최대 세포수",
    "lake_high_sites_cnt": "대청호 경계지점 수",
    "lake_watch_sites_cnt": "대청호 관심이상 지점 수",
    "season_sin": "계절 위상 (sin)",
    "season_cos": "계절 위상 (cos)",
    "is_회남": "지점: 회남(상류)",
    "is_문의": "지점: 문의(중류)",
    "is_추동": "지점: 추동(하류)",
}


def fit_predict_lgb(train_df, val_df, feat_cols, seed=42):
    X_tr = train_df[feat_cols].copy()
    y_tr = train_df["target_band"].astype(int).to_numpy()
    X_va = val_df[feat_cols].copy()
    sw = compute_sample_weight("balanced", y_tr)
    # Slightly soften extreme weight ratio for stability
    sw = np.power(sw, 0.75)

    model = lgb.LGBMClassifier(
        objective="multiclass",
        num_class=3,
        n_estimators=140,
        learning_rate=0.035,
        max_depth=3,
        num_leaves=7,
        min_child_samples=15,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.75,
        reg_alpha=0.5,
        reg_lambda=3.0,
        random_state=seed,
        verbose=-1,
        n_jobs=1,
    )
    model.fit(X_tr, y_tr, sample_weight=sw)
    probs = model.predict_proba(X_va)
    return model, probs


def fit_predict_xgb(train_df, val_df, feat_cols, seed=42):
    X_tr = train_df[feat_cols].copy()
    y_tr = train_df["target_band"].astype(int).to_numpy()
    X_va = val_df[feat_cols].copy()
    sw = np.power(compute_sample_weight("balanced", y_tr), 0.75)

    model = xgb.XGBClassifier(
        objective="multi:softprob",
        num_class=3,
        n_estimators=140,
        learning_rate=0.035,
        max_depth=3,
        min_child_weight=8,
        subsample=0.8,
        colsample_bytree=0.75,
        reg_alpha=0.5,
        reg_lambda=4.0,
        eval_metric="mlogloss",
        random_state=seed,
        n_jobs=1,
    )
    model.fit(X_tr, y_tr, sample_weight=sw)
    probs = model.predict_proba(X_va)
    return model, probs


def fit_predict_logreg(train_df, val_df, feat_cols):
    pipe = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(C=0.5, max_iter=2000),
    )
    y_tr = train_df["target_band"].astype(int).to_numpy()
    pipe.fit(train_df[feat_cols], y_tr)
    return pipe, pipe.predict_proba(val_df[feat_cols])


def probs_to_band(probs: np.ndarray, tau_high: float = 0.35, tau_watch: float = 0.40) -> np.ndarray:
    """Hierarchical operational threshold rule: check High (>=10k) first, then Watch+ (>=1k)."""
    p_high = probs[:, 2]
    p_watch_plus = probs[:, 1] + probs[:, 2]
    pred = np.zeros(len(probs), dtype=int)
    pred[p_watch_plus >= tau_watch] = 1
    pred[p_high >= tau_high] = 2
    return pred


def evaluate_predictions(df: pd.DataFrame, pred_col: str, prob_high_col: str | None = None) -> dict:
    y = df["target_band"].astype(int).to_numpy()
    p = df[pred_col].astype(int).to_numpy()
    pooled_f1, f1_per_class = macro_f1_3class(y, p)

    site_f1s = []
    for _, g in df.groupby("site_id"):
        if g["target_band"].nunique() == 3:
            site_f1s.append(macro_f1_3class(g["target_band"], g[pred_col])[0])
    site_macro = float(np.mean(site_f1s)) if site_f1s else np.nan

    # High-concentration (>=10,000) metrics
    y_hi = y >= 2
    p_hi = p >= 2
    tp = int(np.sum(p_hi & y_hi))
    fn = int(np.sum((~p_hi) & y_hi))
    fp = int(np.sum(p_hi & (~y_hi)))
    tn = int(np.sum((~p_hi) & (~y_hi)))
    fpr_hi = fp / (fp + tn) if (fp + tn) else np.nan
    rec_hi = tp / (tp + fn) if (tp + fn) else np.nan
    prec_hi = tp / (tp + fp) if (tp + fp) else np.nan

    # New High-Concentration Onsets (actual_prev_band < 2 AND target_band >= 2)
    paired = df["actual_prev_band"].notna()
    new_hi = paired & (df["actual_prev_band"] < 2) & (df["target_band"] >= 2)
    new_hi_n = int(new_hi.sum())
    new_hi_hit = int((new_hi & (df[pred_col] >= 2)).sum())

    # New Watch+ Onsets (actual_prev_band < 1 AND target_band >= 1)
    new_wa = paired & (df["actual_prev_band"] < 1) & (df["target_band"] >= 1)
    new_wa_n = int(new_wa.sum())
    new_wa_hit = int((new_wa & (df[pred_col] >= 1)).sum())

    # Catastrophic miss: Actual >= 10,000 predicted as < 1,000
    high_as_low = int(np.sum((y == 2) & (p == 0)))

    ap_hi = (
        float(average_precision_score(y_hi.astype(int), df[prob_high_col]))
        if prob_high_col and prob_high_col in df.columns and y_hi.sum() > 0
        else np.nan
    )
    auc_hi = (
        float(roc_auc_score(y_hi.astype(int), df[prob_high_col]))
        if prob_high_col and prob_high_col in df.columns and y_hi.sum() > 0
        else np.nan
    )

    return {
        "n": len(df),
        "pooled_macro_f1": round(pooled_f1, 4),
        "site_macro_f1": round(site_macro, 4),
        "f1_high": round(float(f1_per_class[2]), 4),
        "high_TP": tp,
        "high_FN": fn,
        "high_FP": fp,
        "high_TN": tn,
        "high_recall": round(rec_hi, 4),
        "high_precision": round(prec_hi, 4) if not np.isnan(prec_hi) else np.nan,
        "high_FPR": round(fpr_hi, 4),
        "new_high_onset_hit": new_hi_hit,
        "new_high_onset_n": new_hi_n,
        "new_high_onset_recall": round(new_hi_hit / new_hi_n, 4) if new_hi_n else np.nan,
        "new_watch_onset_hit": new_wa_hit,
        "new_watch_onset_n": new_wa_n,
        "high_as_low_miss": high_as_low,
        "high_AP": round(ap_hi, 4) if not np.isnan(ap_hi) else np.nan,
        "high_AUROC": round(auc_hi, 4) if not np.isnan(auc_hi) else np.nan,
    }


def run_expanding_cv(df: pd.DataFrame, years: list[int]):
    """Run expanding-window temporal CV and collect OOF predictions + OOF TreeSHAP values."""
    oof_parts = []
    shap_parts = []
    ablation_parts = {k: [] for k in ["A0_Base", "A1_Thermal", "A2_HydroWeather", "A3_FullSpatial"]}

    ablation_sets = {
        "A0_Base": FEAT_BASE,
        "A1_Thermal": FEAT_BASE + FEAT_THERMAL,
        "A2_HydroWeather": FEAT_BASE + FEAT_THERMAL + FEAT_HYDRO_WEATHER,
        "A3_FullSpatial": ALL_FEATURES,
    }

    base_junseong = ["is_회남", "is_문의", "is_추동", "season_sin", "season_cos", "log_cells_last", "cells_age_days"]

    for year in years:
        cutoff = pd.Timestamp(year, 1, 1)
        train = df[(df["issue_at"] + pd.Timedelta(days=9) < cutoff) & (df["target_available_at"] < cutoff)].copy()
        val = df[df["issue_at"].dt.year == year].copy()
        assert train["target_available_at"].max() < val["issue_at"].min(), f"Leakage detected in {year}!"

        # Baselines
        val["B0_Persistence"] = val["last_band"].astype(int)
        _, p_b2 = fit_predict_logreg(train, val, base_junseong)
        val["B2_Logistic"] = np.argmax(p_b2, axis=1)
        val["prob_B2_high"] = p_b2[:, 2]

        # Physics + Spatial Models
        lgb_mod, p_lgb = fit_predict_lgb(train, val, ALL_FEATURES, seed=42)
        xgb_mod, p_xgb = fit_predict_xgb(train, val, ALL_FEATURES, seed=42)
        _, p_lr_full = fit_predict_logreg(train, val, ALL_FEATURES)

        p_ens = 0.45 * p_lgb + 0.45 * p_xgb + 0.10 * p_lr_full

        val["M1_LGBM"] = np.argmax(p_lgb, axis=1)
        val["M2_XGB"] = np.argmax(p_xgb, axis=1)
        val["M3_Ensemble"] = np.argmax(p_ens, axis=1)

        val["prob_LGBM_high"] = p_lgb[:, 2]
        val["prob_XGB_high"] = p_xgb[:, 2]
        val["prob_ENS_0"] = p_ens[:, 0]
        val["prob_ENS_1"] = p_ens[:, 1]
        val["prob_ENS_2"] = p_ens[:, 2]
        val["prob_ENS_watch_plus"] = p_ens[:, 1] + p_ens[:, 2]

        # Out-of-fold TreeSHAP for class 2 (High >=10,000) using LightGBM (exact temporal model!)
        explainer = shap.TreeExplainer(lgb_mod)
        sv = explainer.shap_values(val[ALL_FEATURES])
        # Handle shap >= 0.45 3D array (n, features, classes) or list of 3 arrays
        if isinstance(sv, list):
            sv_high = np.asarray(sv[2])
            base_high = float(explainer.expected_value[2])
        else:
            sv_high = np.asarray(sv)[:, :, 2]
            base_high = float(explainer.expected_value[2])

        shap_df = pd.DataFrame(sv_high, columns=ALL_FEATURES, index=val.index)
        shap_df["site_id"] = val["site_id"].values
        shap_df["issue_at"] = val["issue_at"].values
        shap_df["year"] = year
        shap_df["target_band"] = val["target_band"].values
        shap_df["actual_prev_band"] = val["actual_prev_band"].values
        shap_df["last_band"] = val["last_band"].values
        shap_df["prob_ENS_2"] = val["prob_ENS_2"].values
        shap_df["base_value_high"] = base_high
        shap_parts.append(shap_df)

        # Feature-group ablation using identical LGBM+XGB blend
        for ab_name, ab_cols in ablation_sets.items():
            _, pl = fit_predict_lgb(train, val, ab_cols, seed=42)
            _, px = fit_predict_xgb(train, val, ab_cols, seed=42)
            pe = 0.5 * pl + 0.5 * px
            sub_ab = val[["site_id", "issue_at", "year", "target_band", "actual_prev_band"]].copy()
            sub_ab["pred"] = np.argmax(pe, axis=1)
            sub_ab["prob_high"] = pe[:, 2]
            sub_ab["prob_watch_plus"] = pe[:, 1] + pe[:, 2]
            ablation_parts[ab_name].append(sub_ab)

        oof_parts.append(val)

    oof = pd.concat(oof_parts, ignore_index=True)
    shap_all = pd.concat(shap_parts, ignore_index=True)
    ablation_oofs = {k: pd.concat(v, ignore_index=True) for k, v in ablation_parts.items()}
    return oof, shap_all, ablation_oofs


def main():
    eng = pd.read_csv(
        CACHE_8TB / "weekly_engineered.csv",
        parse_dates=["issue_at", "target_date", "target_sample_date", "target_available_at"],
    )
    # Match exact labeled subset used in Junseong's benchmark
    data = eng.dropna(subset=["target_band", "cells_last"]).copy()
    data["target_band"] = data["target_band"].astype(int)
    data["last_band"] = data["last_band"].astype(int)

    # Strict discipline: 2022-2024 internal dev; 2025 logged separately; 2026 UNTOUCHED!
    oof_all, shap_all, ab_oofs = run_expanding_cv(data, years=[2022, 2023, 2024, 2025])

    dev = oof_all[oof_all["year"].isin([2022, 2023, 2024])].copy()
    log25 = oof_all[oof_all["year"] == 2025].copy()

    # Tune operational decision threshold ONLY on 2022-2024 internal dev!
    # Target: maximize New High Onset hits + pooled macro F1 while keeping FPR <= B0_FPR + 0.03
    b0_dev = evaluate_predictions(dev, "B0_Persistence")
    fpr_cap = b0_dev["high_FPR"] + 0.025

    frontier_rows = []
    best_tau = 0.35
    best_score = -1.0
    for tau in np.round(np.arange(0.12, 0.62, 0.02), 2):
        p_mat = dev[["prob_ENS_0", "prob_ENS_1", "prob_ENS_2"]].to_numpy()
        dev["_tmp"] = probs_to_band(p_mat, tau_high=tau, tau_watch=0.42)
        m = evaluate_predictions(dev, "_tmp", "prob_ENS_2")
        m["tau_high"] = tau
        frontier_rows.append(m)
        if m["high_FPR"] <= fpr_cap:
            # Composite score favoring new-onset detection + macro F1
            score = m["new_high_onset_hit"] * 0.15 + m["pooled_macro_f1"]
            if score > best_score:
                best_score = score
                best_tau = float(tau)

    frontier_df = pd.DataFrame(frontier_rows)
    frontier_df.to_csv(OUT_TABLES / "threshold_frontier_dev22_24.csv", index=False, encoding="utf-8-sig")

    # Apply the 2022-2024 locked threshold to all OOF rows (2022-2024 dev and 2025 logged check)
    for split_df in (oof_all, dev, log25):
        p_mat = split_df[["prob_ENS_0", "prob_ENS_1", "prob_ENS_2"]].to_numpy()
        split_df["M3_OnsetTuned"] = probs_to_band(p_mat, tau_high=best_tau, tau_watch=0.42)

    print(f"Locked dev (2022-2024) threshold tau_high = {best_tau:.2f} (B0 FPR = {b0_dev['high_FPR']:.4f})")

    # Model benchmark comparison table
    model_specs = [
        ("B0_Persistence", None),
        ("B2_Logistic", "prob_B2_high"),
        ("M1_LGBM", "prob_LGBM_high"),
        ("M2_XGB", "prob_XGB_high"),
        ("M3_Ensemble", "prob_ENS_2"),
        ("M3_OnsetTuned", "prob_ENS_2"),
    ]
    bench_rows = []
    for split_name, sub_df in [
        ("Dev_2022_2024", dev),
        ("Logged_2025", log25),
        ("Rolling_2022_2025", oof_all),
    ]:
        for mname, pcol in model_specs:
            res = evaluate_predictions(sub_df, mname, pcol)
            res["split"] = split_name
            res["model"] = mname
            res["tau_high"] = best_tau if mname == "M3_OnsetTuned" else np.nan
            bench_rows.append(res)
    bench_df = pd.DataFrame(bench_rows)
    bench_df.to_csv(OUT_TABLES / "model_benchmark.csv", index=False, encoding="utf-8-sig")

    # Feature-group ablation table on 2022-2024 dev + 2022-2025 rolling
    ab_rows = []
    for split_name, yrs in [("Dev_2022_2024", [2022, 2023, 2024]), ("Rolling_2022_2025", [2022, 2023, 2024, 2025])]:
        for ab_name, ab_df in ab_oofs.items():
            sub = ab_df[ab_df["year"].isin(yrs)].copy()
            # Also evaluate with locked tau_high for fair onset sensitivity
            sub["pred_tuned"] = np.where(
                sub["prob_high"] >= best_tau,
                2,
                np.where(sub["prob_watch_plus"] >= 0.42, 1, 0),
            )
            res = evaluate_predictions(sub, "pred_tuned", "prob_high")
            res["split"] = split_name
            res["ablation"] = ab_name
            ab_rows.append(res)
    ab_df_out = pd.DataFrame(ab_rows)
    ab_df_out.to_csv(OUT_TABLES / "ablation_study.csv", index=False, encoding="utf-8-sig")

    # Global & Site-Specific SHAP Summary (using 2022-2025 OOF exact temporal SHAP)
    shap_global = pd.DataFrame(
        {
            "feature": ALL_FEATURES,
            "label_ko": [FEATURE_LABELS_KO.get(f, f) for f in ALL_FEATURES],
            "mean_abs_shap_all": [float(np.abs(shap_all[f]).mean()) for f in ALL_FEATURES],
            **{
                f"mean_abs_shap_{s}": [
                    float(np.abs(shap_all.loc[shap_all["site_id"] == s, f]).mean())
                    for f in ALL_FEATURES
                ]
                for s in SITES
            },
        }
    ).sort_values("mean_abs_shap_all", ascending=False)
    shap_global.to_csv(OUT_TABLES / "shap_importance_by_site.csv", index=False, encoding="utf-8-sig")

    # Extract concrete New-Onset Case Studies (where Persistence MISSED, our model CAUGHT!)
    onset_cases = oof_all[
        oof_all["actual_prev_band"].notna()
        & (oof_all["actual_prev_band"] < 2)
        & (oof_all["target_band"] >= 2)
    ].copy()
    case_rows = []
    for idx, row in onset_cases.iterrows():
        sv_row = shap_all.loc[idx, ALL_FEATURES].astype(float)
        top_pos = sv_row.sort_values(ascending=False).head(3)
        top_str = "; ".join(
            [f"{FEATURE_LABELS_KO.get(k, k)} ({v:+.2f})" for k, v in top_pos.items()]
        )
        case_rows.append(
            {
                "site_id": row["site_id"],
                "issue_at": str(row["issue_at"])[:10],
                "target_sample_date": str(row["target_sample_date"])[:10],
                "cells_last": int(row["cells_last"]) if pd.notna(row["cells_last"]) else np.nan,
                "target_cells": int(row["target_cells"]),
                "water_temp_last": round(float(row["water_temp_last"]), 1)
                if pd.notna(row["water_temp_last"])
                else np.nan,
                "air_temp_7d": round(float(row["air_temp_7d"]), 1)
                if pd.notna(row["air_temp_7d"])
                else np.nan,
                "hoenam_cells_last": int(np.expm1(row["log_cells_회남"]))
                if pd.notna(row["log_cells_회남"])
                else np.nan,
                "B0_pred": int(row["B0_Persistence"]),
                "M3_prob_high": round(float(row["prob_ENS_2"]), 3),
                "M3_tuned_pred": int(row["M3_OnsetTuned"]),
                "caught_by_M3_missed_by_B0": int((row["M3_OnsetTuned"] >= 2) and (row["B0_Persistence"] < 2)),
                "top3_shap_drivers": top_str,
            }
        )
    case_df = pd.DataFrame(case_rows).sort_values(["caught_by_M3_missed_by_B0", "M3_prob_high"], ascending=False)
    case_df.to_csv(OUT_TABLES / "new_onset_case_studies.csv", index=False, encoding="utf-8-sig")

    # Save OOF predictions & SHAP matrix to 8TB cache for interactive visualizers
    oof_all.to_csv(CACHE_8TB / "oof_predictions_2022_2025.csv", index=False, encoding="utf-8-sig")
    shap_all.to_csv(CACHE_8TB / "oof_shap_high_2022_2025.csv", index=False, encoding="utf-8-sig")

    print("\n=== MODEL BENCHMARK (Dev 2022-2024 vs Rolling 2022-2025) ===")
    cols_show = [
        "split",
        "model",
        "pooled_macro_f1",
        "site_macro_f1",
        "high_recall",
        "high_FPR",
        "new_high_onset_hit",
        "new_high_onset_n",
        "high_as_low_miss",
        "high_AP",
    ]
    print(bench_df[cols_show].to_string(index=False))

    print("\n=== ABLATION STUDY (Feature Groups Added Sequentially) ===")
    print(
        ab_df_out[
            ["split", "ablation", "pooled_macro_f1", "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_AP"]
        ].to_string(index=False)
    )

    print("\n=== TOP 10 GLOBAL SHAP DRIVERS (Class 2: >=10,000 cells/mL) ===")
    print(shap_global.head(10).to_string(index=False))

    print("\n=== NEW HIGH-CONCENTRATION ONSET CASES ===")
    print(
        case_df[
            ["site_id", "issue_at", "cells_last", "target_cells", "B0_pred", "M3_prob_high", "M3_tuned_pred", "caught_by_M3_missed_by_B0"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
