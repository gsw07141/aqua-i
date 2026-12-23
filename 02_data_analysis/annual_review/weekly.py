"""회고용 정답 재구성. 공표 시각이 확인된 훈련·입력과 분리한다."""

import numpy as np
import pandas as pd
from collect import BASE, OUT
from extract import save

WKEY = ["site_id", "issue_at"]
DAY = pd.Timedelta(days=1)


def original():
    safe = pd.read_csv(
        BASE / "data/processed/weekly_inputs.csv",
        parse_dates=["issue_at", "sample_date", "cells_available_at"],
    )
    t = pd.read_csv(
        BASE / "data/processed/weekly_targets.csv",
        parse_dates=["issue_at", "target_date", "target_sample_date", "target_available_at"],
    )
    state = pd.read_csv(
        BASE / "data/processed/weekly_integrated.csv",
        usecols=[*WKEY, "state_asof"],
        parse_dates=["issue_at"],
    )
    assert len(safe) == len(t) == len(state)
    w = safe.merge(t, on=WKEY, validate="1:1").merge(state, on=WKEY, validate="1:1")
    assert len(w) == len(safe) and w.issue_at.dt.weekday.eq(0).all()
    assert (w.target_date - w.issue_at).eq(7 * DAY).all()
    for col in ("cells", "chla", "water_temp"):
        valid = w[col + "_last"].notna()
        assert (
            pd.to_datetime(w.loc[valid, col + "_available_at"]) < w.loc[valid, "issue_at"]
        ).all()
    assert ((w.issue_at - w.sample_date).dt.days.dropna() == w.cells_age_days.dropna()).all()
    return w


def candidates(m, calendar):
    # 열려 있는 월요일 창은 겹치지 않는다. 각 관측의 허용 발행일을 역산해 동률이면 과거 날짜 우선.
    c = (
        m.loc[m.review_band.notna()]
        .rename(columns={"site": "site_id", "date": "review_date"})
        .copy()
    )
    c["issue_at"] = c.review_date - pd.to_timedelta(
        7 + (c.review_date.dt.weekday + 3) % 7 - 3, unit="D"
    )
    c["review_lead"] = (c.review_date - c.issue_at).dt.days
    c["offset"] = (c.review_lead - 7).abs()
    c["eligible"] = c.review_lead.between(5, 9) & c.issue_at.dt.year.ge(2017)
    c["selected"] = False
    c.loc[
        c[c.eligible].sort_values(["offset", "review_date"]).drop_duplicates(WKEY).index, "selected"
    ] = True
    selected = c[c.selected].copy()
    assert (
        pd.MultiIndex.from_frame(selected[WKEY])
        .isin(pd.MultiIndex.from_frame(calendar[WKEY]))
        .all()
    )
    return c, selected


def build(m, quotes):
    w = original()
    candidates_all, sel = candidates(m, w)
    # 구 정답도 같은 규칙으로 전수 재현한다.
    old = m.copy()
    old.review_band = old.band_k02.mask(old.cells_dispute.notna())
    _, check = candidates(old, w)
    v = w.merge(check[WKEY + ["review_band", "review_date"]], how="left", on=WKEY, validate="1:1")
    assert v.target_band.equals(v.review_band)
    assert (v.target_sample_date.eq(v.review_date) | v.review_date.isna()).all()
    pick = [
        "review_date",
        "review_lead",
        "review_band",
        "review_cells",
        "review_available_at",
        "provenance",
        "file",
        "date_ann",
        "report_year",
        "pdf_page",
        "date_row",
        "shifted",
        "value_hold",
    ]
    w = w.merge(sel[WKEY + pick], how="left", on=WKEY, validate="1:1")
    w["added"] = w.review_band.notna() & w.target_band.isna()
    w["retro_only"] = w.review_band.notna() & w.review_available_at.isna()
    w["strict_d7"] = w.review_lead.eq(7) & w.shifted.eq(False)
    w["old_d7"] = w.lead_days.eq(7)
    w["recent_input"] = w.cells_age_days.between(0, 14)
    w["countable"] = w.review_band.notna() & w.cells_last.notna()
    w["state_up"] = w.state_t7.gt(w.state_asof).where(w.state_asof.notna() & w.state_t7.notna())
    for col in ["target_band", "review_band"]:
        w[col + "_prev"] = w.groupby("site_id")[col].shift(1)
        assert w.groupby("site_id").issue_at.diff().dropna().eq(7 * DAY).all()
    assert w.loc[w.target_band.notna(), "target_band"].equals(
        w.loc[w.target_band.notna(), "review_band"]
    )
    assert (
        w.loc[w.target_band.notna(), "target_sample_date"]
        .eq(w.loc[w.target_band.notna(), "review_date"])
        .all()
    )
    assert w.added.eq(w.retro_only).all()
    assert w.loc[w.added, "issue_at"].dt.year.between(2017, 2024).all()
    # 별도 민감도 표. 발령 관련 공지의 선택 편향을 본 표로 가져오지 않는다.
    q = quotes.loc[quotes.status.eq("candidate")].drop_duplicates(["site", "date"]).copy()
    q["review_band"] = np.searchsorted([1000, 10000], q.press_cells, side="right")
    qc, qs = candidates(q, w)
    qs = qs.merge(w[WKEY + ["target_band"]], on=WKEY, validate="1:1")
    assert qs.target_band.isna().all()
    save(
        qc[
            WKEY
            + [
                "board_id",
                "review_date",
                "press_cells",
                "review_band",
                "review_lead",
                "eligible",
                "selected",
            ]
        ],
        "press_sensitivity",
    )
    save(
        candidates_all.loc[
            candidates_all.review_band.eq(2),
            WKEY + ["review_date", "review_lead", "provenance", "eligible", "selected"],
        ],
        "high_sampling",
    )
    save(
        w[
            WKEY
            + [
                "target_date",
                "target_sample_date",
                "target_band",
                *pick,
                "added",
                "retro_only",
                "strict_d7",
                "state_asof",
                "state_t7",
            ]
        ],
        "weekly_targets_review",
    )
    # 전 과정 검토용. 훈련 입력은 별도 weekly_inputs.csv만 참조한다.
    save(w, "weekly_review")
    return w


def coverage(w):
    stats = []
    for period, data in [
        ("calendar", w),
        ("2017-24", w[w.issue_at.dt.year.between(2017, 2024)]),
        ("2017-25", w[w.issue_at.dt.year.between(2017, 2025)]),
        *w.groupby(w.issue_at.dt.year),
    ]:
        for site, d in [("전체", data), *data.groupby("site_id")]:
            for version, band, exact in [
                ("original", "target_band", "old_d7"),
                ("review", "review_band", "strict_d7"),
            ]:
                labeled = d[band].notna()
                both = labeled & d.cells_last.notna()
                recent = labeled & d.recent_input
                stats.append(
                    {
                        "period": period,
                        "site": site,
                        "version": version,
                        "calendar": len(d),
                        "labeled": labeled.sum(),
                        "pct": 100 * labeled.mean(),
                        "exact": d[exact].sum(),
                        "input_target": both.sum(),
                        "recent": recent.sum(),
                        "exact_recent": (recent & d[exact]).sum(),
                        "high": d[band].eq(2).sum(),
                        "distinct_weeks": d.loc[both, "issue_at"].nunique(),
                        "older90": (both & d.cells_age_days.gt(90)).sum(),
                        "missing_input": (labeled & ~both).sum(),
                    }
                )
    panel = pd.DataFrame(stats)
    save(panel, "weekly_coverage")
    month = w.loc[w.issue_at.dt.year.between(2017, 2024)].copy()
    table = month.groupby(month.issue_at.dt.month.rename("month")).agg(
        calendar=("issue_at", "size"),
        original=("target_band", "count"),
        review=("review_band", "count"),
        added=("added", "sum"),
        recent=("recent_input", "sum"),
    )
    table["labeled_recent"] = (
        (month.review_band.notna() & month.recent_input).groupby(month.issue_at.dt.month).sum()
    )
    save(table.reset_index(), "monthly_coverage")
    return panel


if __name__ == "__main__":
    m = pd.read_csv(
        OUT / "observations_review.csv", parse_dates=["date", "date_ann", "review_available_at"]
    )
    q = pd.read_csv(OUT / "press_quotes_2025.csv", parse_dates=["date"])
    w = build(m, q)
    p = coverage(w)
    print(
        p[(p.site == "전체") & p.period.isin(["calendar", "2017-24", "2017-25"])].to_string(
            index=False
        )
    )
    print(w[w.added].groupby("provenance").cells_age_days.describe())
