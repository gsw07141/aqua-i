"""Replay the stored models, without labels. Never call a fit routine here."""

from io import StringIO
import joblib
import pandas as pd
import numpy as np
from core import KEY, DIRS, DATA, SITES, table, md, write, check, readpanel, sha, load
from features import build
from learn import forecast, persistence
from reconstruct import read_k02, rebuild, state_data, asof
from paths import local, FROZEN, SELECT, SNAPSHOT, pin


def frozen_outputs(w, f):
    pin()
    snap = load(SNAPSHOT)
    stored = pd.read_csv(
        FROZEN,
        parse_dates=["issue_at"],
        usecols=KEY + ["task", "model", "pred", "p0", "p1", "p2"],
    )
    out = []
    # Replicate the original feature serialization precision, including the input to tree splits.
    test = f[f.issue_at.dt.year.eq(2026)].reset_index(drop=True)
    test = pd.read_csv(
        StringIO(test.to_csv(index=False, float_format="%.10g")),
        parse_dates=["issue_at"],
    )
    v = w[w.year.eq(2026)].reset_index(drop=True)
    check(v[KEY].equals(test[KEY]), "입력과 특성 순서")
    for task, spec in load(SELECT)["selected"].items():
        for model in dict.fromkeys([spec["name"], "hold"]):
            base = (
                stored[stored.task.eq(task) & stored.model.eq(model)]
                .sort_values(KEY)
                .reset_index(drop=True)
            )
            check(base[KEY].equals(test[KEY]), "재생 순서")
            if model == "hold":
                value = persistence(v, task)
            else:
                rel = f"estimators/{task}_{model}.joblib"
                file = SNAPSHOT.parent / rel
                check(sha(file) == snap["files"][rel], "고정 추정기 변경")
                est = joblib.load(file)
                check(
                    est["cutoff"] == 2026
                    and est["task"] == task
                    and est["spec"] == spec,
                    "저장 모델 구성",
                )
                value = forecast(
                    est["model"], task, test[est["columns"]].to_numpy(float)
                )
            if task == "up":
                value[v.state_asof.eq(2)] = [1, 0]
            if value.ndim == 2:
                actual = (
                    value[:, 1] >= spec["threshold"]
                    if task == "up"
                    else np.argmax(value, axis=1)
                )
                check(np.array_equal(actual, base.pred), "분류 재생")
                expected = base[
                    ["p" + str(i) for i in range(value.shape[1])]
                ].to_numpy()
            else:
                expected = base.pred.to_numpy()
            err = np.abs(value - expected)
            check(np.isfinite(err).all() and err.max() < 1e-10, "추정값 대조 " + task)
            out.append(
                dict(task=task, model=model, n=len(v), max_error=float(err.max()))
            )
    return pd.DataFrame(out)


def run(out):
    rows = read_k02()
    ref = pd.read_csv(
        DATA / "interim/reports_all.csv", parse_dates=["date", "published"]
    )
    fields = [
        "file",
        "published",
        "site",
        "date",
        "bad_date",
        "cells",
        "chla",
        "water_temp",
    ]
    pd.testing.assert_frame_equal(rows[fields], ref[fields], check_dtype=False)
    w = (
        pd.concat(
            [
                readpanel(DIRS[2] / "private" / (x + "_inputs.csv"))
                for x in ("development", "test")
            ]
        )
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    for c in w:
        if c.endswith("_at") or c == "sample_date":
            w[c] = pd.to_datetime(w[c])
    state = state_data(w)
    z = rebuild(w, rows, state)
    pd.testing.assert_frame_equal(z[w.columns], w, check_dtype=False)
    features = build(z)
    old = (
        pd.concat(
            [
                readpanel(DIRS[5] / "private" / (x + "_features.csv"))
                for x in ("development", "test")
            ]
        )
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(
        features, old, check_dtype=False, atol=1e-8, rtol=1e-8
    )
    restored = frozen_outputs(z, features)
    table(restored, out / "replay.csv")
    check(restored.n.sum() == 1323, "재생 결과")
    late = []
    for delay in [0, 1, 3, 7]:
        test = rebuild(w[w.year.ge(2022)], rows, state, delay)
        for year, d in test.groupby("year"):
            base = z[z.year.eq(year)].reset_index(drop=True)
            d = d.reset_index(drop=True)
            check(d[KEY].equals(base[KEY]), "지연 표본")
            late.append(
                dict(
                    year=year,
                    delay=delay,
                    n=len(d),
                    fresh=int(d.fresh.sum()),
                    defer=int((~d.fresh).sum()),
                    changed=int(
                        (
                            ~np.isclose(d.cells_last, base.cells_last, equal_nan=True)
                        ).sum()
                    ),
                    source_changed=int(d.source_file.ne(base.source_file).sum()),
                )
            )
    d = pd.DataFrame(late)
    table(d, out / "publication_delay.csv")
    show = d[d.year.eq(2026)]
    check(
        show.loc[show.delay.eq(3), ["fresh", "changed"]].values.tolist() == [[51, 9]],
        "가상 지연",
    )
    probes = []
    for day in [
        "2020-08-03",
        "2020-08-10",
        "2024-09-23",
        "2025-09-08",
        "2026-08-03",
        "2026-10-12",
        "2026-11-23",
    ]:
        t = pd.Timestamp(day)
        for site in SITES:
            history = rows[rows.site.eq(site)].copy()
            prefix = history[history.published < t]
            history.loc[history.published.ge(t), ["cells", "water_temp", "chla"]] = (
                999999
            )
            x, y = (next(asof(g, [t])) for g in [prefix, history])
            check(x == y, "원문 이후값 변경 영향")
        probes.append([day, 3, "PASS"])
    table(
        pd.DataFrame(probes, columns=["issue_at", "sites", "unaffected"]),
        out / "prefix_tests.csv",
    )
    check(z.state_asof.isna().sum() == 1, "과거 제외 조건")
    table(z[z.state_asof.isna()][KEY], local(5) / "manual_day_exclusion.csv")
    check(
        len(z) == 1530 and len(rows) == 2142 and int(rows.bad_date.sum()) == 14,
        "원표 재구성과 자료 수",
    )
    write(
        out / "README.md",
        f"""# 05 · 보관된 원문으로 발행 시점을 재생한 결과

[현황표 원문 읽기](../src/reconstruct.py)는 첨부 232개에서 2,142행을 추출했다. 날짜 오류 14행을 격리하고 게시일 순서로 한 판본씩 추가했다. 처음 확인된 값이 정정본과 충돌하면 그 판본이 보인 때부터 해당 변수의 해당 시료를 제외했다. 미래 판본 전체에서 계산한 충돌 표시를 입력으로 사용하지 않았다.

- 기존과 같은 발효 상태 가정에서 1,530건의 입력과 특성 26열이 일치한다. 과거 매뉴얼의 전환 시각이 불명확한 월요일 1건은 종전대로 현재 단계가 미상이다. 이 제외는 사후 이력에 의존하므로 당시 가용성 검증과 구분한다. 대안은 [게시일별 복원](../01_sources/stage_sensitivity.csv)에서 확인한다.
- [원문 시점 검사](prefix_tests.csv)는 7개 월요일 × 3지점에서 이후 판본을 삭제하거나 숫자를 바꿔도 결과가 같았다. [저장한 추정기와 유지 방식](replay.csv) 9개 조합 × 147건의 최대 절대 차이는 {restored.max_error.max():.2g}이다. 기존 10자리 특성 저장 정밀도를 재현했다. 정답 없이 출력만 대조했다.
- [현황표 게시일에 지연을 더한 가정](publication_delay.csv)은 원문 교체나 실제 최초 공개 시각을 측정한 결과가 아니다. 아래 2026년 표에서 fresh는 14일 이내 채수, changed는 최근 공개 세포수의 변경, source_changed는 근거 파일 변경이다. 보류 주에는 공식 공지를 별도 확인한다.

{md(show)}

자료는 [기존 보관 판본](../../01_inventory/verified_sources.csv)과 [게시물 목록](../01_sources/board_index.csv)이다. 게시 전에 내부 공유한 시간이나 원 게시물이 사후 교체된 시각은 알 수 없다. 2024년 이전의 발령 이력은 당시 공지 판본을 복원하지 못해 매뉴얼의 사후 상태를 가정했다.""",
    )
    return dict(
        raw_rows=len(rows),
        inputs=len(w),
        features=features.shape[1] - 2,
        replayed=int(restored.n.sum()),
        probes=len(probes) * 3,
        delay3_fresh=51,
    )
