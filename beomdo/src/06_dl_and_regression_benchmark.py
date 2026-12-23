"""06 | Deep Learning Sequence Models (LSTM, GRU, 1D-CNN) vs GBDT & Auxiliary Regressions.

Strictly enforces the zero-leakage expanding-window temporal protocol:
- Train cutoff: (issue_at + 9d < eval_year) & (target_available_at < eval_year)
- Internal Dev: 2022, 2023, 2024 (all scaling, early-stop validation, and threshold tuning strictly inside <=2024)
- Logged Forward Check: 2025 (reported transparently separately)
- Blind Holdout: 2026 (NEVER touched)
"""

from __future__ import annotations

import warnings
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import xgboost as xgb
from scipy.stats import spearmanr
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import CACHE_8TB, OUT_TABLES, SITES, find_data_root

warnings.filterwarnings("ignore")
torch.set_num_threads(4)

_spec = spec_from_file_location("m02", Path(__file__).resolve().parent / "02_onset_modeling_shap.py")
m02 = module_from_spec(_spec)
_spec.loader.exec_module(m02)


class SequenceNet(nn.Module):
    """Lightweight regularized LSTM / GRU / 1D-CNN for small-sample 4-week limnology sequences."""

    def __init__(self, in_dim: int, arch: str = "lstm", hidden: int = 32, dropout: float = 0.30):
        super().__init__()
        self.arch = arch
        if arch == "lstm":
            self.seq = nn.LSTM(in_dim, hidden, num_layers=1, batch_first=True)
            out_dim = hidden
        elif arch == "gru":
            self.seq = nn.GRU(in_dim, hidden, num_layers=1, batch_first=True)
            out_dim = hidden
        elif arch == "cnn1d":
            self.conv = nn.Sequential(
                nn.Conv1d(in_dim, hidden, kernel_size=2, padding=1),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Conv1d(hidden, hidden, kernel_size=2),
                nn.ReLU(),
                nn.AdaptiveAvgPool1d(1),
            )
            out_dim = hidden
        else:
            raise ValueError(arch)
        self.head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(out_dim, 16),
            nn.ReLU(),
            nn.Linear(16, 3),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if self.arch == "cnn1d":
            h = self.conv(x.transpose(1, 2)).squeeze(-1)
        else:
            out, _ = self.seq(x)
            h = out[:, -1, :]
        return self.head(h)


def build_sequence_tensor(full_df: pd.DataFrame, feat_cols: list[str], seq_len: int = 4) -> dict[tuple, np.ndarray]:
    """Build strictly causal (seq_len, n_feat) tensor for every (site_id, issue_at) using <= issue_at rows."""
    seq_map = {}
    for site, g in full_df.sort_values("issue_at").groupby("site_id"):
        vals = g[feat_cols].to_numpy(dtype=np.float32)
        dates = g["issue_at"].tolist()
        for i, dt in enumerate(dates):
            start = max(0, i - seq_len + 1)
            chunk = vals[start : i + 1]
            if len(chunk) < seq_len:
                pad = np.repeat(chunk[:1], seq_len - len(chunk), axis=0)
                chunk = np.vstack([pad, chunk])
            seq_map[(site, dt)] = chunk
    return seq_map


def train_predict_dl_fold(
    tr_df: pd.DataFrame,
    va_df: pd.DataFrame,
    seq_map: dict,
    arch: str,
    seeds: tuple[int, ...] = (11, 29, 47),
    epochs: int = 85,
) -> np.ndarray:
    """Train 3-seed ensemble of SequenceNet strictly on tr_df with zero leakage."""
    X_tr_raw = np.stack([seq_map[(r.site_id, r.issue_at)] for r in tr_df.itertuples()])
    X_va_raw = np.stack([seq_map[(r.site_id, r.issue_at)] for r in va_df.itertuples()])
    y_tr = tr_df["target_band"].astype(int).to_numpy()

    # Fit median imputer + standardizer strictly on training sequences!
    n_tr, seq_len, n_f = X_tr_raw.shape
    imp = SimpleImputer(strategy="median")
    scl = StandardScaler()
    X_tr_2d = scl.fit_transform(imp.fit_transform(X_tr_raw.reshape(-1, n_f)))
    X_va_2d = scl.transform(imp.transform(X_va_raw.reshape(-1, n_f)))
    X_tr = np.clip(X_tr_2d, -5.0, 5.0).reshape(n_tr, seq_len, n_f).astype(np.float32)
    X_va = np.clip(X_va_2d, -5.0, 5.0).reshape(len(va_df), seq_len, n_f).astype(np.float32)

    # Balanced class weights (softened power 0.75 matching GBDT)
    counts = np.bincount(y_tr, minlength=3).astype(np.float32)
    cw = np.power(len(y_tr) / (3.0 * np.maximum(counts, 1.0)), 0.75)
    cw_t = torch.tensor(cw, dtype=torch.float32)

    X_tr_t = torch.tensor(X_tr)
    y_tr_t = torch.tensor(y_tr, dtype=torch.long)
    X_va_t = torch.tensor(X_va)

    probs_sum = np.zeros((len(va_df), 3), dtype=np.float64)
    for seed in seeds:
        torch.manual_seed(seed)
        np.random.seed(seed)
        model = SequenceNet(n_f, arch=arch, hidden=32, dropout=0.30)
        opt = torch.optim.AdamW(model.parameters(), lr=2.5e-3, weight_decay=2e-2)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
        loss_fn = nn.CrossEntropyLoss(weight=cw_t)

        model.train()
        bs = 32
        for _ in range(epochs):
            perm = torch.randperm(n_tr)
            for i in range(0, n_tr, bs):
                idx = perm[i : i + bs]
                opt.zero_grad()
                loss = loss_fn(model(X_tr_t[idx]), y_tr_t[idx])
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.5)
                opt.step()
            sched.step()

        model.eval()
        with torch.no_grad():
            logits = model(X_va_t)
            probs = torch.softmax(logits, dim=-1).numpy()
        probs_sum += probs

    return probs_sum / len(seeds)


def run_dl_vs_gbdt_benchmark(eng: pd.DataFrame, top15_cols: list[str]) -> pd.DataFrame:
    data = eng.dropna(subset=["target_band", "cells_last"]).copy()
    data["target_band"] = data["target_band"].astype(int)
    data["last_band"] = data["last_band"].astype(int)

    # Sequence tensor built from full weekly calendar (so t-3..t lags use real weekly cadence)
    seq_map = build_sequence_tensor(eng, top15_cols, seq_len=4)

    base_junseong = ["is_회남", "is_문의", "is_추동", "season_sin", "season_cos", "log_cells_last", "cells_age_days"]
    parts = []
    for year in [2022, 2023, 2024, 2025]:
        cutoff = pd.Timestamp(year, 1, 1)
        tr = data[(data["issue_at"] + pd.Timedelta(days=9) < cutoff) & (data["target_available_at"] < cutoff)].copy()
        va = data[data["issue_at"].dt.year == year].copy()
        assert tr["target_available_at"].max() < va["issue_at"].min()

        va["B0_Persistence"] = va["last_band"].astype(int)
        _, p_b2 = m02.fit_predict_logreg(tr, va, base_junseong)
        va["B2_Logistic"] = np.argmax(p_b2, axis=1)
        va["prob_B2_2"] = p_b2[:, 2]

        # Tree models on Core38 & Top-15 Multi-Source Pruned
        _, pl38 = m02.fit_predict_lgb(tr, va, m02.ALL_FEATURES, seed=42)
        _, px38 = m02.fit_predict_xgb(tr, va, m02.ALL_FEATURES, seed=42)
        _, plr38 = m02.fit_predict_logreg(tr, va, m02.ALL_FEATURES)
        p_core38 = 0.45 * pl38 + 0.45 * px38 + 0.10 * plr38

        _, pl15 = m02.fit_predict_lgb(tr, va, top15_cols, seed=42)
        _, px15 = m02.fit_predict_xgb(tr, va, top15_cols, seed=42)
        _, plr15 = m02.fit_predict_logreg(tr, va, top15_cols)
        p_top15 = 0.45 * pl15 + 0.45 * px15 + 0.10 * plr15

        # Deep Learning sequence models (4-week window on Top-15 Multi-Source)
        p_lstm = train_predict_dl_fold(tr, va, seq_map, arch="lstm")
        p_gru = train_predict_dl_fold(tr, va, seq_map, arch="gru")
        p_cnn = train_predict_dl_fold(tr, va, seq_map, arch="cnn1d")

        for name, pm in [
            ("LGBM_Core38", pl38),
            ("XGB_Core38", px38),
            ("Ens_Core38", p_core38),
            ("Ens_Top15", p_top15),
            ("DL_LSTM", p_lstm),
            ("DL_GRU", p_gru),
            ("DL_1DCNN", p_cnn),
        ]:
            va[f"prob_{name}_0"] = pm[:, 0]
            va[f"prob_{name}_1"] = pm[:, 1]
            va[f"prob_{name}_2"] = pm[:, 2]
            va[f"pred_{name}_arg"] = np.argmax(pm, axis=1)

        parts.append(va)

    oof = pd.concat(parts, ignore_index=True)
    dev = oof[oof["year"].isin([2022, 2023, 2024])].copy()
    b0_fpr = m02.evaluate_predictions(dev, "B0_Persistence")["high_FPR"]

    # Fair Dev-only threshold tuning for each probabilistic family (capped at B0 FPR + 2.5%)
    tuned_taus = {}
    for name in ["Ens_Core38", "Ens_Top15", "DL_LSTM", "DL_GRU", "DL_1DCNN"]:
        p_mat = dev[[f"prob_{name}_0", f"prob_{name}_1", f"prob_{name}_2"]].to_numpy()
        best_tau, best_sc = 0.35, -1.0
        for tau in np.round(np.arange(0.14, 0.56, 0.02), 2):
            dev["_tmp"] = m02.probs_to_band(p_mat, tau_high=tau, tau_watch=0.42)
            m = m02.evaluate_predictions(dev, "_tmp", f"prob_{name}_2")
            if m["high_FPR"] <= b0_fpr + 0.025:
                sc = m["new_high_onset_hit"] * 0.15 + m["pooled_macro_f1"]
                if sc > best_sc:
                    best_sc, best_tau = sc, float(tau)
        tuned_taus[name] = best_tau
        full_mat = oof[[f"prob_{name}_0", f"prob_{name}_1", f"prob_{name}_2"]].to_numpy()
        oof[f"pred_{name}_tuned"] = m02.probs_to_band(full_mat, tau_high=best_tau, tau_watch=0.42)

    oof.to_csv(CACHE_8TB / "oof_gbdt_vs_dl_2022_2025.csv", index=False, encoding="utf-8-sig")

    specs = [
        ("B0_Persistence", "Baseline", "B0_Persistence", None, np.nan),
        ("B2_Logistic", "Linear", "B2_Logistic", "prob_B2_2", np.nan),
        ("LGBM_Core38", "Tree (GBDT)", "pred_LGBM_Core38_arg", "prob_LGBM_Core38_2", np.nan),
        ("XGB_Core38", "Tree (GBDT)", "pred_XGB_Core38_arg", "prob_XGB_Core38_2", np.nan),
        ("Ens_Core38_Tuned", "Tree Ensemble", "pred_Ens_Core38_tuned", "prob_Ens_Core38_2", tuned_taus["Ens_Core38"]),
        ("Ens_Top15_Pruned", "Tree Ensemble (Top-15)", "pred_Ens_Top15_tuned", "prob_Ens_Top15_2", tuned_taus["Ens_Top15"]),
        ("DL_LSTM", "Deep Learning (4w)", "pred_DL_LSTM_tuned", "prob_DL_LSTM_2", tuned_taus["DL_LSTM"]),
        ("DL_GRU", "Deep Learning (4w)", "pred_DL_GRU_tuned", "prob_DL_GRU_2", tuned_taus["DL_GRU"]),
        ("DL_1DCNN", "Deep Learning (4w)", "pred_DL_1DCNN_tuned", "prob_DL_1DCNN_2", tuned_taus["DL_1DCNN"]),
    ]

    rows = []
    for sp_name, sub in [
        ("Dev_2022_2024", oof[oof["year"].isin([2022, 2023, 2024])]),
        ("Logged_2025", oof[oof["year"] == 2025]),
        ("Rolling_2022_2025", oof),
    ]:
        for mname, family, pcol, probcol, tau in specs:
            res = m02.evaluate_predictions(sub, pcol, probcol)
            rows.append({"split": sp_name, "family": family, "model": mname, "tau_high": tau, **res})
    out_df = pd.DataFrame(rows)
    out_df.to_csv(OUT_TABLES / "full_model_comparison_gbdt_vs_dl.csv", index=False, encoding="utf-8-sig")
    return out_df


def run_auxiliary_regressions(eng: pd.DataFrame, top15_cols: list[str]) -> pd.DataFrame:
    """7-day ahead regression for (1) log1p(target_cells) and (2) target_chla (mg/m^3), with Lee & Kim (2021) Chudong benchmark."""
    data_root = find_data_root()
    samples = pd.read_csv(data_root / "processed" / "samples.csv", parse_dates=["date"])
    chla_lookup = samples[["site", "date", "chla"]].dropna(subset=["chla"]).rename(
        columns={"site": "site_id", "date": "target_sample_date", "chla": "target_chla"}
    )
    chla_lookup = chla_lookup.drop_duplicates(["site_id", "target_sample_date"])

    df = eng.merge(chla_lookup, on=["site_id", "target_sample_date"], how="left", validate="m:1")
    reg_feats = list(dict.fromkeys(top15_cols + ["chla_last", "log_chla_last", "water_temp_last", "air_temp_7d"]))

    all_metrics = []
    oof_store = {}

    for target_name, target_col, last_col, use_log in [
        ("log1p_cells", "log_target_cells", "log_cells_last", False),
        ("chla_mg_m3", "target_chla", "chla_last", True),
    ]:
        sub = df.dropna(subset=[target_col, last_col]).copy()
        parts = []
        for year in [2022, 2023, 2024, 2025]:
            cutoff = pd.Timestamp(year, 1, 1)
            tr = sub[(sub["issue_at"] + pd.Timedelta(days=9) < cutoff) & (sub["target_available_at"] < cutoff)]
            va = sub[sub["issue_at"].dt.year == year].copy()
            y_tr_raw = tr[target_col].to_numpy(dtype=float)
            y_tr = np.log1p(np.maximum(0.0, y_tr_raw)) if use_log else y_tr_raw

            # 1. Persistence baseline
            va["pred_B0"] = va[last_col].to_numpy(dtype=float)

            # 2. Ridge Regression
            ridge = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=15.0))
            ridge.fit(tr[reg_feats], y_tr)
            p_r = ridge.predict(va[reg_feats])

            # 3. LightGBM Regressor
            m_lgb = lgb.LGBMRegressor(
                n_estimators=120, learning_rate=0.035, max_depth=3, num_leaves=7,
                min_child_samples=15, subsample=0.8, colsample_bytree=0.75,
                reg_alpha=0.5, reg_lambda=3.0, random_state=42, verbose=-1, n_jobs=1,
            )
            m_lgb.fit(tr[reg_feats], y_tr)
            p_l = m_lgb.predict(va[reg_feats])

            # 4. XGBoost Regressor
            m_xgb = xgb.XGBRegressor(
                n_estimators=120, learning_rate=0.035, max_depth=3, min_child_weight=8,
                subsample=0.8, colsample_bytree=0.75, reg_alpha=0.5, reg_lambda=4.0,
                random_state=42, n_jobs=1,
            )
            m_xgb.fit(tr[reg_feats], y_tr)
            p_x = m_xgb.predict(va[reg_feats])

            p_ens = 0.45 * p_l + 0.45 * p_x + 0.10 * p_r

            if use_log:
                va["pred_Ridge"] = np.expm1(np.clip(p_r, 0, 6))
                va["pred_LGBM"] = np.expm1(np.clip(p_l, 0, 6))
                va["pred_XGB"] = np.expm1(np.clip(p_x, 0, 6))
                va["pred_Ensemble"] = np.expm1(np.clip(p_ens, 0, 6))
            else:
                va["pred_Ridge"] = np.clip(p_r, 0, 14)
                va["pred_LGBM"] = np.clip(p_l, 0, 14)
                va["pred_XGB"] = np.clip(p_x, 0, 14)
                va["pred_Ensemble"] = np.clip(p_ens, 0, 14)
            parts.append(va)

        oof_r = pd.concat(parts, ignore_index=True)
        oof_store[target_name] = oof_r

        for scope_name, g in [
            ("All_Sites_2022_2025", oof_r),
            ("Dev_2022_2024", oof_r[oof_r["year"].isin([2022, 2023, 2024])]),
            ("Chudong_추동_2022_2025", oof_r[oof_r["site_id"] == "추동"]),
            ("Munui_문의_2022_2025", oof_r[oof_r["site_id"] == "문의"]),
            ("Hoenam_회남_2022_2025", oof_r[oof_r["site_id"] == "회남"]),
        ]:
            y_true = g[target_col].to_numpy(dtype=float)
            for mcol, mlabel in [
                ("pred_B0", "B0_Persistence"),
                ("pred_Ridge", "Ridge"),
                ("pred_LGBM", "LGBM_Reg"),
                ("pred_XGB", "XGB_Reg"),
                ("pred_Ensemble", "AQUA_I_Ensemble"),
            ]:
                y_pred = g[mcol].to_numpy(dtype=float)
                rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
                mae = float(mean_absolute_error(y_true, y_pred))
                r2 = float(r2_score(y_true, y_pred))
                rho = float(spearmanr(y_true, y_pred)[0])
                all_metrics.append(
                    {
                        "target": target_name,
                        "scope": scope_name,
                        "model": mlabel,
                        "n": len(g),
                        "RMSE": round(rmse, 4),
                        "MAE": round(mae, 4),
                        "R2": round(r2, 4),
                        "Spearman_r": round(rho, 4),
                    }
                )

    oof_store["log1p_cells"][["site_id", "issue_at", "year", "log_target_cells", "pred_B0", "pred_Ensemble"]].to_csv(
        CACHE_8TB / "oof_reg_cells_2022_2025.csv", index=False, encoding="utf-8-sig"
    )
    oof_store["chla_mg_m3"][["site_id", "issue_at", "year", "target_chla", "pred_B0", "pred_Ensemble"]].to_csv(
        CACHE_8TB / "oof_reg_chla_2022_2025.csv", index=False, encoding="utf-8-sig"
    )

    reg_df = pd.DataFrame(all_metrics)
    reg_df.to_csv(OUT_TABLES / "auxiliary_regression_benchmark.csv", index=False, encoding="utf-8-sig")
    return reg_df


def main():
    eng = pd.read_csv(
        CACHE_8TB / "weekly_expanded_all_sources.csv",
        parse_dates=["issue_at", "target_date", "target_sample_date", "target_available_at"],
    )
    rank_df = pd.read_csv(OUT_TABLES / "expanded_feature_ranking.csv")
    top15_cols = list(rank_df.head(15)["feature"])

    print("Running GBDT vs Deep Learning (LSTM, GRU, 1D-CNN) benchmark on identical splits...")
    cmp_df = run_dl_vs_gbdt_benchmark(eng, top15_cols)

    print("\n=== FULL MODEL COMPARISON: BASELINE vs GBDT vs DEEP LEARNING (2022-2025 Rolling) ===")
    cols = [
        "split", "family", "model", "pooled_macro_f1", "site_macro_f1",
        "high_recall", "high_FPR", "new_high_onset_hit", "new_high_onset_n", "high_as_low_miss", "high_AP", "high_AUROC",
    ]
    print(cmp_df[cmp_df["split"].isin(["Dev_2022_2024", "Rolling_2022_2025"])][cols].to_string(index=False))

    print("\nRunning Auxiliary 7-Day Regression Benchmark (log1p(cells) & Chl-a)...")
    reg_df = run_auxiliary_regressions(eng, top15_cols)
    print("\n=== AUXILIARY REGRESSION BENCHMARK (All Sites & Chudong vs Lee & Kim 2021) ===")
    print(
        reg_df[
            reg_df["scope"].isin(["All_Sites_2022_2025", "Chudong_추동_2022_2025"])
            & reg_df["model"].isin(["B0_Persistence", "Ridge", "AQUA_I_Ensemble"])
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
