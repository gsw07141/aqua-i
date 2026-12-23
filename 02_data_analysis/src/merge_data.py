"""월요일 0시 기준 결합. 공개 기록과 회고 집계를 명시적으로 구분한다."""

import numpy as np
import pandas as pd

from alerts import band
from utils import META, MID, OUT, SITES, TABLE, log, save
from weekly_dictionary import write_dictionary

LINKS = {
    "문의": ("3008G50", 36.50800833, 127.501975, 131, "청주", "3008B50"),
    "추동": ("3008G40", 36.37486667, 127.49234722, 133, "대전", "3008B40"),
    "회남": ("3008G30", 36.43181667, 127.55243333, 226, "보은", "3008B30"),
}
KEY = ["site_id", "issue_at"]
DAY = pd.Timedelta(days=1)


def windows(df, agg):
    """예측일을 인덱스로 둔다. 합·평균은 달력 7일 완전 관측만 허용한다."""
    daily = df.set_index("date").sort_index().asfreq("D")
    out = {}
    for col, func in agg.items():
        a = daily[col].shift(2)
        out[col + "_days"] = a.rolling(7, min_periods=1).count()
        out[col + "_7d"] = a.rolling(7, min_periods=7).agg(func)
        if col in ["air_temp", "rain", "dam_rain", "inflow", "outflow"]:
            out[col + "_7d_prev"] = out[col + "_7d"].shift(7)
            out[col + "_7d_lag2"] = out[col + "_7d"].shift(14)
    if "level" in daily:
        out["level_last"] = daily.level.shift(2)
        out["level_change"] = daily.level.shift(2) - daily.level.shift(9)
    a = pd.DataFrame(out)
    return a.loc[a.index.weekday == 0].rename_axis("issue_at").reset_index()


def weekly_samples(cal, samples):
    """역사 입력은 당시 공개한 최초 판본을 사용하고 불일치가 드러난 뒤에는 해당 항목을 보류한다."""
    rows = []
    for site, panel in cal.groupby("site_id"):
        s = samples.loc[samples.site == site].sort_values("date")
        dates = s.date.to_numpy("datetime64[ns]")
        pub = s.available_at.to_numpy("datetime64[ns]")
        values = {k: s[k].to_numpy() for k in ("cells", "water_temp", "chla")}
        dis = {k: s[k + "_dispute"].to_numpy("datetime64[ns]") for k in values}
        for issue in panel.issue_at:
            t = issue.to_datetime64()
            row = {"site_id": site, "issue_at": issue}
            for k, v in values.items():
                valid = (
                    (pub < t) & (dates < t) & np.isfinite(v) & (np.isnat(dis[k]) | (dis[k] >= t))
                )
                ix = np.flatnonzero(valid)
                if ix.size:
                    j = ix[-1]
                    row[k + "_last"] = v[j]
                    row[k + "_age_days"] = (t - dates[j]) / np.timedelta64(1, "D")
                    row[k + "_available_at"] = pub[j]
                if k == "cells" and ix.size:
                    row["sample_date"] = dates[j]
                    row["source_record_id"] = s.file.iloc[j]
                if k == "water_temp" and ix.size >= 2:
                    row["water_temp_mean2"] = v[ix[-2:]].mean()
            delta = (dates - t) / np.timedelta64(1, "D")
            ix = np.flatnonzero(
                (delta >= 5) & (delta <= 9) & np.isfinite(values["cells"]) & np.isnat(dis["cells"])
            )
            if ix.size:
                j = ix[np.argmin(abs(delta[ix] - 7))]
                row.update(
                    target_cells=values["cells"][j],
                    target_sample_date=dates[j],
                    target_available_at=pub[j],
                    lead_days=delta[j],
                    target_file=s.file.iloc[j],
                )
            rows.append(row)
    x = pd.DataFrame(rows)
    x["target_band"] = band(x.target_cells)
    x["last_band"] = band(x.cells_last)
    return x


def main():
    dates = pd.date_range("2016-01-04", "2026-12-14", freq="W-MON")
    calendar = pd.MultiIndex.from_product([SITES, dates], names=KEY).to_frame(index=False)
    links = pd.DataFrame.from_dict(
        LINKS,
        orient="index",
        columns=["g_code", "lat", "lon", "station", "weather_city", "nearby_b"],
    )
    links = links.rename_axis("site_id").reset_index()
    links["evidence"] = "K03 p.25 / K08 / K04 관할 시군 기준 후보"
    links["history"] = "유효기간 미확인"
    save(links, META / "site_mapping.csv")
    x = calendar.merge(links.iloc[:, :5], validate="m:1")
    x["target_date"] = x.issue_at + 7 * DAY
    phase = (
        (x.issue_at.dt.dayofyear - 1) * 2 * np.pi / (365 + x.issue_at.dt.is_leap_year.astype(int))
    )
    x["season_sin"] = np.sin(phase)
    x["season_cos"] = np.cos(phase)
    daily = pd.read_csv(OUT / "alerts_daily.csv", parse_dates=["date"])
    daily["next"] = daily.groupby("site").stage.shift(-1)
    # 일요일 종료 시점은 월요일 자정 직전. 일자만 있고 자정 전환 가능성이 있는 경우는 보류한다.
    weekly = daily[daily.date.dt.weekday == 6].copy()
    weekly["issue_at"] = weekly.date + DAY
    weekly["site_id"] = weekly.site
    weekly["state_asof"] = weekly.stage.mask(
        (weekly.stage != weekly.next) & (weekly.date.dt.year < 2025)
    ).astype("Int64")
    weekly["state_t7"] = weekly.groupby("site").state_asof.shift(-1)
    x = x.merge(weekly[KEY + ["state_asof", "state_t7", "source"]], how="left", validate="1:1")
    samples = pd.read_csv(
        OUT / "samples.csv",
        parse_dates=["date", "available_at", "cells_dispute", "water_temp_dispute", "chla_dispute"],
    )
    x = x.merge(weekly_samples(calendar, samples), on=KEY, how="left", validate="1:1")
    w, d, e = [
        pd.read_csv(MID / (k + "_daily.csv"), parse_dates=["date"])
        for k in ["weather", "dam", "era"]
    ]
    weather = pd.concat(
        [
            windows(
                block,
                {
                    "air_temp": "mean",
                    "rain": "sum",
                    "rain_checked": "sum",
                    "wind": "mean",
                    "sunshine": "sum",
                },
            ).assign(station=k)
            for k, block in w.groupby("station")
        ]
    )
    hydro = windows(
        d, {"inflow": "mean", "outflow": "mean", "storage_pct": "mean", "dam_rain": "sum"}
    )
    era = windows(e, {"era_solar": "sum", "era_rain": "sum", "era_temp": "mean"})
    for v, key, kind in [
        (weather, ["station", "issue_at"], "1:1"),
        (hydro, ["issue_at"], "m:1"),
        (era, ["issue_at"], "m:1"),
    ]:
        x = x.merge(v, on=key, how="left", validate=kind)
    assert len(calendar) == len(x) and not x.duplicated(KEY).any()
    assert x.lead_days.dropna().between(5, 9).all()
    for k in ("cells", "water_temp", "chla"):
        assert (x[k + "_available_at"].isna() | (x[k + "_available_at"] < x.issue_at)).all()
    assert not x.dropna(subset=["target_cells"]).duplicated(["site_id", "target_sample_date"]).any()
    save(x, OUT / "weekly_integrated.csv")
    save(
        x[
            KEY
            + [
                "target_date",
                "target_sample_date",
                "target_available_at",
                "target_cells",
                "target_band",
                "lead_days",
                "target_file",
                "state_t7",
            ]
        ],
        OUT / "weekly_targets.csv",
    )
    # 수집 시각이 없는 외부 일자료·정답·사후 발령 이력을 특징 파일에서 배제한다.
    cols = KEY + [
        "season_sin",
        "season_cos",
        "sample_date",
        "source_record_id",
        "water_temp_mean2",
        "last_band",
    ]
    cols += [
        k + suffix
        for k in ("cells", "water_temp", "chla")
        for suffix in ("_last", "_age_days", "_available_at")
    ]
    save(x[cols], OUT / "weekly_inputs.csv")
    write_dictionary(x, cols)
    counts = x.dropna(subset=["target_cells"]).groupby(["lead_days", "target_band"]).size()
    save(counts.unstack(fill_value=0).reset_index(), TABLE / "lead_counts.csv")
    flags = pd.DataFrame(
        {
            "total": 1,
            "valid": x.target_cells.notna(),
            "exact": x.lead_days.eq(7),
            "state": x.state_t7.notna(),
            "both": x.target_cells.notna() & x.cells_last.notna(),
            "recent": x.target_cells.notna() & x.cells_age_days.le(14),
            "weather": x.air_temp_7d.notna() & x.wind_7d.notna() & x.sunshine_7d.notna(),
            "hydro": x.inflow_7d.notna() & x.outflow_7d.notna(),
            "rain": x.rain_7d.notna(),
        }
    )
    save(
        flags.groupby([x.site_id, x.issue_at.dt.strftime("%Y-%m").rename("month")])
        .sum()
        .reset_index(),
        TABLE / "availability.csv",
    )
    result = flags.sum().rename("matched").to_frame()
    result["calendar"] = len(x)
    result["match_pct"] = 100 * result.matched / len(x)
    result["unmatched"] = len(x) - result.matched
    save(result.rename_axis("test").reset_index(), TABLE / "join_rates.csv")
    log("통합 표 %s, 고유 키 %d", x.shape, len(x.drop_duplicates(KEY)))


if __name__ == "__main__":
    main()
