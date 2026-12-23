"""이전 분할·입력·적합 조건을 고정하고 검증 정답의 표본 구성만 바꾼다."""

import numpy as np
import pandas as pd
from collect import BASE, OUT
from extract import SITES, save
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from weekly import DAY, WKEY

MODELS = ["B0", "B1", "B2"]


def predict(w, start, stop):
    first = pd.Timestamp(start, 1, 1)
    known = w.cells_last.notna()
    train = w.loc[
        known
        & w.target_band.notna()
        & (w.issue_at + 9 * DAY < first)
        & (w.target_available_at < first)
    ]
    assert not train.retro_only.any() and train.target_band.nunique() == 3
    v = w[known & w.review_band.notna() & w.issue_at.dt.year.between(start, stop)].copy()
    assert (
        v.review_date.lt("2026-01-01").all() and v.issue_at.min() > train.target_available_at.max()
    )
    v["B0"] = v.last_band
    seasonal = SITES + ["season_sin", "season_cos"]
    for model, cols in [("B1", seasonal), ("B2", seasonal + ["log_last", "cells_age_days"])]:
        pipe = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=2000))
        pipe.fit(train[cols], train.target_band.astype(int))
        v[model] = pipe.predict(v[cols])
    v["train_n"] = len(train)
    return v


def validate(v, kind):
    prior = pd.read_csv(BASE / f"data/interim/{kind}_predictions.csv", parse_dates=["issue_at"])
    keys = [*WKEY, "target_band", *MODELS]
    if kind == "rolling":
        keys.append("actual_prev")
    common = v[v.target_band.notna()].rename(columns={"target_band_prev": "actual_prev"})
    pd.testing.assert_frame_equal(
        prior[keys].sort_values(WKEY).reset_index(drop=True),
        common[keys].sort_values(WKEY).reset_index(drop=True),
        check_dtype=False,
    )
    assert len(common) == (296 if kind == "rolling" else 170)


def div(n, d):
    return n / d if d else np.nan


def score(rows, kind, which, v, truth):
    if v.empty:
        return
    y = v[truth].astype(int)
    prev = v[truth + "_prev"]
    for name in MODELS:
        p = v[name].astype(int)
        cm = confusion_matrix(y, p, labels=[0, 1, 2])
        site_f1 = [
            f1_score(g[truth], g[name], labels=[0, 1, 2], average="macro", zero_division=0)
            for _, g in v.groupby("site_id")
            if g[truth].nunique() == 3
        ]
        for k in (1, 2):
            pos, flag = y.ge(k), p.ge(k)
            entry = pos & prev.lt(k)
            tp, fp = (pos & flag).sum(), (~pos & flag).sum()
            tn, fn = (~pos & ~flag).sum(), (pos & ~flag).sum()
            assert tp + fp + tn + fn == len(v)
            rows.append(
                {
                    "split": kind,
                    "subset": which,
                    "model": name,
                    "threshold": 1000 if k == 1 else 10000,
                    "n": len(v),
                    "unique_dates": v.issue_at.nunique(),
                    "n_positive": pos.sum(),
                    "site_macro": np.mean(site_f1) if len(site_f1) == 3 else np.nan,
                    "pooled_macro": f1_score(
                        y, p, average="macro", labels=[0, 1, 2], zero_division=0
                    )
                    if y.nunique() == 3
                    else np.nan,
                    "accuracy": (y == p).mean(),
                    "TP": tp,
                    "FN": fn,
                    "FP": fp,
                    "TN": tn,
                    "recall": div(tp, tp + fn),
                    "precision": div(tp, tp + fp),
                    "fpr": div(fp, fp + tn),
                    "high_as_low": cm[2, 0],
                    "entry_n": entry.sum(),
                    "entry_dates": v.loc[entry, "issue_at"].nunique(),
                    "entry_hits": (entry & flag).sum(),
                    "entry_state_pairs": v.loc[entry, "state_up"].count(),
                    "entry_state_up": v.loc[entry, "state_up"].eq(True).sum(),
                }
            )


def operational_counts(w):
    # 주간 공표 시각이 알려진 기존 자료로 더 엄격한 입력 기준을 얼마나 충족하는지 센다.
    counts = []
    for end_year in (2021, 2022, 2023, 2024, 2025):
        cutoff = pd.Timestamp(end_year + 1, 1, 1)
        for site, g in w[w.issue_at.dt.year.between(2017, end_year)].groupby("site_id"):
            usable = g.review_band.notna() & g.recent_input & g.strict_d7
            known = (
                usable
                & ~g.retro_only
                & g.target_available_at.lt(cutoff)
                & (g.issue_at + 9 * DAY < cutoff)
            )
            assert g.loc[known, "target_band"].notna().all()
            counts.append(
                {
                    "period_end": end_year,
                    "site": site,
                    "calendar": len(g),
                    "labeled": g.review_band.count(),
                    "recent_d7": usable.sum(),
                    "known_before_cutoff": known.sum(),
                    "known_high": (known & g.target_band.eq(2)).sum(),
                }
            )
    save(pd.DataFrame(counts), "eligibility")
    # 공식 단계는 최근 실측 농도와 별도이며 일별 발령 이력의 회고 재구성이다.
    states = []
    for start in (2017, 2022):
        part = w[w.issue_at.dt.year.ge(start) & w.target_date.lt("2026-01-01")].dropna(
            subset=["state_asof", "state_t7"]
        )
        for site, g in [("전체", part), *part.groupby("site_id")]:
            up = g.state_asof.lt(g.state_t7)
            enter = g.review_band.eq(2) & g.review_band_prev.lt(2)
            same = g.state_asof.eq(g.state_t7)
            states.append(
                {
                    "first_year": start,
                    "site": site,
                    "n": len(g),
                    "stable": same.sum(),
                    "persistence_accuracy": same.mean(),
                    "up": up.sum(),
                    "to1": (up & g.state_t7.eq(1)).sum(),
                    "to2": (up & g.state_t7.eq(2)).sum(),
                    "down": g.state_asof.gt(g.state_t7).sum(),
                    "up_with_band": (up & g.review_band.notna()).sum(),
                    "entry_n": enter.sum(),
                    "same_week": (enter & up).sum(),
                }
            )
    save(pd.DataFrame(states), "official_transitions")


def compare(w):
    # 2026년 발행분을 모든 학습·평가에서 먼저 제외한다.
    w = w.loc[w.issue_at.lt("2026-01-01")].copy()
    operational_counts(w)
    for site in SITES:
        w[site] = w.site_id.eq(site).astype(int)
    w["log_last"] = np.log1p(w.cells_last)
    scores = []
    for kind, data in [
        ("development", predict(w, 2023, 2024)),
        ("rolling", pd.concat([predict(w, y, y) for y in range(2022, 2026)])),
    ]:
        validate(data, kind)
        save(
            data[
                [
                    *WKEY,
                    "train_n",
                    "target_band",
                    "target_band_prev",
                    "review_band",
                    "review_band_prev",
                    "added",
                    "review_date",
                    "cells_age_days",
                    "provenance",
                    "state_asof",
                    "state_t7",
                    *MODELS,
                ]
            ],
            f"{kind}_review",
        )
        for name, v in [
            (kind, data),
            *((str(y), g) for y, g in data.groupby(data.issue_at.dt.year) if kind == "rolling"),
        ]:
            old = v.target_band.notna()
            score(scores, name, "original", v[old], "target_band")
            score(scores, name, "old_recent", v[old & v.recent_input], "target_band")
            score(scores, name, "review", v, "review_band")
            score(scores, name, "extra", v[v.added], "review_band")
            score(scores, name, "recent", v[v.recent_input], "review_band")
            score(scores, name, "d7", v[v.strict_d7], "review_band")
            score(scores, name, "d7_recent", v[v.strict_d7 & v.recent_input], "review_band")
    df = pd.DataFrame(scores)
    save(df, "sensitivity_scores")
    return df


if __name__ == "__main__":
    w = pd.read_csv(
        OUT / "weekly_review.csv",
        parse_dates=["issue_at", "review_date", "target_available_at", "target_date"],
    )
    x = compare(w)
    print(
        x[
            x.split.isin(["rolling", "development"])
            & x.subset.isin(["original", "review", "recent", "extra"])
            & x.threshold.eq(10000)
        ][
            [
                "split",
                "subset",
                "model",
                "n",
                "site_macro",
                "TP",
                "FN",
                "FP",
                "TN",
                "entry_n",
                "entry_hits",
                "entry_state_up",
            ]
        ].to_string(index=False)
    )
