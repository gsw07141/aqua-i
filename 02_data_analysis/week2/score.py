"""같은 발행일·지점 표본으로 비교하고, 판정할 근거가 없는 지표는 비운다."""

import numpy as np
import pandas as pd
from panel import FOCUS, KEY, LOCAL, SITES, save
from sklearn.metrics import average_precision_score


def frac(a, b):
    return float(a / b) if b else np.nan


def confusion(g, k):
    return np.bincount(
        k * g.truth.to_numpy(dtype=int) + g.pred.to_numpy(dtype=int), minlength=k * k
    ).reshape(k, k)


def macro(cm):
    if (cm.sum(1) == 0).any():
        return np.nan
    return (2 * np.diag(cm) / (cm.sum(1) + cm.sum(0))).mean()


def score(g, task):
    k = 2 if task == "up" else 3
    cm = confusion(g, k)
    fs = [macro(confusion(z, k)) for _, z in g.groupby("site_id")]
    result = {
        "n": len(g),
        "weeks": g.issue_at.nunique(),
        "accuracy": frac(cm.trace(), len(g)),
        "site_macro": np.mean(fs) if len(fs) == 3 else np.nan,
        "pooled_macro": macro(cm),
    }
    if task == "cells":
        targets = [
            ("high", g.truth.eq(2), g.pred.eq(2), g.p2),
            ("above_1k", g.truth.ge(1), g.pred.ge(1), g.p1 + g.p2),
        ]
    elif task == "stage":
        targets = [
            (
                "up",
                g.truth.gt(g.prev),
                g.pred.gt(g.prev),
                g.p1 * g.prev.eq(0) + g.p2 * g.prev.lt(2),
            ),
            ("alert2", g.truth.eq(2), g.pred.eq(2), g.p2),
        ]
    else:
        targets = [("up", g.truth.eq(1), g.pred.eq(1), g.p1)]
    for name, y, flag, prob in targets:
        tp = int((y & flag).sum())
        fp = int((~y & flag).sum())
        fn = int((y & ~flag).sum())
        tn = int((~y & ~flag).sum())
        assert tp + fp + fn + tn == len(g)
        entry = y if name == "up" else y & g.prev.lt(1 if name == "above_1k" else 2)
        yield {
            **result,
            "event": name,
            "positive": tp + fn,
            "TP": tp,
            "FN": fn,
            "FP": fp,
            "TN": tn,
            "recall": frac(tp, tp + fn),
            "precision": frac(tp, tp + fp),
            "fpr": frac(fp, fp + tn),
            "prevalence": y.mean(),
            "ap": average_precision_score(y, prob) if y.nunique() == 2 else np.nan,
            "brier": ((prob - y.astype(float)) ** 2).mean(),
            "entry": int(entry.sum()),
            "entry_dates": g.loc[entry, "issue_at"].nunique(),
            "entry_hit": int((entry & flag).sum()),
            "extreme_as_low": cm[2, 0] if k == 3 else np.nan,
        }


def cases(g, task):
    g = g.copy()
    if task == "cells":
        g["positive"] = g.truth.eq(2)
        g["flag"] = g.pred.eq(2)
        g["new_entry"] = g.positive & g.prev.lt(2)
    elif task == "stage":
        g["positive"] = g.truth.gt(g.prev)
        g["flag"] = g.pred.gt(g.prev)
    else:
        g["positive"] = g.truth.eq(1)
        g["flag"] = g.pred.eq(1)
    g["result"] = np.select(
        [g.positive & g.flag, g.positive, g.flag], ["TP", "FN", "FP"], default="TN"
    )
    return g


def scores(pred):
    all_rows, periods, sites, matrices, slices, errors = [], [], [], [], [], []
    for (task, model), full in pred.groupby(["task", "model"], sort=False):
        test = full.dropna(subset="truth").copy()
        meta = {"task": task, "model": model, "external": test.has_external.iloc[0]}
        expected = 296 if task == "cells" else 624
        assert len(test) == expected
        for row in score(test, task):
            all_rows.append({**meta, **row})
        for year, g in [("2022-24", test[test.year.le(2024)]), *test.groupby("year")]:
            for row in score(g, task):
                periods.append({**meta, "year": year, **row})
        for site, g in test.groupby("site_id"):
            for row in score(g, task):
                sites.append({**meta, "site": site, **row})
            cm = confusion(g, 2 if task == "up" else 3)
            for a, counts in enumerate(cm):
                matrices.append(
                    {
                        **meta,
                        "site": site,
                        "actual": a,
                        **{f"pred_{i}": int(n) for i, n in enumerate(counts)},
                    }
                )
        if model not in FOCUS:
            continue
        errors.append(cases(test, task))
        samples = {
            "recent14": test[test.cells_age_days.le(14)],
            "older14": test[test.cells_age_days.gt(14)],
        }
        if task == "cells":
            review = full.copy()
            review.truth = review.review
            review.prev = review.prev_review
            samples.update(
                d7=test[test.strict_d7],
                review=review,
                review_d7=review[review.strict_d7],
                review_recent=review[review.cells_age_days.le(14)],
            )
        else:
            samples.update(
                at_risk=test[test.prev.lt(2)],
                from0=test[test.prev.eq(0)],
                from1=test[test.prev.eq(1)],
            )
        for tag, g in samples.items():
            assert len(g)
            for row in score(g, task):
                slices.append({**meta, "sample": tag, **row})
    for name, rows in [
        ("scores", all_rows),
        ("by_year", periods),
        ("by_site", sites),
        ("confusion", matrices),
        ("sensitivity", slices),
    ]:
        save(pd.DataFrame(rows), name)
    errors = pd.concat(errors, ignore_index=True)
    save(errors, "error_cases", private=True)
    return pd.DataFrame(all_rows), errors


def explanations(shap, errors):
    # 보조 분석의 실측 설명은 원래의 평가행으로 제한한다.
    s = shap.dropna(subset=["truth"]).copy()
    keys = [*KEY, "task", "model"]
    s = s.merge(errors[keys + ["result"]], on=keys, how="left", validate="1:1")
    assert s.result.notna().all()
    rows = []
    for (task, model), g in s.groupby(["task", "model"]):
        cols = [x for x in g if x.startswith("shap_") and g[x].notna().any()]
        assert g[cols].notna().all().all()
        err = (g[cols].sum(axis=1) + g.bias - g.score).abs().max()
        assert err < 3e-5
        for span, v in [("all", g), *g.groupby("year")]:
            imp = v[cols].abs().mean().sort_values(ascending=False)
            for rank, (f, val) in enumerate(imp.items(), 1):
                rows.append(
                    {
                        "task": task,
                        "model": model,
                        "span": span,
                        "n": len(v),
                        "rank": rank,
                        "feature": f[5:],
                        "mean_abs_shap": val,
                        "mean_shap": v[f].mean(),
                        "max_sum_error": err,
                    }
                )
    save(s, "explanations", private=True)
    out = pd.DataFrame(rows)
    save(out, "shap_summary")
    return out


def bootstrap(errors):
    """동일한 월요일의 세 지점을 함께 뽑는 이동 블록 부트스트랩. 고정된 순차 예측만 비교한다."""
    calendar = pd.date_range(errors.issue_at.min(), errors.issue_at.max(), freq="W-MON")
    assert len(calendar) == 208
    draws = 2000
    values = []
    for length in [4, 8]:
        rng = np.random.default_rng(20261223 + length)
        start = rng.integers(0, len(calendar) - length + 1, (draws, len(calendar) // length))
        idx = (start[:, :, None] + np.arange(length)).reshape(draws, -1)
        for task in ["stage", "cells"]:
            data = errors[errors.task.eq(task)].copy()
            metrics = {}
            for name, g in data.groupby("model"):
                arr = np.zeros((len(calendar), len(SITES), 3, 3), dtype=np.int16)
                arr[
                    calendar.get_indexer(g.issue_at),
                    pd.Index(SITES).get_indexer(g.site_id),
                    g.truth.astype(int),
                    g.pred.astype(int),
                ] = 1
                assert arr.sum() == len(g)
                cm = arr[idx].sum(axis=1)
                denom = cm.sum(-1) + cm.sum(-2)
                fs = np.divide(
                    2 * np.diagonal(cm, axis1=2, axis2=3),
                    denom,
                    out=np.zeros(denom.shape),
                    where=denom > 0,
                ).mean(axis=(1, 2))
                fs[(cm.sum(-1) == 0).any(axis=(1, 2))] = np.nan
                metrics[name] = fs
            for model, base in [
                ("recent", "season"),
                ("XGB_water", "hold"),
                ("LGB_water", "hold"),
                ("XGB_weighted", "hold"),
                ("LGB_weighted", "hold"),
            ]:
                diff = metrics[model] - metrics[base]
                ok = np.isfinite(diff)
                assert ok.sum() > draws // 2
                lo, hi = np.nanquantile(diff, [0.025, 0.975])
                values.append(
                    {
                        "task": task,
                        "model": model,
                        "reference": base,
                        "weeks_per_block": length,
                        "draws": draws,
                        "valid": ok.sum(),
                        "q025": lo,
                        "q975": hi,
                    }
                )
    save(pd.DataFrame(values), "paired_intervals")


def run(pred, shap):
    result, errors = scores(pred)
    explain = explanations(shap, errors)
    bootstrap(errors)
    return result, explain


if __name__ == "__main__":
    result, importance = run(
        *(
            pd.read_csv(LOCAL / f"{n}.csv", parse_dates=["issue_at"])
            for n in ["predictions", "shap_rows"]
        )
    )
    print(
        result[result.model.isin(FOCUS) & result.event.isin(["up", "high"])][
            ["task", "model", "site_macro", "accuracy", "TP", "FN", "FP", "entry_hit", "ap"]
        ].to_string(index=False)
    )
