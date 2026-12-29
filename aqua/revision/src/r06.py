"""Past-only choice on 2022-25 folds and paired budget comparisons.

Use all three sites at issuance to rank even when a later sample is missing.
Do not refit any model on the inspected 2026 evaluation.
"""

import numpy as np
import pandas as pd
from core import KEY, DIRS, readpanel, check, table, write, md, dump
from features import ready, masks, columns, BASE, LAG, ST, LABELS
from learn import configurations, train, forecast
from paths import local, P
from comparison import mae, counts, rule, seasonal, weekly_budget, budget_total

YEARS = range(2022, 2026)
OUTER = range(P["first_decision_year"], P["last_decision_year"] + 1)


def spec(task, name):
    return next(c for c in configurations(task) if c["name"] == name)


def estimate(w, tr, te, task, name, cols):
    check(w.loc[tr, "year"].max() < w.loc[te, "year"].min() <= 2025, "연도 경계")
    check(set(cols) <= set(columns("full", task)), "허용 변수")
    x = w[cols].to_numpy(float)
    y = w.loc[tr, LABELS[task]].to_numpy(float if task in ["count", "chla"] else int)
    model = train(spec(task, name), task, x[tr], y)
    p = forecast(model, task, x[te])
    if task == "up":
        p[w.loc[te, "state_asof"].eq(2)] = [1.0, 0.0]
    return p


def history(w, age):
    z = w.copy()
    z["log_cells"] = z.unmasked_cells.where(z.cells_age_days.le(age))
    z["stale"] = z.cells_age_days.gt(age).astype(int)
    return z


def development():
    w = ready().merge(
        readpanel(local(2) / "eligibility.csv")[
            KEY + ["count_hold", "date_hold", "press_disagree"]
        ],
        on=KEY,
        validate="1:1",
    )
    check(w.year.max() == 2025 and w.year.min() == 2017, "개발기간 전용")
    return w


def diagnostics(w, oof, out):
    """Hold out labels in both training and validation, not just in the score."""
    errors, ablation, stage = [], [], []
    b = readpanel(local(1) / "known_stages.csv").query("year==2025").set_index(KEY)
    for task in ("count", "chla", "up", "cells"):
        names = {
            "count": ["linear_recent", "rf_full"],
            "chla": ["extra_full", "linear_recent"],
            "up": ["rf_recent_bal"],
            "cells": ["lgb_recent_bal"],
        }[task]
        for yr in YEARS:
            tr, te = masks(w, task, yr)
            train_ok = tr.copy()
            eval_ok = te.copy()
            label = LABELS[task]
            if task in ("count", "chla"):
                invalid = w.count_hold if task == "count" else w.date_hold
                train_ok &= ~invalid
                eval_ok &= ~invalid
                for name in names:
                    q = oof[
                        (oof.task == task) & (oof.model == name) & (oof.year == yr)
                    ].sort_values(KEY)
                    check(
                        q[KEY]
                        .reset_index(drop=True)
                        .equals(w.loc[te, KEY].reset_index(drop=True)),
                        "같은 회귀 표본",
                    )
                    for tag, fit, score in [
                        ("original", tr, te),
                        ("evaluation_only", tr, eval_ok),
                        ("both", train_ok, eval_ok),
                    ]:
                        v = w.loc[score, KEY + [label, "fresh", "year"]].copy()
                        if tag == "both":
                            p = estimate(
                                w,
                                fit,
                                score,
                                task,
                                name,
                                columns(spec(task, name)["pack"], task),
                            )
                        else:
                            p = q.pred.to_numpy()[score[te].to_numpy()]
                        v["pred"] = p
                        v["truth"] = v[label]
                        v["task"] = task
                        v["model"] = name
                        v["strategy"] = tag
                        v["training_n"] = int(fit.sum())
                        v["removed"] = int(tr.sum() - fit.sum())
                        errors.append(v.drop(columns=label))
                for tag, fit, score in [
                    ("original", tr, te),
                    ("both", train_ok, eval_ok),
                ]:
                    v = w.loc[score, KEY + [label, "fresh", "year"]].copy()
                    v["pred"], _ = seasonal(w[fit], w[score], label)
                    v["truth"] = v[label]
                    v["task"] = task
                    v["model"] = "site_month"
                    v["strategy"] = tag
                    v["training_n"] = int(fit.sum())
                    v["removed"] = int(tr.sum() - fit.sum())
                    errors.append(v.drop(columns=label))
            name = names[0]
            base = BASE + (ST if task == "up" else [])
            packs = {
                "site_calendar": base,
                "recent": base + LAG,
                "temperature": base + LAG + ["temp"],
                "chlorophyll": base + LAG + ["log_chla"],
            }
            for pack, cols in packs.items():
                v = w[eval_ok]
                y = v[label].to_numpy()
                pred = estimate(w, train_ok, eval_ok, task, name, cols)
                if task in ["up", "cells"]:
                    value = (pred[:, -1] - (y == (1 if task == "up" else 2))) ** 2
                    unit = "score_mse"
                else:
                    value = np.abs(pred - y)
                    unit = "mae"
                for flag, mask in [
                    ("all", np.ones(len(v), bool)),
                    ("shown", v.fresh.to_numpy()),
                ]:
                    ablation.append(
                        dict(
                            task=task,
                            model=name,
                            year=yr,
                            pack=pack,
                            scope=flag,
                            n=int(mask.sum()),
                            fitted=int(train_ok.sum()),
                            metric=unit,
                            loss=float(value[mask].mean()),
                        )
                    )
            if task == "up" and yr == 2025:
                # Hold the target definition fixed while changing only known current state.
                other = w.copy()
                other.loc[te, "current"] = b.board_stage.reindex(
                    pd.MultiIndex.from_frame(w.loc[te, KEY])
                ).to_numpy()
                other.loc[te, "state_asof"] = other.loc[te, "current"]
                for tag, data in [("effective", w), ("board_only", other)]:
                    score = estimate(data, tr, te, task, name, columns("recent", task))[
                        :, 1
                    ]
                    a = w[te].copy()
                    a["event"] = a.up
                    stage.append(
                        dict(scenario=tag, threshold=0.2, **counts(a, score >= 0.2))
                    )
                    stage.append(
                        dict(
                            scenario=tag + "_shown",
                            threshold=0.2,
                            **counts(a, score >= 0.2, a.fresh),
                        )
                    )
    err = pd.concat(errors, ignore_index=True)
    check(err.year.max() == 2025, "회귀 연도")
    table(err, local(6) / "regression_oof.csv")
    group = ["task", "model", "strategy"]
    rows = []
    for (task, name, tag), d in err.groupby(group):
        for period, k in [*d.groupby("year"), ("all", d)]:
            rows.append(
                dict(
                    task=task,
                    model=name,
                    strategy=tag,
                    year=period,
                    n=len(k),
                    training_removed_total_across_folds=int(
                        k.groupby("year").removed.first().sum()
                    ),
                    mae=mae(k.truth, k.pred),
                    fresh_mae=mae(k[k.fresh].truth, k[k.fresh].pred),
                )
            )
    e = pd.DataFrame(rows)
    table(e, out / "regression_sensitivity.csv")
    a = pd.DataFrame(ablation)
    check(
        a.groupby(["task", "year", "scope"])[["n", "fitted"]]
        .nunique()
        .eq(1)
        .all()
        .all(),
        "변수 비교 공통 표본",
    )
    table(a, out / "feature_ablation_years.csv")
    a["total"] = a.loss * a.n
    v = (
        a.groupby(["task", "model", "scope", "metric", "pack"])
        .agg(n=("n", "sum"), total=("total", "sum"))
        .reset_index()
    )
    v["loss"] = v.total / v.n
    v = v.pivot(
        index=["task", "model", "scope", "metric", "n"], columns="pack", values="loss"
    ).reset_index()
    v["delta_temp"] = v.temperature - v.recent
    v["delta_chla"] = v.chlorophyll - v.recent
    table(v, out / "feature_ablation.csv")
    table(pd.DataFrame(stage), out / "board_sensitivity.csv")
    return e, e.query("task=='count' and year=='all'").pivot(
        index="model", columns="strategy", values="mae"
    ).reset_index()


def outputs(w, task, oof):
    """Cross-fit each fixed family and age using only earlier truth and forecast all sites."""
    cols = KEY + [
        "year",
        "month",
        "cells_last",
        "cells_age_days",
        "state_asof",
        "last_band",
        "fresh",
        "target_available_at",
        "target_date",
    ]
    pieces = []
    for yr in YEARS:
        tr, valid = masks(w, task, yr)
        te = w.year.eq(yr)
        x = w.loc[te, cols].copy()
        label = w[LABELS[task]]
        x["event"] = (
            (label[te].eq(1 if task == "up" else 2)).astype(float).where(valid[te])
        )
        x["rule14"] = (
            rule(x).astype(int) if task == "up" else x.last_band.eq(2).astype(int)
        )
        train_panel = w.loc[tr].copy()
        train_panel["event"] = label[tr].eq(1 if task == "up" else 2).astype(int)
        x["season"], _ = seasonal(train_panel, x, "event", "mean")
        if task == "up":
            x.loc[x.state_asof.eq(2), "season"] = 0
        x["task"] = task
        x["train_n"] = int(tr.sum())
        x["max_train_target"] = w.loc[tr, "target_date"].max()
        for age in P["age_days"]:
            z = history(w, age)
            for name in P["candidate_" + task]:
                p = estimate(z, tr, te, task, name, columns("recent", task))
                x[f"{name}_{age}"] = p[:, -1]
                if age == 14:
                    base = oof[
                        (oof.task == task) & (oof.model == name) & (oof.year == yr)
                    ].sort_values(KEY)
                    check(
                        len(base) == valid.sum()
                        and base[KEY]
                        .reset_index(drop=True)
                        .equals(x.loc[valid[te], KEY].reset_index(drop=True)),
                        "동일 주간 행",
                    )
                    expected = base.p1 if task == "up" else base.p2
                    check(
                        np.allclose(expected, p[valid[te].to_numpy(), -1], atol=1e-8),
                        "과거 예측 재현",
                    )
        pieces.append(x)
    v = pd.concat(pieces, ignore_index=True)
    check(
        v.groupby("issue_at").size().eq(3).all()
        and v.max_train_target.lt(v.issue_at).all(),
        "연도·지점 누락",
    )
    return v


def candidates(past, task):
    records = []
    for age in P["age_days"]:
        shown = past.cells_age_days.le(age)
        for kind, name in enumerate(P["candidate_" + task]):
            for t in P["thresholds"]:
                info = counts(past, past[f"{name}_{age}"].ge(t), shown)
                fits = info["shown_fpr"] <= P["max_fpr_development"][task]
                records.append(
                    dict(name=name, kind=kind, age=age, cut=t, fits=fits, **info)
                )
    opts = pd.DataFrame(records)
    ranking = opts[opts.fits].sort_values(
        ["F2", "fp", "age", "kind", "cut"],
        ascending=[False, True, True, True, False],
        kind="stable",
    )
    check(not ranking.empty, "허용 후보 없음")
    return ranking.iloc[0], opts


def past_only(v, task, out):
    logs, configs, rows, valid, work = [], [], [], [], []
    for yr in OUTER:
        first = pd.Timestamp(yr, 1, 1)
        train = v[v.year.lt(yr)].copy()
        if task == "cells":
            observed = (
                train.issue_at + pd.Timedelta(days=9) < first
            ) & train.target_available_at.lt(first)
        else:
            observed = train.target_date.lt(first)
        train.loc[~observed, "event"] = np.nan
        test = v[v.year.eq(yr)].copy()
        check(train.issue_at.max() < first <= test.issue_at.min(), "검증 선택 시차")
        winner, opts = candidates(train, task)
        opts["evaluate"] = yr
        logs.append(opts)
        a = int(winner.age)
        name = winner["name"]
        cut = float(winner.cut)
        configs.append(
            dict(
                task=task,
                year=yr,
                through=int(train.year.max()),
                n=int(winner.n),
                age=a,
                model=name,
                cut=cut,
                past_fp=int(winner.fp),
                past_shown_neg=int(winner.shown_negative),
                past_f2=float(winner.F2),
                past_shown_fpr=float(winner.shown_fpr),
            )
        )
        test["chosen"] = name
        test["age"] = a
        test["cut"] = cut
        test["score"] = test[f"{name}_{a}"]
        test["allowed"] = test.cells_age_days.le(a)
        test["selected"] = test.allowed & test.score.ge(cut)
        test["rule_selected_age"] = (
            rule(test, a) if task == "up" else test.last_band.eq(2) & test.allowed
        )
        test["fixed_rule"] = test.rule14.eq(1) & test.fresh
        test["season_rank"] = test.season
        valid.append(test)
        # Decision capacity refers to reviewing a site. The same list of eligible sites
        # is ranked before joining known outcomes, even if nobody emitted a warning.
        common = test[test.allowed & test.fresh].copy()
        for kind, score in [
            ("past_model", common.score),
            ("rule", common.fixed_rule.astype(float)),
            ("latest", common.cells_last),
            ("season", common.season_rank),
        ]:
            for k in P["budget"]:
                z = weekly_budget(common, score, k)
                work.append(
                    dict(
                        task=task,
                        year=yr,
                        age_shared=min(a, 14),
                        method=kind,
                        k=k,
                        **budget_total(z),
                    )
                )
    joined = pd.concat(valid, ignore_index=True)
    for year, block in [*joined.groupby("year"), ("all", joined)]:
        for method, signal, allowed in [
            ("past_model", block.selected, block.allowed),
            ("rule_same_age", block.rule_selected_age, block.allowed),
            ("rule14", block.fixed_rule, block.fresh),
        ]:
            rows.append(
                dict(
                    task=task,
                    year=year,
                    scope="all",
                    method=method,
                    **counts(block, signal, allowed),
                )
            )
            shared = block.allowed & block.fresh
            rows.append(
                dict(
                    task=task,
                    year=year,
                    scope="common",
                    method=method,
                    **counts(block[shared], signal[shared]),
                )
            )
    table(pd.concat(logs), out / f"{task}_past_grid.csv")
    table(joined, local(6) / f"{task}_outer.csv")
    return pd.DataFrame(configs), pd.DataFrame(rows), pd.DataFrame(work)


def legacy(w, oof, out):
    a = readpanel(DIRS[6] / "private/chosen_oof.csv")
    b = pd.read_csv(DIRS[6] / "earlier_year_selection.csv")
    v = w[w.year.ge(2022)].copy()
    blocks = []
    for r in b[b.task.eq("up")].itertuples():
        q = oof[
            (oof.task == "up") & (oof.year == r.year) & (oof.model == r.chosen)
        ].copy()
        q["earlier"] = q.p1.ge(r.threshold)
        blocks.append(q[KEY + ["earlier"]])
    old = v.merge(a[a.task.eq("up")][KEY + ["pred"]], on=KEY, validate="1:1")
    old["event"] = old.up
    old["full"] = old.pred.eq(1)
    old["rule14"] = rule(old)
    rows = []
    outer = old.merge(pd.concat(blocks), on=KEY, validate="1:1")
    for period, d in [
        ("2022~2025 표시", old[old.fresh]),
        ("2023~2025", outer),
        *outer.groupby("year"),
    ]:
        for name in ["full", "earlier", "rule14"]:
            if name not in d:
                continue
            rows.append(
                dict(
                    period=period,
                    method=name,
                    **counts(d, d[name]),
                    attention_hits=int(
                        (d[name] & d.state_asof.eq(1) & d.event.eq(1)).sum()
                    ),
                )
            )
    g = pd.DataFrame(rows)
    table(g, out / "choice_instability.csv")
    compare = g[g.period.eq("2023~2025")]
    check(
        compare.tp.tolist() == [17, 6, 13]
        and compare.fp.tolist() == [15, 8, 5]
        and compare.n.eq(462).all(),
        "과거 선정 재검토",
    )
    return compare[["method", "n", "positive", "tp", "fn", "fp", "F2"]].round(3)


def paired_errors(out):
    d = readpanel(local(6) / "regression_oof.csv")
    err = d[(d.task == "count") & (d.strategy == "both")].copy()
    err["loss"] = (err.pred - err.truth).abs()
    x = err.pivot(index=KEY, columns="model", values="loss").reset_index()
    check(len(x) == 290 and not x.isna().any().any(), "회귀 짝 비교")
    rng = np.random.default_rng(P["seed"])
    draws = P["resamples"]
    all_diff = np.zeros(draws)
    all_n = np.zeros(draws)
    for year in YEARS:
        q = x[x.issue_at.dt.year.eq(year)]
        dates = pd.date_range(f"{year}-01-01", f"{year}-12-24", freq="W-MON")
        check(q.issue_at.isin(dates).all(), "연도별 달력")
        n = len(dates)
        d = (
            q.assign(diff=q.rf_full - q.linear_recent)
            .groupby("issue_at")
            .agg(delta=("diff", "sum"), n=("diff", "size"))
            .reindex(dates, fill_value=0)
        )
        j = ((rng.integers(0, n, (draws, (n + 7) // 8, 1)) + np.arange(8)) % n).reshape(
            draws, -1
        )[:, :n]
        all_n += d.n.to_numpy()[j].sum(axis=1)
        all_diff += d.delta.to_numpy()[j].sum(axis=1)
    samples = all_diff[all_n > 0] / all_n[all_n > 0]
    delta = (x.rf_full - x.linear_recent).mean()
    info = dict(
        method="rf_full minus linear_recent",
        block=8,
        year_strata=4,
        valid=len(samples),
        n=len(x),
        estimate=float(delta),
        low=float(np.quantile(samples, 0.025)),
        high=float(np.quantile(samples, 0.975)),
    )
    dump(out / "paired_mae.json", info)
    return info


def age_sensitivity(v, task):
    results = []
    for yr, g in [("2022~2025", v), *v.groupby("year")]:
        for age in P["age_days"]:
            shown = g.cells_age_days.le(age)
            simple = rule(g, age) if task == "up" else g.last_band.eq(2)
            for name, signal, cut in [
                ("rule", simple, None),
                ("linear_recent_bal", g[f"linear_recent_bal_{age}"].ge(0.4), 0.4),
                (
                    "tree",
                    g[P["candidate_" + task][-1] + "_" + str(age)].ge(
                        0.2 if task == "up" else 0.4
                    ),
                    0.2 if task == "up" else 0.4,
                ),
            ]:
                results.append(
                    dict(
                        year=yr,
                        task=task,
                        method=name,
                        age_days=age,
                        threshold=cut,
                        **counts(g, signal, shown),
                    )
                )
    return pd.DataFrame(results)


def run(out):
    w = development()
    oof = readpanel(DIRS[6] / "private/all_oof.csv")
    check(oof.year.max() == 2025, "과거 검증 전용")
    old = legacy(w, oof, out)
    reg, compare = diagnostics(w, oof, out)
    diff = paired_errors(out)
    fits, rows, budgets, ages = [], [], [], []
    for task in ("up", "cells"):
        v = outputs(w, task, oof)
        a, b, c = past_only(v, task, out)
        fits.append(a)
        rows.append(b)
        budgets.append(c)
        ages.append(age_sensitivity(v, task))
    fit = pd.concat(fits, ignore_index=True)
    result = pd.concat(rows, ignore_index=True)
    limits = pd.concat(budgets, ignore_index=True)
    table(fit, out / "history_choices.csv")
    table(result, out / "outer_detection.csv")
    table(pd.concat(ages, ignore_index=True), out / "age_sensitivity.csv")
    table(limits, out / "budget_by_year.csv")
    total = (
        limits.drop(columns=["year", "age_shared"])
        .groupby(["task", "k", "method"])
        .sum()
        .reset_index()
    )
    table(total, out / "budget_total.csv")
    check(
        limits.groupby(["task", "year", "k"])[
            ["jobs", "available", "known", "positive", "weeks"]
        ]
        .nunique()
        .eq(1)
        .all()
        .all(),
        "동일 점검 한도와 표본",
    )
    check(
        result.groupby(["task", "year", "scope"]).n.nunique().eq(1).all(), "발행행 동일"
    )
    check(
        fit.through.lt(fit.year).all()
        and fit.past_shown_fpr.le(fit.task.map(P["max_fpr_development"])).all(),
        "이전 자료와 오탐 기준",
    )
    check(diff["low"] < 0 < diff["high"] and len(fit) == 6, "회귀 재검산 및 연도 수")
    choose = fit[
        ["task", "year", "through", "age", "model", "cut", "past_fp", "past_shown_neg"]
    ].copy()
    choose.columns = [
        "과제",
        "검증 연도",
        "선정 자료 끝",
        "일",
        "모델",
        "임계값",
        "이전 오탐",
        "이전 비사건",
    ]
    t = result.query("year=='all' and scope=='all'")[
        [
            "task",
            "method",
            "n",
            "shown_known",
            "positive",
            "tp",
            "fn",
            "fp",
            "skipped_positive",
            "F2",
        ]
    ].round(3)
    r = total[
        [
            "task",
            "k",
            "method",
            "weeks",
            "jobs",
            "positive",
            "hits_min",
            "hits_max",
            "unknown_min",
            "unknown_max",
        ]
    ].copy()
    r.columns = [
        "과제",
        "한도",
        "방법",
        "주",
        "확인",
        "실제",
        "적중 최소",
        "최대",
        "미상 최소",
        "최대",
    ]
    check(
        t.tp.tolist() == [12, 13, 13, 23, 15, 20]
        and t.fp.tolist() == [10, 5, 5, 10, 9, 11],
        "사건 합계 검토",
    )
    check(compare.iloc[0].both > compare.iloc[1].both, "회귀 순서 검산")
    write(
        out / "README.md",
        f"""# 06 · 설정까지 이전 연도에서 결정하면 어떻게 달라지나

2026년을 학습·선정·성능 계산에 쓰지 않았다. 다음 비교는 기존 시험을 본 후 설계한 개발 진단이다. 상향 과제의 단순 규칙은 최근 14일 이내 농도 구간이 공식 단계를 넘을 때 점검한다. 고농도의 단순 비교는 최근 1만 세포/mL 이상을 유지한다.

## 기존 절차의 선택 민감도

{md(old)}

[같은 462건 재검산](choice_instability.csv)에서 full은 2022~2025년 전체 성적으로 골랐던 RF의 예측이다. earlier는 원래의 41개 후보에서 각 연도 직전까지의 검증 결과만으로 모델과 임계값을 고른 절차다. rule14는 사후에 추가한 규칙이다. 후보를 고를 때 어떤 연도를 보았는지에 따라 상향 적중이 17건에서 6건으로 달라진다.

## 두 후보로 줄인 순차 검증

{md(choose)}

선형 모델과 트리 한 종류를 과제마다 비교했다. 각 학습은 해당 연도 전에 정답이 확인된 행으로 제한했다. 시료는 9일 창까지 닫혀야 한다. [과거 설정표](history_choices.csv)는 각 해 초에 이용 가능한 2022년 이후 연도별 예측으로만 선택했다. 7·14·21일에 맞춰 세포수 마스킹과 경과 표시도 각기 재구성해 다시 학습했다. [상향 후보](up_past_grid.csv)와 [고농도 후보](cells_past_grid.csv)는 각 2모델 × 3경과일 × 5임계값이다. 1.01은 신호를 끄는 조건이다. 2023년 상향 선택에서 앞선 해 허용 후보의 F2가 0이라 이 조건이 선택됐다. 고농도는 3구간 중 최고 구간의 점수에 임계값을 적용한 별도 이진 진단이다. 점수는 보정된 확률이 아니다.

{md(t)}

[연도별 결과](outer_detection.csv)에서 past_model은 위 절차, rule_same_age는 같은 경과 제한의 규칙이다. n은 정답 수, shown_known은 경과 제한 안의 정답 수다. 전체 누락 fn에는 보류된 실제 사건 skipped_positive가 들어 있다. 오탐률 한도는 과거 표시 비사건 중 상향 5%, 고농도 8%로 가정했다. 미래에 달성된다는 보장은 없다. [경과일별 고정 임계값 진단](age_sensitivity.csv)은 달력 전체를 포함한 2022~2025년 개발용 비교다. tree는 상향 RF, 고농도 LightGBM이다.

## 주당 같은 수를 확인할 때

각 방법이 모두 표시할 수 있는 지점 중 점수 순으로 주당 1곳 또는 2곳을 고른다. 가능한 곳이 적으면 모두 확인한다. 신호 유무와 별개의 가정이므로 임계값이 1.01이어도 점수 순서는 비교한다. 결과를 모른 채 순위를 정한 뒤 평가했다. 동점은 가능한 모든 조합의 범위다.

{md(r)}

[연도별 확인 부담](budget_by_year.csv) · [합계](budget_total.csv). latest는 최근 세포수, season은 이전 학습 연도의 같은 지점·발행월 사건 비중, rule은 이진 규칙이다. 상향 1곳 점검에서 모델이 같은 조건의 17건 중 13건을 포착했다. 최근 세포수 순은 8건, 규칙은 동점에 따라 9~13건이다. 고농도는 같은 조건의 35건 중 모델 12건, 최근 세포수 순 17건이다. 신호가 추가 가치를 보이는 조건은 목표와 점검 방식에 따라 달라진다.

## 보류행을 학습에서도 제외한 결과

{md(compare.round(4).fillna("해당 없음"))}

[로그 세포수 MAE](regression_sensitivity.csv)의 단위는 ln(1+세포/mL)다. original은 원래 296건, evaluation_only는 평가에서만 6건을 뺀 결과다. both는 각 학습 연도에서도 해당 보류행을 뺀 같은 290건이다. 2022·2023년은 릿지, 2024·2025년은 RF가 더 낮았다. [RF에서 릿지를 뺀 오차 차이](paired_mae.json)는 {diff["estimate"]:.4f}, 연도별 달력에서 지점을 묶어 8주 순환 블록 1,500회로 짝지어 구한 2.5~97.5백분위는 {diff["low"]:.3f}~{diff["high"]:.3f}다. 예측의 차이만 비교했다. 기존 모델을 교체할 근거는 부족하다. 엽록소는 날짜 충돌을 제외해 292건을 평가했다. 지점·발행월 중앙값은 과거 학습 적격 자료로만 계산했다.

[변수별 비교](feature_ablation.csv)와 [연도별 결과](feature_ablation_years.csv)는 같은 모델 계열과 행에서 지점·계절(상향은 현재 단계도 포함), 최근 세포수·경과일을 추가한 경우, 여기에 수온 또는 엽록소 한 변수만 더한 경우를 대조한다. 분류는 사건 점수의 평균제곱오차, 회귀는 MAE로 낮을수록 좋다. 모델명은 추정기 설정의 출처이며 실제 열은 pack에 따른다. 네 과제에서 최근 자료에 수온만 더한 종합 오차가 모두 커졌다. 기상·유입량은 당시 공표 시각을 확인하지 못해 제외했다.

[2025년 게시판 시차 진단](board_sensitivity.csv)에서는 RF를 고정하고 현재 단계 입력만 바꿨다. 달라진 19건이 모두 보류 대상이라 표시된 상향 판정은 같았다. 여기서 공식 목표는 발효일 기준 그대로다. 교육용 진단과 현장 기준은 구분한다.""",
    )
    return dict(
        outer_years=len(OUTER),
        choices=len(fit),
        reviewed_2026=0,
        model_up_hits=12,
        rule_up_hits=13,
        regression_pairs=diff["n"],
    )
