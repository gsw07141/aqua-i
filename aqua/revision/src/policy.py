"""Ranking is calculated from issue-time data only. Display ties explicitly."""

from itertools import groupby
import numpy as np
import pandas as pd
from core import DIRS, KEY, check, readpanel, table
from paths import local
from comparison import weekly_budget, budget_total


def queue():
    d = readpanel(DIRS[8] / "private/queue.csv")
    d["recent_band"] = np.searchsorted([1000, 10000], d.cells_last, side="right")
    d["simple"] = (~d.defer) & d.recent_band.gt(d.state_asof)
    d["simple_high"] = (~d.defer) & d.recent_band.eq(2)
    d["manual_model"] = d.official | d.review
    d["manual_rule"] = d.official | d.simple
    d["total_recheck"] = d.manual_model | d.defer
    # Match the frozen dashboard. Only an exact score tie produces a joint rank.
    level = np.select(
        [d.defer, d.rise & d.high, d.rise, d.high, d.official],
        [6, 0, 1, 2, 3],
        default=4,
    )
    d["display_score"] = np.where(d.defer, d.state_asof, d.rise_score) - 10 * level
    d["rank"] = (
        d.groupby("issue_at")
        .display_score.rank(method="min", ascending=False)
        .astype(int)
    )
    d["tied"] = d.duplicated(["issue_at", "display_score"], keep=False)
    check(d.groupby("issue_at").size().eq(3).all(), "순위 지점")
    table(
        d[
            KEY
            + [
                "simple",
                "simple_high",
                "manual_model",
                "manual_rule",
                "display_score",
                "rank",
                "tied",
            ]
        ],
        local(8) / "decisions.csv",
    )
    return d


def workload(d, out):
    rows = []
    for method in [
        "official",
        "rise",
        "high",
        "review",
        "simple",
        "manual_model",
        "manual_rule",
        "defer",
        "total_recheck",
    ]:
        a = d[d[method]]
        rows.append(
            dict(
                method=method,
                n=len(a),
                weeks=a.issue_at.nunique(),
                active=a.official.sum(),
                added=(~a.official).sum(),
                peak=a.groupby("issue_at").size().max(),
            )
        )
    result = pd.DataFrame(rows)
    table(result, out / "workload.csv")
    same = d.manual_model.eq(d.manual_rule)
    check(
        same.all() and d.total_recheck.sum() == 133 and d.manual_rule.sum() == 55,
        "지점·발행일 대상 비교",
    )
    c = d[d.manual_rule & ~d.official]
    check(len(c) == 3 and c.warn.all(), "추가 대상 확인")
    return result


def ranks(d, out):
    g = d[~d.defer].copy()
    check(
        g.issue_at.nunique() == 20
        and len(g) == 60
        and (g.tied & g["rank"].eq(1)).groupby(g.issue_at).any().sum() == 7,
        "동점 수",
    )
    check(g[g.issue_at.eq("2026-10-12")]["rank"].eq(1).sum() == 3, "공동 1위")
    summaries = []
    blocks = []
    for task in ["up", "cells"]:
        g["event"] = (
            g.warn.astype(float)
            if task == "up"
            else g.above.astype(float).where(g.target_cells.notna())
        )
        for method, scores in [
            ("display", g.display_score),
            ("latest", g.cells_last),
            ("rule", g.simple.astype(float)),
            ("model_up", g.rise_score),
            ("model_high", g.band_high),
        ]:
            for k in [1, 2]:
                z = weekly_budget(g, scores, k)
                blocks.append(z.assign(task=task, k=k, method=method))
                a = z[z.complete.eq(1)]
                summaries.append(
                    dict(
                        task=task,
                        method=method,
                        k=k,
                        pending_weeks=int(len(z) - len(a)),
                        **budget_total(a),
                    )
                )
    result = pd.DataFrame(summaries)
    table(result, out / "priority.csv")
    table(pd.concat(blocks), local(8) / "weekly_priority.csv")
    return result


def repeats(d, out):
    runs = []
    for method in ["rise", "simple", "high", "simple_high"]:
        for site, q in d.groupby("site_id"):
            q = q.sort_values("issue_at")
            official = method in ["rise", "simple"]
            known = q.up_actual.notna() if official else q.target_cells.notna()
            fp = q[method] & known & ~(q.warn if official else q.above)
            # Missing labels, a deferred item or a nonconsecutive Monday break a run.
            dates = q.loc[fp, "issue_at"].tolist()
            for _, block in groupby(
                enumerate(dates), key=lambda x: x[1] - pd.Timedelta(weeks=x[0])
            ):
                t = [b for _, b in block]
                runs.append(
                    dict(
                        method=method,
                        site_id=site,
                        start=t[0],
                        end=t[-1],
                        length=len(t),
                    )
                )
    x = pd.DataFrame(runs)
    table(x, local(8) / "fp_runs.csv")
    summary = (
        x.groupby(["method", "site_id"])
        .agg(
            runs=("length", "size"),
            total_fp=("length", "sum"),
            longest=("length", "max"),
        )
        .reset_index()
    )
    table(summary, out / "repeated_false_positives.csv")
    return summary


def lead(d, out):
    rows = []
    for method in ["rise", "simple"]:
        for h in [0, 24, 48, 168]:
            e = d[d.warn]
            hits = e[e[method]]
            rows.append(
                dict(
                    method=method,
                    required_hours=h,
                    events=len(e),
                    signals=int(d[method].sum()),
                    matched=len(hits),
                    timely=int(hits.notice_hours.ge(h).sum()),
                    event_dates=e.issue_at.nunique(),
                )
            )
    v = pd.DataFrame(rows)
    table(v, out / "lead_requirement.csv")
    check(v.timely.tolist() == [4, 0, 0, 0] * 2, "여유 시간 가정")
    # In days before an event, look back for a continuous series of signals.
    # An earlier alert for another horizon remains a false positive for that horizon.
    first = []
    for r in d[d.warn].itertuples():
        for method in ["rise", "simple"]:
            a = d[(d.site_id == r.site_id) & d.issue_at.le(r.issue_at)].sort_values(
                "issue_at"
            )
            n = 0
            for flag in a[method].iloc[::-1]:
                if not flag:
                    break
                n += 1
            first.append(
                dict(
                    site_id=r.site_id,
                    issue_at=r.issue_at,
                    method=method,
                    run_weeks=n,
                    earlier_other_target=max(0, n - 1),
                    same_horizon_hours=r.notice_hours if n else None,
                    run_start=a.issue_at.iloc[-n] if n else None,
                )
            )
    table(pd.DataFrame(first), local(8) / "prior_signals.csv")
    return v
