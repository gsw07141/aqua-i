"""월별 HTML 일 관측과 댐 장부를 표준화하고 수질·경보 환산을 수행한다."""

import calendar
import json
import re

import numpy as np
import pandas as pd
from lxml import html

from alerts import alerts, clean_samples, read_bulletins
from utils import MID, OUT, RAW, TABLE, log, save

DAM_COLS = [
    "date",
    "level",
    "tailwater",
    "storage",
    "storage_pct",
    "dam_rain",
    "inflow",
    "local_inflow",
    "yongdam_release",
    "outflow",
    "power",
    "gate",
    "maintenance",
    "fish",
    "spillway",
    "daejeon",
    "cheongju",
    "irrigation",
]
MET = {"07": "air_temp", "06": "wind", "21": "rain", "35": "sunshine"}


def dam():
    frames = []
    for p in sorted((RAW / "dam").glob("*.xlsx")):
        df = pd.read_excel(p, header=3).dropna(how="all")
        assert "유입량" in df.columns[6] and "총방류량" in df.columns[9] and df.shape[1] == 18
        df.columns = DAM_COLS
        frames.append(df)
    d = pd.concat(frames, ignore_index=True).sort_values("date")
    d.date = pd.to_datetime(d.date)
    assert d.date.is_unique
    for c in DAM_COLS[1:]:
        d[c] = pd.to_numeric(d[c], errors="raise")
    return d


def weather():
    records = []
    checks = []
    for p in sorted((RAW / "kma").glob("*.html")):
        station, year, obs = p.stem.split("_")
        root = html.fromstring(p.read_text())
        assert root.xpath("//option[@selected]/@value")[:3] == [station, year, obs], p.name
        table = next(t for t in root.xpath("//table") if len(t.xpath(".//tr")) == 33)
        rows = [
            [td.text_content().strip() for td in tr.xpath("./th|./td")]
            for tr in table.xpath(".//tr")
        ]
        assert rows[0][1:] == [f"{m}월" for m in range(1, 13)]
        for m in range(1, 13):
            vals = []
            for d in range(1, calendar.monthrange(int(year), m)[1] + 1):
                assert rows[d][0] == f"{d}일"
                date = pd.Timestamp(int(year), m, d)
                if date > pd.Timestamp("2026-12-16"):
                    continue
                v = rows[d][m]
                if obs == "06" and "writeWindSpeed" in v:
                    v = re.search(r"writeWindSpeed\('([^']*)'", v)[1]
                n = float(v) if v not in ("", "-", "&amp;nbsp;", "&nbsp;") else np.nan
                vals.append(n)
                records.append((station, date, MET[obs], n))
            if obs == "21" and vals:
                total = pd.to_numeric(rows[-1][m], errors="coerce")
                ok = (
                    len(vals) == calendar.monthrange(int(year), m)[1]
                    and np.isfinite(total)
                    and np.isclose(np.nansum(vals), total, atol=0.001)
                )
                checks.append((station, f"{year}-{m:02d}", np.nansum(vals), total, ok))
    x = pd.DataFrame(records, columns=["station", "date", "element", "value"])
    x = x.pivot(index=["station", "date"], columns="element", values="value").reset_index()
    check = pd.DataFrame(
        checks, columns=["station", "month", "sum_known", "published_total", "matches"]
    )
    save(check, TABLE / "rain_month_check.csv")
    x["month"] = x.date.dt.strftime("%Y-%m")
    x = x.merge(check[["station", "month", "matches"]], how="left", validate="m:1")
    # 월합 일치로 점검한 보조 열만 분리. 해당 월의 합계는 예측 시점에 미공개일 수 있다.
    x["rain_checked"] = x.rain.mask(x.rain.isna() & x.matches, 0)
    return x.drop(columns="month")


def era():
    raw = json.loads((RAW / "era5.json").read_bytes())
    assert raw["utc_offset_seconds"] == 32400
    df = pd.DataFrame(raw["daily"]).rename(
        columns={
            "time": "date",
            "temperature_2m_mean": "era_temp",
            "precipitation_sum": "era_rain",
            "shortwave_radiation_sum": "era_solar",
            "wind_speed_10m_max": "era_wind",
        }
    )
    df.date = pd.to_datetime(df.date)
    return df


def main():
    stages = alerts()
    save(stages, OUT / "alerts_daily.csv")
    raw, first = clean_samples(read_bulletins())
    d = dam()
    w = weather()
    e = era()
    for title, df in [("dam_daily", d), ("weather_daily", w), ("era_daily", e)]:
        save(df, MID / f"{title}.csv")
        log("%s %s ~ %s %s", title, df.date.min(), df.date.max(), df.shape)
    log("공표 행 %s, 일별 지점 %s, 경보 지점일 %s", len(raw), len(first), len(stages))


if __name__ == "__main__":
    main()
