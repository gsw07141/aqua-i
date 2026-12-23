"""채수 편향, 시차, 공식 상태 변화와 소규모 시간순 기준선을 비교한다."""

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    mean_absolute_error,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from utils import MID, OUT, SITES, TABLE, log, save


def table(df, name):
    save(df.reset_index(), TABLE / (name + ".csv"))


def describe(df, name):
    x = df.select_dtypes("number")
    d = x.describe().T
    d["skew"] = x.skew()
    d["excess_kurtosis"] = x.kurt()
    d["missing"] = x.isna().sum()
    d["iqr_flags"] = (
        (x < d["25%"] - 1.5 * (d["75%"] - d["25%"])) | (x > d["75%"] + 1.5 * (d["75%"] - d["25%"]))
    ).sum()
    table(d.rename_axis("field"), name)


def macro(y, p):
    cm = np.bincount(3 * y.astype(int) + p.astype(int), minlength=9).reshape(3, 3)
    denom = cm.sum(0) + cm.sum(1)
    f = np.divide(2 * cm.diagonal(), denom, out=np.zeros(3), where=denom > 0)
    return f.mean(), cm[2, 2] / cm[2].sum() if cm[2].sum() else np.nan


def compare(w):
    """고정 규제와 한 번의 개발 분할. 최종 기간은 적합·튜닝에 사용하지 않는다."""
    a = w.dropna(subset=["target_band", "cells_last"]).copy()
    a["log_last"] = np.log1p(a.cells_last)
    a["log_target"] = np.log1p(a.target_cells)
    for site in SITES:
        a[site] = (a.site_id == site).astype(int)
    start = pd.Timestamp("2023-01-01")
    train = a[(a.issue_at + pd.Timedelta(days=9) < start) & (a.target_available_at < start)]
    val = a[(a.issue_at >= start) & (a.issue_at < "2025-01-01")].copy()
    assert train.target_available_at.max() < val.issue_at.min()
    seasonal = SITES + ["season_sin", "season_cos"]
    fresh = seasonal + ["log_last", "cells_age_days"]

    def fit(t, v, cols, mode="multi"):
        if mode == "ridge":
            pipe = make_pipeline(StandardScaler(), Ridge(alpha=1))
            return pipe.fit(t[cols], t.log_target)
        y = t.target_band.astype(int)
        assert y.nunique() == 3
        pipe = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=2000))
        if mode == "binary":
            return pipe.fit(t[cols], y.ge(1)).predict_proba(v[cols])[:, 1]
        return pipe.fit(t[cols], y).predict(v[cols])

    from rolling import run

    run(w, a, fit, seasonal, fresh, macro)
    val["B0"] = val.last_band
    val["B1"] = fit(train, val, seasonal)
    val["B2"] = fit(train, val, fresh)
    for site in SITES:
        sel = val.site_id == site
        val.loc[sel, "separate"] = fit(train[train.site_id == site], val[sel], fresh[3:])
    conf = []
    for model in ["B0", "B1", "B2", "separate"]:
        for name, g in [("전체", val), *val.groupby("site_id")]:
            cm = confusion_matrix(g.target_band, g[model], labels=[0, 1, 2])
            for actual, counts in enumerate(cm):
                conf.append([model, name, actual, *counts])
    save(
        pd.DataFrame(conf, columns=["model", "site", "observed", "pred_0", "pred_1", "pred_2"]),
        TABLE / "dev_confusion.csv",
    )
    scores = []
    for name, sub in [
        ("all", val),
        ("exact", val[val.lead_days == 7]),
        ("recent", val[val.cells_age_days <= 14]),
    ]:
        for model in ["B0", "B1", "B2", "separate"]:
            for site, g in sub.groupby("site_id"):
                f, r = macro(g.target_band.to_numpy(), g[model].to_numpy())
                scores.append(
                    [
                        name,
                        model,
                        site,
                        len(g),
                        f,
                        r,
                        (g[model] == g.target_band).mean(),
                        (g.target_band == 2).sum(),
                    ]
                )
    scores = pd.DataFrame(
        scores,
        columns=["subset", "model", "site", "n", "macro_f1", "high_recall", "accuracy", "high_n"],
    )
    save(scores, TABLE / "baseline_scores.csv")
    save(
        val[
            [
                "site_id",
                "issue_at",
                "target_band",
                "lead_days",
                "cells_age_days",
                "B0",
                "B1",
                "B2",
                "separate",
            ]
        ],
        MID / "development_predictions.csv",
    )
    avg = scores.groupby(["subset", "model"]).agg(
        n=("n", "sum"),
        macro_f1=("macro_f1", "mean"),
        high_recall=("high_recall", "mean"),
        high_n=("high_n", "sum"),
    )
    table(avg, "baseline_summary")
    # 4주 달력 블록을 같은 지점 집합으로 함께 복원 추출한다.
    weeks = pd.date_range("2023-01-02", "2024-12-30", freq="W-MON")
    rng = np.random.default_rng(20261223)
    block = weeks.get_indexer(val.issue_at) // 4
    ix = [np.flatnonzero(block == i) for i in range((len(weeks) + 3) // 4)]
    arr = val[["target_band", "B1", "B2"]].to_numpy(int)
    site = val.site_id.to_numpy()
    diffs = []
    for _ in range(2000):
        ids = np.concatenate([ix[j] for j in rng.integers(0, len(ix), len(ix))])
        vals = []
        for name in SITES:
            g = arr[ids[site[ids] == name]]
            if len(set(g[:, 0])) == 3:
                vals.append(macro(g[:, 0], g[:, 2])[0] - macro(g[:, 0], g[:, 1])[0])
        if len(vals) == 3:
            diffs.append(np.mean(vals))
    result = [
        [
            "H01",
            len(train),
            len(val),
            "B2-B1 macro-F1",
            avg.loc[("all", "B2"), "macro_f1"] - avg.loc[("all", "B1"), "macro_f1"],
            *np.quantile(diffs, [0.025, 0.975]),
            len(diffs),
        ]
    ]
    sensitivity = []
    for h, features, added in [
        ("H03", fresh + ["air_temp_7d"], ["water_temp_last"]),
        (
            "H04",
            fresh + ["air_temp_7d", "outflow_7d", "dam_rain_7d", "inflow_7d"],
            ["dam_rain_7d_prev", "inflow_7d_prev"],
        ),
    ]:
        t = train.dropna(subset=features + added)
        v = val.dropna(subset=features + added)
        for name, cols in [("base", features), ("plus", features + added)]:
            if h == "H03":
                p = fit(t, v, cols, "binary")
                y = v.target_band.ge(1)
                results = {"AP": average_precision_score(y, p), "Brier": brier_score_loss(y, p)}
            else:
                regression = fit(t, v, cols, "ridge")
                p = regression.predict(v[cols])
                results = {"log_MAE": mean_absolute_error(v.log_target, p)}
            if h == "H03":
                results["positive_share"] = y.mean()
            else:
                coefs = dict(zip(cols, regression[-1].coef_))
                for year in sorted(v.issue_at.dt.year.unique()):
                    idx = v.issue_at.dt.year == year
                    sensitivity.append(
                        dict(
                            spec=name,
                            dev_year=year,
                            n=idx.sum(),
                            log_MAE=mean_absolute_error(v.loc[idx, "log_target"], p[idx]),
                            **{k: coefs[k] for k in cols if k.startswith(("dam_rain", "inflow"))},
                        )
                    )
            for metric, value in results.items():
                result.append([h, len(t), len(v), name + "_" + metric, value, np.nan, np.nan, 0])
    save(pd.DataFrame(sensitivity), TABLE / "lag_sensitivity.csv")
    save(
        pd.DataFrame(
            result,
            columns=[
                "test",
                "train",
                "dev",
                "metric",
                "value",
                "interval_low",
                "interval_high",
                "bootstrap_n",
            ],
        ),
        TABLE / "hypothesis_checks.csv",
    )


def main():
    s = pd.read_csv(OUT / "samples.csv", parse_dates=["date", "published"])
    w = pd.read_csv(
        OUT / "weekly_integrated.csv",
        parse_dates=["issue_at", "target_available_at", "target_sample_date"],
    )
    d = pd.read_csv(OUT / "alerts_daily.csv", parse_dates=["date"])
    s["publication_lag"] = (s.published - s.date).dt.days
    s["sample_gap"] = s.groupby("site").date.diff().dt.days
    s["year"] = s.date.dt.year
    s["month"] = s.date.dt.month
    s["high"] = (s.cells >= 10000).where(s.cells.notna()).astype(float)
    s["season"] = s.month.map(lambda m: ["겨울", "봄", "여름", "가을"][m % 12 // 3])
    describe(s, "sample_stats")
    describe(w, "weekly_stats")
    for keys, name in [
        (["site"], "by_site"),
        (["site", "year"], "by_year"),
        (["site", "month"], "by_month"),
        (["site", "season"], "by_season"),
    ]:
        g = s.groupby(keys).agg(
            n=("cells", "count"),
            median=("cells", "median"),
            peak=("cells", "max"),
            high_n=("high", "sum"),
            high_share=("high", "mean"),
            temp=("water_temp", "mean"),
            delay=("publication_lag", "median"),
            max_gap=("sample_gap", "max"),
        )
        if name == "by_year":
            g["change_pp"] = g.groupby(level=0).high_share.diff() * 100
            g["median_growth_pct"] = (
                g.groupby(level=0)["median"]
                .pct_change(fill_method=None)
                .replace([np.inf, -np.inf], np.nan)
                * 100
            )
        table(g, name)
    table(
        d.assign(year=d.date.dt.year)
        .groupby(["site", "year", "stage"])
        .size()
        .unstack(fill_value=0),
        "stage_days",
    )
    paired = w.dropna(subset=["state_asof", "state_t7"])
    table(pd.crosstab(paired.state_asof, paired.state_t7), "stage_transitions")
    table(pd.crosstab(w.target_band, w.state_t7), "band_vs_state")
    measure = s.merge(d, on=["site", "date"], validate="1:1")
    table(pd.crosstab(measure.band, measure.stage), "sample_vs_stage")
    table(pd.crosstab(w.issue_at.dt.year, w.target_band), "target_year")
    changes = s.assign(delta_log=s.groupby("site").log_cells.diff())
    save(
        changes[(changes.sample_gap <= 9) & changes.delta_log.notna()]
        .sort_values("delta_log", ascending=False)[
            ["site", "date", "sample_gap", "delta_log", "cells"]
        ]
        .head(12),
        TABLE / "jumps.csv",
    )
    z = w.assign(target_log=np.log1p(w.target_cells), last_log=np.log1p(w.cells_last))
    cols = [
        "target_log",
        "last_log",
        "water_temp_last",
        "air_temp_7d",
        "wind_7d",
        "sunshine_7d",
        "era_solar_7d",
        "dam_rain_7d",
        "inflow_7d",
        "outflow_7d",
        "level_last",
        "storage_pct_7d",
        "inflow_7d_prev",
    ]
    z = z.loc[z.target_cells.notna() & z.cells_age_days.le(14), cols]
    for method in ("pearson", "spearman"):
        table(z.corr(method=method).rename_axis("field"), method)
    m = z.notna().astype(int)
    table((m.T @ m).rename_axis("field"), "pair_n")
    # 계절 비교는 동일 연도·지점의 차이를 낸 뒤 연도마다 한 표를 부여한다.
    comp = s[s.month.between(6, 10)].copy()
    comp["late"] = comp.month.isin([8, 9])
    change = comp.groupby(["year", "site", "late"]).log_cells.median().unstack().dropna()
    yearly = (change[True] - change[False]).groupby("year").mean()
    yearly = yearly[yearly != 0]
    table(yearly.rename("late_diff"), "season_year")
    p = binomtest((yearly > 0).sum(), len(yearly)).pvalue
    log(
        "8~9월 대 6·7·10월 연별 차이 중앙값 %.4f, 양수 %d/%d, 양측 부호검정 p=%.6g",
        yearly.median(),
        (yearly > 0).sum(),
        len(yearly),
        p,
    )
    compare(w)
    log("주간 경보 유지 %s/%s", sum(paired.state_asof == paired.state_t7), len(paired))


if __name__ == "__main__":
    main()
