"""Horizon-specific comparisons. Never pass outcome columns into a ranking rule."""

from itertools import combinations
import numpy as np
import pandas as pd
from core import check, KEY
from metrics import event_scores


def rule(d, age=14):
    return d.cells_age_days.le(age) & d.state_asof.lt(2) & d.last_band.gt(d.state_asof)


def seasonal(train, test, label, kind="median"):
    # Fallback to the site and then the overall training statistic if a month is absent.
    col = ["site_id", "month"]
    monthly = train.groupby(col)[label].agg(kind)
    local = train.groupby("site_id")[label].agg(kind)
    m = monthly.reindex(pd.MultiIndex.from_frame(test[col])).to_numpy()
    alt = test.site_id.map(local).fillna(getattr(train[label], kind)()).to_numpy()
    return np.where(np.isfinite(m), m, alt), int(np.isnan(m).sum())


def counts(g, signal, shown=None):
    known = g.event.notna()
    f = np.asarray(signal, bool)
    eligible = np.ones(len(g), bool) if shown is None else np.asarray(shown, bool)
    result = event_scores(g.event[known].astype(bool).to_numpy(), (f & eligible)[known])
    actual = g.event.eq(1).to_numpy()
    show_neg = (known.to_numpy() & ~actual & eligible).sum()
    return dict(
        n=int(known.sum()),
        issues=len(g),
        shown=int(eligible.sum()),
        shown_known=int((known & eligible).sum()),
        skipped_positive=int((~eligible & actual).sum()),
        signals=int((f & eligible).sum()),
        shown_negative=int(show_neg),
        shown_fpr=result["fp"] / show_neg if show_neg else np.nan,
        **result,
    )


def possible_indices(scores, k):
    """All top-k sets, allowing exact ties only at the boundary. Small by design (three sites)."""
    s = np.asarray(scores, float)
    check(np.isfinite(s).all() and 0 < k <= len(s) <= 3, "순위 입력")
    cut = np.sort(s)[-k]
    sure = np.flatnonzero(s > cut)
    tied = np.flatnonzero(s == cut)
    return [list(sure) + list(j) for j in combinations(tied, k - len(sure))]


def weekly_budget(d, scores, k):
    """Rank everyone first. Labels are looked up only after the weekly sets are fixed."""
    check(not d.duplicated(KEY).any(), "점검 중복")
    g = d[["issue_at", "site_id", "event"]].copy()
    g["rank_score"] = np.asarray(scores, float)
    rows = []
    for date, z in g.groupby("issue_at"):
        sets = possible_indices(z.rank_score, min(k, len(z)))
        y = z.event.to_numpy(float)
        known = np.isfinite(y)
        hits, fp, missing, anyhit = [], [], [], []
        for picked in sets:
            hits.append(int(np.sum(y[picked] == 1)))
            fp.append(int(np.sum(y[picked] == 0)))
            missing.append(int(np.sum(~known[picked])))
            anyhit.append(int(hits[-1] > 0))
        r = dict(
            issue_at=date,
            available=len(z),
            jobs=min(k, len(z)),
            boundary_tie=int(len(sets) > 1),
            known=int(known.sum()),
            complete=int(known.all()),
            positive=int(np.sum(y == 1)),
            positive_week=int((y == 1).any()),
        )
        for tag, a in [
            ("hits", hits),
            ("non_event", fp),
            ("unknown", missing),
            ("week_hits", anyhit),
        ]:
            r[tag + "_min"] = min(a)
            r[tag + "_max"] = max(a)
        r["miss_min"] = r["positive"] - max(hits)
        r["miss_max"] = r["positive"] - min(hits)
        rows.append(r)
    return pd.DataFrame(rows)


def budget_total(z):
    check(not z.empty and z.issue_at.is_unique, "예산 집계 발행일")
    s = z.drop(columns="issue_at").sum().astype(int).to_dict()
    check(
        s["hits_min"] + s["miss_max"] == s["positive"] == s["hits_max"] + s["miss_min"],
        "적중과 누락",
    )
    return dict(weeks=len(z), **s)


def mae(y, p):
    check(
        np.isfinite(np.asarray(p)).all() and np.isfinite(np.asarray(y)).all(),
        "회귀 예측 또는 정답",
    )
    return float(np.abs(np.asarray(y) - np.asarray(p)).mean())
