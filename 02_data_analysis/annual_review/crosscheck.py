"""출처별 관측·날짜·수온·경보일수 대조. 기존 주간 입력·정답은 읽기 전용이다."""

import re

import numpy as np
import pandas as pd
from collect import BASE, RAW, pdf_text
from extract import KEY, SITES, document, save


def band(series):
    return pd.Series(
        np.searchsorted([1000, 10000], series, side="right"), index=series.index
    ).where(series.notna())


def check_bad_dates(m, editions):
    """게시 연도 + 원문 월일을 가설로만 두고 독립적인 같은 지점·수온·세포수와 비교한다."""
    bad = editions[editions.bad_date].copy().rename(columns={"date": "invalid_date"})
    md = bad.date_text.str.extract(r"^\d{3,4}[.-](\d+)[.-](\d+)")
    bad["date"] = pd.to_datetime(
        {"year": pd.to_datetime(bad.published).dt.year, "month": md[0], "day": md[1]}
    )
    keys = KEY + ["file", "date_text", "published", "cells", "water_temp"]
    ref = m[KEY + ["ann_temp", "ann_cells", "water_temp", "cells", "available_at"]]
    b = bad[keys].merge(ref, on=KEY, how="left", suffixes=("_bad", ""), validate="m:1")
    annual_match = b.cells_bad.eq(b.ann_cells) & b.water_temp_bad.eq(b.ann_temp)
    later_match = (
        b.cells_bad.eq(b.cells)
        & b.water_temp_bad.eq(b.water_temp)
        & (pd.to_datetime(b.published) < b.available_at)
    )
    b["evidence"] = np.select(
        [annual_match, later_match], ["annual", "later_k02"], default="unconfirmed"
    )
    save(b, "year_errors")
    return b.loc[annual_match, KEY].drop_duplicates()


def align(a, quotes):
    s = pd.read_csv(BASE / "data/processed/samples.csv", parse_dates=["date", "available_at"])
    s = s[
        KEY
        + [
            "file",
            "cells",
            "chla",
            "water_temp",
            "available_at",
            "cells_dispute",
            "chla_dispute",
            "water_temp_dispute",
        ]
    ]
    av = a.loc[a.ann_cells.notna()].copy()
    # 같은 지점에서 양쪽 모두 정확 일치가 없고 날짜만 하루 다른 경우. 대체 날짜는 원문대로 남긴다.
    known = s.dropna(subset="cells")
    ak = av.set_index(KEY).index
    sk = known.set_index(KEY).index
    off = av.loc[~ak.isin(sk)].merge(known.loc[~sk.isin(ak)], on="site", suffixes=("_ann", ""))
    off = off[
        (off.date_ann - off.date).dt.days.abs().eq(1)
        & off.ann_cells.eq(off.cells)
        & off.ann_temp.eq(off.water_temp)
    ]
    assert not off.duplicated(KEY).any() and not off.duplicated(["site", "date_ann"]).any()
    assert (off.ann_chla.isna() | off.chla.isna() | off.chla.eq(off.ann_chla)).all()
    save(off, "date_pairs")
    av = av.rename(columns={"date": "date_ann"}).merge(
        off[["site", "date_ann", "date"]], how="left", on=["site", "date_ann"], validate="1:1"
    )
    av.date = av.date.fillna(av.date_ann)
    m = s.merge(av, on=KEY, how="outer", validate="1:1").sort_values(KEY).reset_index(drop=True)
    m["year"] = m.date.dt.year
    m["shifted"] = m.date_ann.notna() & m.date_ann.ne(m.date)
    m["both"] = m.cells.notna() & m.ann_cells.notna() & ~m.shifted
    for col, t in [("cells", "ann_cells"), ("water_temp", "ann_temp"), ("chla", "ann_chla")]:
        valid = m[col].notna() & m[t].notna() & ~m.shifted
        m[col + "_compared"] = valid
        m[col + "_diff"] = valid & m[col].ne(m[t])
    m["band_k02"] = band(m.cells)
    m["band_ann"] = band(m.ann_cells)
    m["band_diff"] = m.both & m.band_ann.ne(m.band_k02)
    m["new"] = m.ann_cells.notna() & m.cells.isna()
    m["restored"] = m.cells_dispute.notna() & m.both & ~m.cells_diff
    # 2020년 판본 차이는 전 판본 구간이 동일하고 연차와 첫 판본의 값이 일치할 때만 분류에 복귀.
    editions = pd.read_csv(BASE / "data/interim/reports_all.csv", parse_dates=["date"])
    rev = editions.merge(
        m.loc[m.cells_dispute.notna(), KEY + ["ann_cells", "band_ann"]], on=KEY, validate="m:1"
    )
    rev["agrees_cells"] = rev.cells.eq(rev.ann_cells)
    rev["agrees_band"] = band(rev.cells).eq(rev.band_ann)
    assert rev.agrees_band.all() and rev.groupby(KEY).agrees_cells.any().all()
    save(
        rev[KEY + ["file", "published", "cells", "ann_cells", "agrees_cells", "agrees_band"]],
        "revision_comparison",
    )
    recovered = check_bad_dates(m, editions)
    m["bad_year_match"] = pd.MultiIndex.from_frame(m[KEY]).isin(pd.MultiIndex.from_frame(recovered))
    assert m.loc[m.bad_year_match, "new"].all()
    mismatches = quotes[quotes.status == "mismatch"]
    assert band(mismatches.cells).eq(band(mismatches.press_cells)).all()
    m = m.merge(
        mismatches[KEY + ["board_id", "press_cells"]].rename(
            columns={"board_id": "press_mismatch_id"}
        ),
        on=KEY,
        how="left",
        validate="1:1",
    )
    m["press_diff"] = m.press_mismatch_id.notna()
    m["review_band"] = m.band_k02.fillna(m.band_ann).mask(
        m.band_diff | (m.cells_dispute.notna() & ~m.restored)
    )
    m["value_hold"] = m.cells_diff | m.cells_dispute.notna() | m.shifted | m.press_diff
    m["review_cells"] = m.cells.fillna(m.ann_cells).mask(m.value_hold)
    m["provenance"] = np.select(
        [
            m.review_band.isna(),
            m.shifted,
            m.restored,
            m.cells_diff,
            m.bad_year_match,
            m.press_diff,
            m.new,
            m.both,
        ],
        [
            "unresolved",
            "date_pair",
            "revision_agrees_band",
            "same_band_only",
            "annual_confirms_year",
            "press_diff_same_band",
            "annual_only",
            "same_cells",
        ],
        default="bulletin_only",
    )
    m["review_available_at"] = m.available_at.mask(m.new | m.restored | m.review_band.isna())
    save(m, "observations_review")
    save(
        m.loc[
            m.value_hold
            | m.water_temp_diff
            | m.chla_diff
            | m.band_diff
            | m.review_band.isna()
            | m.water_temp_dispute.notna()
            | m.chla_dispute.notna()
        ],
        "exceptions",
    )
    return m


def summary(a, m):
    rows = []
    for yr, g in m.loc[m.year <= 2024].groupby("year"):
        orig = g.cells.notna()
        aa = a[a.date.dt.year == yr]
        rows.append(
            {
                "year": yr,
                "original": orig.sum(),
                "annual": aa.ann_cells.count(),
                "original_high": g.cells.ge(10000).sum(),
                "annual_high": aa.ann_cells.ge(10000).sum(),
                "same_key": g.both.sum(),
                "values_differ": g.cells_diff.sum(),
                "bands_differ": g.band_diff.sum(),
                "date_pairs": g.shifted.sum(),
                "added": g.new.sum(),
                "added_high": (g.new & g.ann_cells.ge(10000)).sum(),
                "added_q1": (g.new & g.date.dt.month.le(3)).sum(),
                "restored": g.restored.sum(),
                "original_high_pct": 100 * g.cells.ge(10000).sum() / orig.sum(),
                "annual_high_pct": 100 * aa.ann_cells.ge(10000).sum() / aa.ann_cells.count(),
            }
        )
    counts = pd.DataFrame(rows)
    assert counts.annual.eq(counts.same_key + counts.date_pairs + counts.added).all()
    assert counts.original.eq(counts.same_key + counts.date_pairs).all()
    save(counts, "annual_coverage")
    return counts


def maxima(a, m):
    # 표 2-3-5는 0이 보조 행에 인쇄된 경우가 있어서 열의 가로 위치로 월을 복원한다.
    pages = {2017: 99, 2018: 99, 2019: 98, 2020: 96, 2021: 99, 2022: 99, 2023: 100, 2024: 105}
    vals = []
    for y, p in pages.items():
        text = pdf_text(RAW / f"{y}.pdf", p, p).split("대청호 월별(최대치)")[1]
        header = next(line for line in text.splitlines() if "5월" in line and "12월" in line)
        x = re.findall(r"\d+월", header)
        assert x == [f"{i}월" for i in range(5, 13)]
        block = text.split(header)[1].split("(세포/mL)")[0].split("(cells/mL)")[0]
        fields = sorted(
            (hit.start(), hit[0])
            for line in block.splitlines()
            for hit in re.finditer(r"[\d,]+", line)
        )
        assert len(fields) == 8, (y, fields)
        for month, (_, num) in enumerate(fields, 5):
            aa = a.loc[a.date.dt.year.eq(y) & a.date.dt.month.eq(month)]
            k = m.loc[m.year.eq(y) & m.date.dt.month.eq(month)]
            peak = aa.ann_cells.max()
            vals.append(
                {
                    "year": y,
                    "month": month,
                    "pdf_page": p,
                    "body_max": int(num.replace(",", "")),
                    "appendix_max": peak,
                    "k02_max": k.cells.max(),
                    "agrees": peak == int(num.replace(",", "")),
                }
            )
    out = pd.DataFrame(vals)
    save(out, "monthly_max_checks")
    return out


def annual_days(y, p):
    text = pdf_text(RAW / f"{y}.pdf", p, p).split("연도별 대청호")[1]
    assert all(k in text for k in SITES)
    lines = [line.split() for line in text.splitlines() if re.match(r"^\s*20\d{2}\s+", line)]
    result = {}
    for line in lines:
        if not 2017 <= int(line[0]) <= y:
            continue
        b = [int(v) if v != "-" else 0 for v in line]
        if y <= 2019:
            assert len(b) == 6
            b = [*b[:5], 0, b[5], 0]
        elif y <= 2022:
            assert len(b) == 7
            b = [*b[:5], 0, *b[5:]]
        assert len(b) == 8, (y, b)
        result[b[0]] = {"union": b[1], "회남": b[2:4], "추동": b[4:6], "문의": b[6:8]}
    return result


def alerts():
    # 연차표 2-3-4, 한국수자원공사 댐 발령현황, 최초 산출물의 일별 단계 등 세 계통 비교.
    pages = {2017: 99, 2018: 99, 2019: 97, 2020: 95, 2021: 98, 2022: 99, 2023: 100, 2024: 105}
    reports = {y: annual_days(y, p) for y, p in pages.items()}
    _, tabs = document(RAW / "2025_alert_days.hwpx")
    tab = next(t for t in tabs if t[0][:2] == ["연도", "대청댐(대청호)"])
    order = tab[1][:3]
    assert order == ["회남", "문의", "추동"]
    kw = {
        int(r[0]): dict(zip(order, [int(x) if x != "-" else 0 for x in r[1:4]], strict=True))
        for r in tab
        if re.fullmatch(r"20(?:1[7-9]|2[0-5])", r[0])
    }
    daily = pd.read_csv(BASE / "data/processed/alerts_daily.csv", parse_dates=["date"])
    events = pd.read_csv(BASE / "data/interim/alert_events.csv", parse_dates=["effective"])
    periods = pd.read_csv(BASE / "data/interim/alert_periods.csv", parse_dates=["start", "end"])
    out = []
    for year in range(2017, 2026):
        d = daily[daily.date.dt.year == year]
        assert (
            len(d) == 3 * (365 + pd.Timestamp(year, 1, 1).is_leap_year)
            and not d.duplicated(KEY).any()
        )
        rep = reports[2024].get(year)
        if year < 2025:
            assert rep == reports[year][year], (year, rep, reports[year][year])
        for site in SITES:
            g = d[d.site == site].sort_values("date")
            state = g.set_index("date").stage
            rebuilt = pd.Series(0, index=state.index)
            if year <= 2024:
                for t in periods[
                    periods.site.eq(site) & periods.start.dt.year.eq(year)
                ].itertuples():
                    assert rebuilt.loc[t.start : t.end].eq(0).all()
                    rebuilt.loc[t.start : t.end] = t.stage
            else:
                for t in (
                    events[events.site.eq(site) & events.effective.dt.year.eq(year)]
                    .sort_values("effective")
                    .itertuples()
                ):
                    rebuilt.loc[t.effective :] = t.stage
            assert (rebuilt == state).all()
            days = (state > 0).sum()
            union = d.loc[d.stage.gt(0), "date"].nunique()
            out.append(
                {
                    "year": year,
                    "site": site,
                    "source": g.source.iloc[0],
                    "stage1": state.eq(1).sum(),
                    "stage2": state.eq(2).sum(),
                    "total": days,
                    "kwater": kw[year][site],
                    "diff_kwater": days - kw[year][site],
                    "annual_page": pages.get(year),
                    "annual1": rep[site][0] if rep else None,
                    "annual2": rep[site][1] if rep else None,
                    "annual_total": sum(rep[site]) if rep else None,
                    "union": union,
                    "annual_union": rep["union"] if rep else None,
                }
            )
    df = pd.DataFrame(out)
    df["diff_annual"] = df.total - df.annual_total
    save(df, "alert_days_check")
    return df


if __name__ == "__main__":
    from collect import OUT

    a = pd.read_csv(OUT / "annual_samples.csv", parse_dates=["date"])
    m = align(a, pd.read_csv(OUT / "press_quotes_2025.csv", parse_dates=["date"]))
    print(m.provenance.value_counts(), summary(a, m).sum().iloc[1:-2])
    print(maxima(a, m).query("not agrees"))
    print(alerts().query("diff_kwater!=0 or diff_annual.abs()>0").to_string(index=False))
