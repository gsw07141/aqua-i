"""Target use flags live outside the original model and never become inputs."""

import numpy as np
import pandas as pd
from core import KEY, AN, PRO, readpanel, table, write, md, check
from panel import weekly
from paths import local


def map_window(df, day):
    a = df.copy().rename(columns={"site": "site_id"})
    lead = 7 + (a[day].dt.weekday + 3) % 7 - 3
    a["issue_at"] = a[day] - pd.to_timedelta(lead, unit="D")
    a["offset"] = (lead - 7).abs()
    return a[lead.between(5, 9)].sort_values(["offset", day])


def prepare():
    w = pd.concat([weekly(), weekly("test")], ignore_index=True)
    rev = readpanel(AN / "weekly_targets_review.csv")
    w = w.merge(
        rev[KEY + ["value_hold", "shifted", "provenance", "review_date"]],
        on=KEY,
        validate="1:1",
    )
    check(len(w) == 1530 and not w.duplicated(KEY).any(), "발행 수")
    w["date_hold"] = w.shifted.eq(True) & w.target_cells.notna()
    w["count_hold"] = w.value_hold.eq(True) & w.target_cells.notna()
    check((~w.date_hold | w.count_hold).all(), "날짜 보류")
    check(
        w.target_sample_date.eq(pd.to_datetime(w.review_date))[
            w.target_cells.notna()
        ].all(),
        "시료 날짜 일치",
    )
    s = pd.read_csv(PRO / "samples.csv", parse_dates=["date", "published"])
    valid = s[s.cells.notna() & s.cells_dispute.isna()]
    q = (
        map_window(valid, "date")
        .drop_duplicates(KEY)
        .rename(columns={"file": "target_file"})
    )
    w = w.merge(
        q[KEY + ["date", "cells", "target_file", "published"]],
        on=KEY,
        how="left",
        validate="1:1",
    )
    check(
        np.allclose(w.cells, w.target_cells, equal_nan=True)
        and (
            w.date.eq(w.target_sample_date)
            | w.date.isna() & w.target_sample_date.isna()
        ).all(),
        "5~9일 창",
    )
    check(
        (w.published.eq(w.target_available_at.dt.normalize()) | w.date.isna()).all(),
        "가용 시각",
    )
    a = map_window(
        pd.read_csv(AN / "annual_samples.csv", parse_dates=["date"]), "date"
    ).drop_duplicates(KEY)
    w = w.merge(a[KEY + ["missing_reason"]], on=KEY, how="left", validate="1:1")
    quotes = pd.read_csv(
        local(1) / "press_quotes.csv", parse_dates=["date", "registered"]
    )
    conflicts = quotes.loc[
        quotes.status.isin(["press_conflict", "source_conflict"]), ["site", "date"]
    ].drop_duplicates()
    conflicts.columns = ["site_id", "target_sample_date"]
    w["press_disagree"] = pd.MultiIndex.from_frame(
        w[["site_id", "target_sample_date"]]
    ).isin(pd.MultiIndex.from_frame(conflicts))
    extra = map_window(quotes[quotes.status.eq("press_only")], "date").drop_duplicates(
        KEY
    )
    extra = extra[KEY + ["date", "registered", "board_id", "press_cells"]].rename(
        columns={
            "date": "press_sample",
            "registered": "press_registered",
            "board_id": "press_board",
        }
    )
    w = w.merge(extra, on=KEY, how="left", validate="1:1")
    check(
        not (w.press_cells.notna() & w.target_cells.notna()).any(),
        "인용값으로 원자료 대체",
    )
    w["band_ok"] = w.target_band.notna()
    w["log_ok"] = w.band_ok & ~w.count_hold
    w["chla_ok"] = w.target_chla.notna() & ~w.date_hold
    w["day7_ok"] = w.lead_days.eq(7) & ~w.date_hold
    w["classification"] = np.select(
        [
            w.count_hold,
            w.press_disagree,
            w.band_ok,
            w.press_cells.notna(),
            w.retro_only,
            w.missing_reason.eq("미채수"),
            w.missing_reason.eq("결빙"),
            w.missing_reason.eq("채수불가"),
            w.missing_reason.eq("-"),
        ],
        [
            "연차 값·일자 보류",
            "발령문 충돌",
            "현황표",
            "발령문만 확인",
            "연차 보완만 확인",
            "미채수 기재",
            "결빙 기재",
            "채수불가 기재",
            "대시 기재",
        ],
        default="현재 자료에서 확인 불가",
    )
    # A sample taken on the issue Monday is not counted as a later visit.
    by_site = {name: g.sort_values("date") for name, g in valid.groupby("site")}
    early = []
    for r in w.itertuples():
        g = by_site[r.site_id]
        f = g[(g.date > r.issue_at) & (g.date < r.target_sample_date)]
        early.append(
            (
                len(f),
                f.date.iloc[0] if len(f) else pd.NaT,
                f.cells.iloc[0] if len(f) else np.nan,
            )
        )
    w[["earlier_n", "earlier_day", "earlier_value"]] = pd.DataFrame(
        early, index=w.index
    )
    w["earlier_diff_high"] = w.earlier_n.gt(0) & w.earlier_value.ge(10000).ne(w.above)
    return w


def run(out):
    w = prepare()
    cols = [
        "classification",
        "target_file",
        "published",
        "date_hold",
        "count_hold",
        "press_disagree",
        "band_ok",
        "log_ok",
        "chla_ok",
        "day7_ok",
        "provenance",
        "missing_reason",
        "press_sample",
        "press_registered",
        "press_board",
        "press_cells",
        "earlier_n",
        "earlier_day",
        "earlier_value",
        "earlier_diff_high",
    ]
    table(w[KEY + cols], local(2) / "eligibility.csv")
    table(
        w.loc[w.count_hold | w.press_disagree | w.press_cells.notna(), KEY + cols],
        local(2) / "exceptions.csv",
    )
    by = w.groupby(["year", "classification"]).size().reset_index(name="n")
    table(by, out / "target_status.csv")
    summary = (
        w.groupby("year")
        .agg(
            total=("year", "size"),
            bands=("band_ok", "sum"),
            count_hold=("count_hold", "sum"),
            date_hold=("date_hold", "sum"),
            log_ok=("log_ok", "sum"),
            chla_ok=("chla_ok", "sum"),
            day7_ok=("day7_ok", "sum"),
            other_conflicts=("press_disagree", "sum"),
            press_only=("press_cells", "count"),
            earlier=("earlier_n", lambda x: x.gt(0).sum()),
            high_changes=("earlier_diff_high", "sum"),
        )
        .reset_index()
    )
    table(summary, out / "annual_eligibility.csv")
    t = w[w.year.eq(2026)]
    check(
        w.count_hold.sum() == 9
        and w[w.year.ge(2022)].count_hold.sum() == 6
        and w.date_hold.sum() == 4,
        "회귀 보류행",
    )
    check(
        t.earlier_n.gt(0).sum() == 20
        and t.earlier_diff_high.sum() == 3
        and t.lead_days.value_counts().to_dict() == {7.0: 69, 8.0: 3},
        "첫 시료와 목표 시료 비교",
    )
    check(
        t.press_cells.count() == 2
        and t.target_cells.count() == 72
        and by.n.sum() == 1530,
        "보완과 기준 분리",
    )
    title = summary[
        [
            "year",
            "total",
            "bands",
            "count_hold",
            "date_hold",
            "log_ok",
            "chla_ok",
            "earlier",
            "high_changes",
        ]
    ].copy()
    title.columns = [
        "연도",
        "지점·주",
        "구간",
        "연차 보류",
        "그중 날짜",
        "로그 허용",
        "엽록소 허용",
        "앞선 채수",
        "판정 변경",
    ]
    write(
        out / "README.md",
        f"""# 02 · 약 7일 뒤 채수와 정답 채택 기준

[현황표 856개 지점·일](../../02_processing/README.md)에서 발행 5~9일 뒤 7일에 가장 가까운 날짜를 다시 골랐다. 거리가 같으면 앞선 날짜를 택한다. 2026년 채수 정답은 7일 뒤 69건과 8일 뒤 3건이다. 당일을 빼고도 20건에 목표보다 앞선 채수가 있었다. 최초 후속 채수로 바꾸면 이 중 3건에서 1만 세포/mL 이상 여부가 달라진다.

{md(title)}

- **구간**은 기존 현황표의 등급을 유지한다. [연차 대조](../../../02_data_analysis/annual_review/review.md)에서 같은 구간 안의 연속값이나 날짜를 보류한 9건은 로그 세포수 분석에서 뺀다. 날짜가 다른 4건은 정확히 7일 뒤 분석과 클로로필-a 회귀에서도 제외한다. 연차 대조가 불가능한 연도는 검증 완료로 간주하지 않는다.
- **발령문**과 현황표 수치 충돌은 별도 표시하고 현황표 기준을 보존한다. 정답 민감도에서 충돌 제외와 발령문 단독 관측 추가를 각각 다룬다. 연차 보완과 발령문 인용을 과거 입력으로 소급하지 않는다. 분석용 보류 표시는 모델 입력에 없다.
- **공백**은 원문에 미채수·채수불가·결빙이 적혀 있을 때만 해당 사유를 쓴다. 대시와 공개표 공백은 미확인이다. 2026년 75건은 현황표 정답이 없고 이 중 2건은 발령문에만 있다. 0과 결측은 다른 상태다.

[연도별 사용 가능 수](annual_eligibility.csv)는 과거 입력·학습 시점 조건을 적용하기 전 수다. [표시 사유](target_status.csv)는 한 행에 하나씩 집계했다. 원표의 경계 27행은 계속 제외한다. 개인 작업본의 private/eligibility.csv는 지점·발행일별 채택 표식과 출처를 담는다.""",
    )
    return dict(
        rows=len(w),
        held_count=int(w.count_hold.sum()),
        held_date=int(w.date_hold.sum()),
        early_samples_2026=20,
        changed_high=3,
    )
