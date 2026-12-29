"""Event linkage after outcomes. No linked dates are passed to a learner."""

import pandas as pd
import numpy as np
from core import KEY, DIRS, PRO, table, write, md, check, readpanel, load
from panel import weekly
from paths import local, SELECT, FROZEN

DAY = pd.Timedelta(days=1)


def timeline():
    raw = pd.read_csv(PRO / "samples.csv", parse_dates=["date", "published"])
    raw = raw[raw.cells.notna() & raw.cells_dispute.isna()]
    events = pd.read_csv(
        local(1) / "notices.csv", parse_dates=["effective", "registered", "distributed"]
    )
    quotes = pd.read_csv(
        local(1) / "press_quotes.csv", parse_dates=["date", "registered"]
    )
    w = (
        pd.concat([weekly(), weekly("test")], ignore_index=True)
        .query("year>=2022")
        .reset_index(drop=True)
    )
    pred = pd.concat(
        [readpanel(DIRS[6] / "private/chosen_oof.csv"), readpanel(FROZEN)],
        ignore_index=True,
    )
    for task in ["up", "cells"]:
        spec = load(SELECT)["selected"][task]
        p = pred[pred.task.eq(task) & pred.model.eq(spec["name"])].copy()
        p[task + "_hit"] = p.p1.ge(spec["threshold"]) if task == "up" else p.pred.eq(2)
        w = w.merge(p[KEY + [task + "_hit"]], on=KEY, how="left", validate="1:1")
    w["kind"] = np.select(
        [~w.above, w.last_actual.isna(), w.entry],
        ["not_high", "unknown_previous", "entry"],
        default="continuing",
    )
    cases = []
    for r in w[w.warn].itertuples():
        exact = events[(events.site == r.site_id) & (events.effective == r.change_date)]
        check(len(exact) == int(r.year >= 2025), "발효일 교차 대조")
        g = raw[
            (raw.site == r.site_id)
            & raw.date.between(r.change_date - 15 * DAY, r.change_date)
        ].sort_values("date")
        cut = 10000 if r.state_t7 == 2 else 1000
        pair = g.tail(2)
        authority = quotes[
            quotes.site.eq(r.site_id) & quotes.board_id.eq(r.board_id)
        ].sort_values("date")
        chosen = authority.tail(2) if len(authority) >= 2 else pair
        field = "press_cells" if len(authority) >= 2 else "cells"
        ok = len(chosen) == 2 and bool(chosen[field].ge(cut).all())
        c = dict(
            site_id=r.site_id,
            issue_at=r.issue_at,
            stage_before=r.state_asof,
            stage_after=r.state_t7,
            input_sample=r.sample_date,
            input_published=pd.Timestamp(r.cells_available_at).normalize(),
            target_at=r.target_date,
            up_signal=r.up_hit,
            shown=bool(r.fresh),
            effective=r.change_date,
            hour=exact.hour_kst.iloc[0] if len(exact) else None,
            lead_hours=r.notice_hours,
            board_id=r.board_id,
            distributed=exact.distributed.iloc[0] if len(exact) else None,
            registered=exact.registered.iloc[0] if len(exact) else None,
            pair_source="발령문" if field == "press_cells" else "현황표 최근 15일",
            last_two_reach_band=ok,
        )
        for num, y in enumerate(chosen.itertuples(), 1):
            c[f"sample{num}"] = y.date
            c[f"published{num}"] = y.published
            c[f"reaches{num}"] = getattr(y, field) >= cut
        cases.append(c)
    cases = pd.DataFrame(cases).sort_values(["issue_at", "site_id"])
    # Explore a fixed 14-day offset in issue dates. Do not assign the nearest event without a bound.
    e = w[w.entry][
        KEY
        + [
            "year",
            "target_sample_date",
            "target_available_at",
            "cells_hit",
            "warn",
            "state_t7",
            "fresh",
        ]
    ].copy()
    e["later_issue"] = e.issue_at + 14 * DAY
    j = cases[cases.stage_after.eq(2)].rename(
        columns={"issue_at": "later_issue", "up_signal": "later_rise_signal"}
    )
    e = e.merge(j, on=["site_id", "later_issue"], how="left", validate="1:1")
    e["linked"] = e.effective.notna()
    e["sample_to_effect"] = (e.effective - e.target_sample_date).dt.days
    e["post_to_effect"] = (e.effective - e.target_available_at.dt.normalize()).dt.days
    e["issue_to_effect"] = (e.effective - e.issue_at).dt.days
    return w, cases, e


def run(out):
    w, c, e = timeline()
    table(e, local(3) / "onsets.csv")
    table(c, local(3) / "rises.csv")
    by = []
    for tag, grp in [("2022~2025", e[e.year.lt(2026)]), ("2026", e[e.year.eq(2026)])]:
        v = grp[grp.linked]
        by.append(
            dict(
                period=tag,
                entries=len(grp),
                same_issue_up=int(grp.warn.sum()),
                linked=len(v),
                model_high=int(v.cells_hit.sum()),
                min_days=int(v.sample_to_effect.min()),
                max_days=int(v.sample_to_effect.max()),
                min_post_days=int(v.post_to_effect.min()),
                max_post_days=int(v.post_to_effect.max()),
                same_day_post=int(v.post_to_effect.eq(0).sum()),
            )
        )
    t = pd.DataFrame(by)
    table(t, out / "lag_summary.csv")
    check(
        len(c) == 26
        and t.entries.tolist() == [13, 3]
        and t.linked.tolist() == [9, 2]
        and t.same_issue_up.tolist() == [3, 0]
        and t.model_high.iloc[0] == 4,
        "신규 사건 시차",
    )
    check(
        (e[e.warn].state_t7 == 1).all()
        and e[e.year.lt(2026)].post_to_effect.min() == 0
        and e.post_to_effect.max() == 8,
        "공개일 간격",
    )
    check(c[c.issue_at.dt.year.eq(2026)].lead_hours.eq(18).all(), "실제 시차")
    s = (
        w[w.above]
        .groupby(["year", "kind"])
        .agg(n=("year", "size"), hit=("cells_hit", "sum"), shown=("fresh", "sum"))
        .reset_index()
    )
    s["hit"] = s.hit.astype(int)
    table(s, out / "high_types.csv")
    g = (
        c.groupby(c.issue_at.dt.year.rename("year"))
        .agg(
            events=("site_id", "size"),
            dates=("issue_at", "nunique"),
            time_known=("hour", "count"),
            two_samples=("last_two_reach_band", "sum"),
            median_hours=("lead_hours", "median"),
        )
        .reset_index()
    )
    table(g, out / "rise_evidence.csv")
    lag = t.copy()
    lag.columns = [
        "발행 연도",
        "신규",
        "같은 주 상향",
        "2주 뒤 경계",
        "연결 중 고농도 예측",
        "채수 최소 일",
        "최대 일",
        "등록 최소 일",
        "최대 일",
        "당일 등록",
    ]
    write(
        out / "README.md",
        f"""# 03 · 채수는 언제였고, 언제 볼 수 있었나

전주 목표 시료가 1만 세포/mL 미만이고 이번 시료가 그 이상이면 신규로 분류했다. 전주 기록이 없으면 시작 여부가 미상이다. [고농도 유형](high_types.csv)에 지속 건과 분리했다. 신규 시료의 발행일에서 14일 뒤 같은 지점의 발행 주에 경계 상향이 있었는지 확인했다. 표의 ‘일’은 각각 채수일과 해당 시료의 현황표 게시일에서 발효일까지 달력상 차이다.

{md(lag)}

개발 기간의 같은 주 상향 3건은 모두 관심 진입이었다. 경계 상향 9건은 전부 두 발행 주 전의 신규 고농도와 연결되지만, 이때 실제 모델이 고농도라고 예측한 것은 4건이다. 게시일과 발효일이 같으면 먼저 볼 수 있었는지 모른다. 시차를 사후에 찾았으므로 새로운 기간에 확인해야 한다.

[공식 상향 근거](rise_evidence.csv)와 개인 작업본의 private/rises.csv는 26건의 기준 시각, 당시에 쓴 채수일·게시일, 실제 발효, 문서상 배포, 게시판 등록과 원문 번호를 연결한다. 발령문에서 사건 지점의 두 채수를 확인하면 그 쌍을, 없으면 발효 전 15일 이내 현황표의 마지막 두 시료를 대조했다. 수치가 각각 목표 경계에 도달했는지 나타낼 뿐 경보 발령 요건 전체를 재현하지 않는다. 2024년 이전 매뉴얼은 발효 시각이 없어 시간 단위 계산에서 뺐다.

2026년 상향 5건은 모두 발행 18시간 뒤 발효됐다. [10월 문의](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1899320&boardMasterId=237&menuId=2290)는 현황표에 두 시료가 없어서 [연결표](lag_summary.csv)의 기존 정답에 추가하지 않았다. 발효 당일의 점검 가능 시간은 실제 열람 시각과 담당자 준비 시간에 따라 달라진다.""",
    )
    return dict(
        rises=len(c),
        entries=len(e),
        linked=int(e.linked.sum()),
        known_hours=int(c.hour.notna().sum()),
    )
