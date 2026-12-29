"""Post-hoc comparisons. Read only frozen outputs and fitted historical summaries."""

import numpy as np
import pandas as pd
from core import KEY, DIRS, SITES, load, md, table, write, check, readpanel, dump
from panel import weekly
from features import ready, LABELS
from metrics import event_scores, mf1, score
from paths import FROZEN, SELECT, local, P, pin
from comparison import rule, seasonal, mae


def data():
    pin()
    pred = readpanel(FROZEN)
    plan = load(SELECT)["selected"]
    scores = pd.read_csv(DIRS[7] / "test_scores.csv")
    w = weekly("test")
    x = readpanel(DIRS[8] / "private/queue.csv")
    v = w.merge(
        readpanel(local(2) / "eligibility.csv").rename(
            columns={"count_hold": "annual_count_hold"}
        ),
        on=KEY,
        validate="1:1",
    )
    for (task, name), d in pred.groupby(["task", "model"]):
        orig = scores[(scores.task == task) & (scores.model == name)].iloc[0]
        for metric, val in score(d, task).items():
            check(
                np.isclose(orig[metric], val, equal_nan=True, atol=1e-8),
                "기존 평가 " + task + " " + metric,
            )
        if plan[task]["name"] == name:
            z = x[KEY + [task]].merge(d[KEY + ["pred"]], on=KEY, validate="1:1")
            check(
                len(z) == 147 and np.allclose(z[task], z.pred, rtol=1e-8),
                "시연과 고정 예측",
            )
            tag = task + "_pred"
        else:
            tag = task + "_hold"
        v = v.merge(
            d[KEY + ["pred"]].rename(columns={"pred": tag}), on=KEY, validate="1:1"
        )
    v["rule14"] = rule(v)
    v["classification_high"] = v.cells_pred.eq(2)
    v["regression_high"] = v.count_pred.ge(np.log1p(10000))
    v["divergent"] = v.fresh & v.classification_high.ne(v.regression_high)
    v["log_target"] = np.log1p(v.target_cells)
    v["kind"] = np.select(
        [v.target_cells.isna(), ~v.above, v.last_actual.isna(), v.entry],
        ["unconfirmed", "under", "unknown_previous", "entry"],
        default="continuing",
    )
    check(
        len(v) == 147
        and v.fresh.sum() == 60
        and v.freshpair.sum() == 51
        and v.above.sum() == 21,
        "표본 크기",
    )
    check(v.loc[v.warn, "up_pred"].eq(v.loc[v.warn, "rule14"]).all(), "맞힌 사건 동일")
    check((v.up_pred.eq(1) & ~v.rule14).sum() == 13, "추가 상향 신호")
    return v


def classification(v, out):
    rows = []
    for task in ["up", "cells"]:
        split = [("all", v), ("shown", v[v.fresh]), ("deferred_raw", v[~v.fresh])]
        split.extend((s, v[v.site_id.eq(s) & v.fresh]) for s in SITES)
        if task == "up":
            split.extend(
                [
                    ("possible", v[v.fresh & v.state_asof.lt(2)]),
                    ("attention", v[v.fresh & v.state_asof.eq(1)]),
                ]
            )
        for tag, b in split:
            k = b[b.up.notna() if task == "up" else b.target_band.notna()]
            for model, col in [
                ("model", task + "_pred"),
                (
                    "rule14" if task == "up" else "hold",
                    "rule14" if task == "up" else "cells_hold",
                ),
            ]:
                y = k.warn if task == "up" else k.above
                alarm = k[col].eq(1 if task == "up" else 2)
                truth = k.up if task == "up" else k.target_band
                row = dict(
                    task=task,
                    scope=tag,
                    method=model,
                    total=len(b),
                    n=len(k),
                    missing=len(b) - len(k),
                    negatives=int((~y).sum()),
                    correct=int(truth.eq(k[col]).sum()),
                    **event_scores(y, alarm),
                )
                if task == "cells":
                    row["site_macro"] = np.mean(
                        [
                            mf1(
                                truth[k.site_id.eq(site)].to_numpy(int),
                                k.loc[k.site_id.eq(site), col].to_numpy(int),
                                3,
                            )
                            for site in SITES
                        ]
                    )
                rows.append(row)
    summary = pd.DataFrame(rows)
    table(summary, out / "classification.csv")
    test = summary[summary.method.eq("model")]
    check(
        test[
            test.task.eq("up")
            & test.scope.isin(["all", "shown", "possible", "attention"])
        ].negatives.tolist()
        == [142, 55, 38, 24],
        "상향 분모",
    )
    check(
        test[test.task.eq("cells")].iloc[:3].negatives.tolist() == [51, 35, 16],
        "농도 분모",
    )
    high = v[v.above].copy()
    g = (
        high.groupby(["kind", "fresh"])
        .agg(
            n=("site_id", "size"),
            raw_model=("classification_high", "sum"),
            raw_hold=("last_band", lambda x: x.eq(2).sum()),
        )
        .reset_index()
    )
    table(g, out / "high_types.csv")
    check(
        high.entry.sum() == 3 and high[high.entry].classification_high.sum() == 1,
        "신규 진입",
    )
    info = dict(
        shown=int(v.fresh.sum()),
        high_signals=int((v.fresh & v.classification_high).sum()),
        high_but_lower_regression=int((v.divergent & v.classification_high).sum()),
        below_but_higher_regression=int((v.divergent & ~v.classification_high).sum()),
    )
    dump(out / "discordance.json", info)
    check(info["high_but_lower_regression"] == 15, "출력 불일치")
    return summary


def sensitivity(v, out):
    cases = []
    for tag in ("original", "add_press_only", "exclude_conflicts"):
        t = v.sort_values(KEY).copy()
        if tag == "add_press_only":
            t["target_cells"] = t.target_cells.fillna(t.press_cells)
        if tag == "exclude_conflicts":
            t.loc[t.press_disagree, "target_cells"] = np.nan
        prev = t.groupby("site_id").target_cells.shift(1)
        known = t.target_cells.notna()
        high = t.target_cells.ge(10000)
        entry = high & prev.lt(10000)
        for name, col in [("model", "cells_pred"), ("hold", "cells_hold")]:
            f = t[col].eq(2)
            cases.append(
                dict(
                    method=name,
                    scope=tag,
                    n=int(known.sum()),
                    new=int(entry.sum()),
                    new_hit=int((entry & f).sum()),
                    **event_scores(high[known], f[known]),
                )
            )
    z = pd.DataFrame(cases)
    table(z, out / "missingness_sensitivity.csv")
    check(
        z.iloc[2].positive == 23
        and z.iloc[2].tp == 13
        and z.iloc[2].new == 4
        and z.iloc[2].new_hit == 1,
        "사후 보완",
    )
    return z


def circular_weights(v):
    dates = pd.DatetimeIndex(v.issue_at.unique()).sort_values()
    n = len(dates)
    check(
        n == 49 and (dates[1:] - dates[:-1] == pd.Timedelta(days=7)).all(),
        "연속 평균 단위",
    )
    rng = np.random.default_rng(P["seed"])
    reps = P["resamples"]
    for b in [4, 8]:
        start = rng.integers(0, n, (reps, int(np.ceil(n / b)), 1))
        s = ((start + np.arange(b)) % n).reshape(reps, -1)[:, :n]
        weights = np.array([np.bincount(i, minlength=n) for i in s])
        yield b, dates, weights


def regression(v, out):
    development = ready()
    rows = []
    pairs = []
    for task in ["count", "chla"]:
        label = LABELS[task]
        # Replicate the baseline's training eligibility. Do not feed outcomes to a learner.
        first = pd.Timestamp("2026-01-01")
        ok = (
            development[label].notna()
            & development["cells_last" if task == "count" else "chla_last"].notna()
        )
        use = (
            ok
            & (development.issue_at + pd.Timedelta(days=9) < first)
            & (development.target_available_at < first)
        )
        train = development[use]
        check(
            train.year.max() <= 2025 and train.target_available_at.max() < first,
            "계절 기준 시점",
        )
        v[task + "_median"], fallback = seasonal(train, v, label)
        extra = train.merge(
            readpanel(local(2) / "eligibility.csv")[KEY + ["count_hold", "date_hold"]],
            on=KEY,
            validate="1:1",
        )
        strict = extra[~extra["count_hold" if task == "count" else "date_hold"]]
        v[task + "_strict_median"], _ = seasonal(strict, v, label)
        for scope, mask in [
            ("all", v.index.notna()),
            ("shown", v.fresh),
            ("deferred_raw", ~v.fresh),
            ("high", v.above),
            ("exclude_conflicts", ~v.press_disagree),
        ]:
            d = v[mask & v[label].notna()]
            loss = {}
            for method in ["pred", "hold", "median", "strict_median"]:
                col = task + "_" + method
                err = d[col] - d[label]
                loss[method] = err.abs().to_numpy()
                rows.append(
                    dict(
                        task=task,
                        scope=scope,
                        method=method,
                        n=len(d),
                        mae=mae(d[label], d[col]),
                        bias=float(err.mean()),
                        below=int(err.lt(0).sum()),
                        median_training_n=len(strict)
                        if method == "strict_median"
                        else len(train)
                        if method == "median"
                        else None,
                    )
                )
            for block, dates, weights in circular_weights(v):
                ix = weights[:, dates.get_indexer(d.issue_at)]
                keep = ix.sum(axis=1) > 0
                for method in ["hold", "median", "strict_median"]:
                    delta = loss["pred"] - loss[method]
                    diffs = (ix[keep] @ delta) / ix[keep].sum(axis=1)
                    low, high = np.percentile(diffs, [2.5, 97.5])
                    pairs.append(
                        dict(
                            task=task,
                            scope=scope,
                            comparison="model_minus_" + method,
                            n=len(d),
                            block=block,
                            estimate=float(delta.mean()),
                            low=low,
                            high=high,
                            valid=int(keep.sum()),
                            reps=len(weights),
                        )
                    )
    m = pd.DataFrame(rows)
    b = pd.DataFrame(pairs)
    table(m, out / "regression.csv")
    table(b, out / "paired_intervals.csv")
    check(
        m.query("task=='count' and method=='pred' and scope=='high'").iloc[0].below
        == 21,
        "고농도 하위 집단",
    )
    q = m.pivot(
        index=["task", "scope", "n"], columns="method", values="mae"
    ).reset_index()
    return q, b


def run(out):
    v = data()
    s = classification(v, out)
    sensitivity(v, out)
    reg, paired = regression(v, out)
    table(
        v[
            KEY
            + [
                "rule14",
                "classification_high",
                "regression_high",
                "divergent",
                "count_median",
                "chla_median",
                "kind",
            ]
        ],
        local(7) / "supplement.csv",
    )
    a = s[
        s.scope.isin(["all", "shown", "possible", "attention", "deferred_raw"])
    ].copy()
    a["오탐률"] = a.apply(
        lambda r: f"{r.fp}/{r.negatives} ({100 * r.fpr:.1f}%)", axis=1
    )
    show = a[
        ["task", "scope", "method", "n", "positive", "tp", "fn", "오탐률", "correct"]
    ].copy()
    show.columns = [
        "과제",
        "범위",
        "방법",
        "정답",
        "사건",
        "적중",
        "미탐",
        "오탐률",
        "분류 정답 수",
    ]
    hist = reg[reg.scope.isin(["all", "shown", "high"])][
        ["task", "scope", "n", "pred", "hold", "median", "strict_median"]
    ].round(3)
    hist.columns = [
        "과제",
        "범위",
        "정답",
        "모델",
        "최근값",
        "지점·월",
        "연차 보류 제외 중앙값",
    ]
    b = paired.query(
        "block==8 and scope in ['all','shown'] and comparison!='model_minus_strict_median'"
    )[["task", "scope", "comparison", "estimate", "low", "high", "valid"]].round(3)
    x = s.query("task=='cells' and scope=='shown'")
    check(
        x.site_macro.isna().all()
        and x.correct.tolist() == [34, 33]
        and x.tp.tolist() == [13, 11],
        "표시 성능",
    )
    check(s.query("task=='up' and scope=='shown'").fp.tolist() == [14, 1], "오탐 비교")
    # Cross-check named outputs directly against the immutable prediction records.
    fixed = readpanel(FROZEN)
    for r in reg.itertuples():
        if r.scope not in ("all", "shown", "high"):
            continue
        t = fixed[(fixed.task == r.task) & fixed.truth.notna()].merge(
            v[KEY + ["fresh", "above"]], on=KEY, validate="m:1"
        )
        if r.scope != "all":
            t = t[t.fresh if r.scope == "shown" else t.above]
        for model, q in t.groupby("model"):
            err = mae(q.truth, q.pred)
            check(
                len(q) == r.n
                and np.isclose(err, r.hold if model == "hold" else r.pred),
                "과제·모델별 평균 절대오차",
            )
    write(
        out / "README.md",
        f"""# 07 · 2026년 고정 예측을 실제 표시 조건에서 읽기

**자동 통보는 보류한다.** [기존 평가](../../07_validation/test_scores.csv) 9개 방법·과제 조합의 지표와 시연용 147건 × 5개 과제의 예측을 재검산했다. 2026년 1월 5일~12월 7일의 49주다. 기존 모델이나 임계값을 다시 고르지 않았다. 규칙·계절 중앙값·추가 자료·하위집단은 시험 결과를 본 후의 진단이다.

## 전체 결과와 담당자에게 보인 주

{md(show)}

[지점별 분모 포함](classification.csv). all은 고정 원표, shown은 채수 14일 이내 공개값이 있는 주, deferred_raw는 숨긴 출력의 사후 진단이다. possible은 표시 대상 중 경계 미만, attention은 그중 관심이다. 하위집단은 겹치므로 합산하지 않는다. 오탐률은 실제 비사건이 분모다. 보류 주에는 화면에서 모델과 규칙 모두 판단을 멈춘다.

- **공식 상향**에서 RF와 규칙은 같은 4건을 포착하고 10월 12일 문의를 놓쳤다. RF에만 있는 13개 신호는 모두 오탐이다. RF의 정밀도는 4/18, 규칙은 4/5다. 전환 5건은 4개 월요일에 집중됐고 모두 18시간 뒤 발효됐다. 한 주 앞의 다른 목표에서 신호가 있던 1건은 7일 선행 성적으로 쓸 수 없다.
- **약 7일 뒤 시료**에서 LightGBM의 3구간 정답 수 우위 7건 중 6건은 보류 주에서 나왔다. 표시·평가가 가능한 51건 중 문의에는 실제 고농도, 회남에는 중간 구간이 없어 원 정의의 지점 평균 macro F1은 산출하지 않았다. 전체 실측 72건의 지점 평균 F1 차이는 0.100, [8주 재표집 범위](../../07_validation/block_intervals.csv)는 −0.143~0.231이다. 세 등급이 지점마다 모두 있는 반복은 913/1,500회였다.
- **시작과 지속**을 [별도 집계](high_types.csv)했다. 고농도 21건에서 신규 1/3, 지속 12/15, 전주 미상 0/3을 맞혔다. 보류 주 중 정답이 있는 21건의 고농도 5건은 무위험으로 간주할 수 없다. 표시한 문의에서 고농도 정답은 0/17, 오탐은 5/17이다.
- **정답 공백**에 [10월 문의 인용 두 건](../01_sources/README.md)만 더하면 13/21에서 13/23, 신규 진입은 1/3에서 1/4이 된다. 별개로 두 출처 충돌 행을 모두 제외하면 실측 70건이다. [민감도 분석](missingness_sensitivity.csv)은 사건 집중 자료의 선택 편향 때문에 주 성적에서 분리했다.

## 연속값 비교

{md(hist)}

[MAE 표](regression.csv)에서 count의 단위는 ln(1+세포/mL), chla는 mg/m³다. 2017~2025년 학습 자격 행으로 지점·발행월 중앙값을 구했다. high는 실제 1만 세포/mL 이상인 하위집단이다. 여기서는 릿지 예측이 21건 모두 실측 로그값보다 낮고 최근값 유지보다 오차가 크다. 엽록소는 표시 표본에서 중앙값 오차가 모델보다 0.116mg/m³ 낮다.

{md(b)}

[모델 MAE에서 비교 방법의 MAE를 뺀 값](paired_intervals.csv)이다. 같은 주 세 지점을 묶어 49주에서 8주 순환 블록으로 1,500번 재표집한 2.5·97.5백분위와 유효 횟수다. 재학습 변동은 포함하지 않는다. 표시 표본에서 엽록소의 중앙값 대비 구간은 0을 포함한다.

## 출력이 다를 때

[표시한 고농도 분류 20건 중 15건](discordance.json)은 회귀의 단순 역변환이 1만 미만이다. 가중 분류의 구간 선택과 로그값 오차를 줄이는 회귀는 목표가 다르다. 단순 역변환은 원단위의 조건부 평균이 아니다. 두 출력을 합산해 경보로 만들지 않는다. [그룹 SHAP](../../07_validation/shap_summary.csv)은 학습 자료 24행을 배경으로 사용했고 시드 1729와 1730에서 고농도 점수의 최상위 그룹이 바뀌었다. 기여도는 생태학적 인과를 나타내지 않는다.""",
    )
    return dict(
        frozen_rows=147 * 9,
        shown=60,
        shown_with_label=51,
        missing_label=75,
        unseen_high=5,
        automatic_dispatch=False,
    )
