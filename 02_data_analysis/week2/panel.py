"""세 지점의 과거 관측과 두 정답을 분리해 주간 모의 예측용으로 정렬한다."""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
LOCAL = DATA / "external/week2"
OUT = HERE / "results"
KEY = ["site_id", "issue_at"]
SITES = ["문의", "추동", "회남"]
DAY = pd.Timedelta(days=1)
START = pd.Timestamp("2017-01-01")
END = pd.Timestamp("2026-01-01")
YEARS = range(2022, 2026)
BASE = ["site_m", "site_c", "site_h", "season_sin", "season_cos"]
LAST = ["log_cells", "cells_age_days"]
WATER = ["water_temp_last", "water_temp_mean2", "water_temp_age_days"]
WEATHER = ["air_temp_7d", "wind_7d", "sunshine_7d"]
HYDRO = ["inflow_7d", "outflow_7d", "storage_pct_7d", "level_change", "dam_rain_7d"]
EXTERNAL = WEATHER + HYDRO
MODELS = {"XGB": "xgb", "LGB": "lgb"}
FEATURES = {
    "last": LAST,
    "water": LAST + WATER,
    "weather": LAST + WEATHER,
    "hydro": LAST + HYDRO,
    "both": LAST + EXTERNAL,
    "both_water": LAST + EXTERNAL + WATER,
    "weighted": LAST + WATER,
}
FOCUS = ["hold", "season", "recent", "XGB_water", "LGB_water", "XGB_weighted", "LGB_weighted"]


def save(frame, name, private=False):
    folder = LOCAL if private else OUT
    folder.mkdir(parents=True, exist_ok=True)
    frame.to_csv(folder / (name + ".csv"), index=False, encoding="utf-8-sig", float_format="%.10g")


def validate_daily(w):
    """보조 비교에만 쓰는 기상·댐 7일 집계를 관측일에서 독립 재구성한다."""
    weather = pd.read_csv(DATA / "interim/weather_daily.csv", parse_dates=["date"])
    dam = pd.read_csv(DATA / "interim/dam_daily.csv", parse_dates=["date"])
    for group, fields in [(weather, WEATHER), (dam, HYDRO)]:
        for station, g in w.groupby("station"):
            z = group[group.station.eq(station)] if "station" in group else group
            z = z[z.date < END].set_index("date")
            dates = g.issue_at.to_numpy()[:, None] - np.arange(8, 1, -1) * np.timedelta64(1, "D")
            for col in fields:
                var = col.removesuffix("_7d") if col != "level_change" else "level"
                x = z[var].reindex(dates.ravel()).to_numpy().reshape(-1, 7)
                value = x.mean(1)
                if col == "level_change":
                    value = x[:, -1] - z[var].reindex(g.issue_at - 9 * DAY).to_numpy()
                if col in ("dam_rain_7d", "sunshine_7d"):
                    value = x.sum(1)
                np.testing.assert_allclose(
                    value, g[col].to_numpy(), rtol=1e-7, atol=1e-6, equal_nan=True
                )


def read():
    def csv(name, dates, cols=None):
        frame = pd.read_csv(DATA / name, parse_dates=["issue_at", *dates], usecols=cols)
        frame = frame[frame.issue_at.ge(START) & (frame.issue_at + 7 * DAY < END)].copy()
        assert not frame.duplicated(KEY).any() and len(frame) == 1407
        return frame

    x = csv(
        "processed/weekly_inputs.csv",
        ["sample_date", "cells_available_at", "water_temp_available_at", "chla_available_at"],
    )
    y = csv(
        "processed/weekly_targets.csv", ["target_date", "target_sample_date", "target_available_at"]
    )
    r = csv(
        "external/annual/weekly_targets_review.csv",
        ["review_date"],
        KEY + ["review_date", "review_band", "strict_d7", "retro_only", "state_asof"],
    )
    ext = csv("processed/weekly_integrated.csv", [], KEY + ["station", *EXTERNAL])
    w = (
        x.merge(y, on=KEY, validate="1:1")
        .merge(r, on=KEY, validate="1:1")
        .merge(ext, on=KEY, validate="1:1")
    )
    assert len(w) == len(x) and w.groupby("issue_at").size().eq(3).all()
    assert w.issue_at.dt.weekday.eq(0).all() and w.target_date.eq(w.issue_at + 7 * DAY).all()
    assert w.groupby("site_id").issue_at.diff().dropna().eq(7 * DAY).all()
    # 2020년 10월 5일 문의의 자정 전환 불확실성을 원래 결측으로 유지한다.
    nxt = w.groupby("site_id").state_asof.shift(-1)
    pd.testing.assert_series_equal(
        nxt[w.issue_at < w.issue_at.max()],
        w.loc[w.issue_at < w.issue_at.max(), "state_t7"],
        check_names=False,
    )
    assert (
        w.loc[w.target_band.notna(), "target_band"]
        .eq(w.loc[w.target_band.notna(), "review_band"])
        .all()
    )
    assert (
        w.loc[w.target_band.notna(), "target_sample_date"]
        .eq(w.loc[w.target_band.notna(), "review_date"])
        .all()
    )
    assert not w.loc[w.target_band.notna(), "retro_only"].any()
    assert w.review_date.dropna().lt(END).all()
    for field in ("cells", "water_temp", "chla"):
        tm = w[field + "_available_at"]
        assert tm.notna().eq(w[field + "_last"].notna()).all()
        assert (tm.isna() | (tm < w.issue_at)).all()
    assert (w.cells_age_days.dropna() > 0).all()
    assert np.allclose((w.issue_at - w.sample_date).dt.days, w.cells_age_days, equal_nan=True)
    for name, site in zip(BASE[:3], SITES, strict=True):
        w[name] = w.site_id.eq(site).astype(int)
    w["log_cells"] = np.log1p(w.cells_last)
    for col in ("target_band", "review_band"):
        w[col + "_prev"] = w.groupby("site_id")[col].shift(1)
    validate_daily(w)
    return w


def split(w, task, year):
    first = pd.Timestamp(year, 1, 1)
    isyear = w.issue_at.dt.year.eq(year)
    if task == "stage":
        known = w.state_asof.notna() & w.state_t7.notna()
        train = w.loc[known & w.target_date.lt(first)]
        test = w.loc[known & isyear]
        y = "state_t7"
    else:
        train = w.loc[
            w.cells_last.notna()
            & w.target_band.notna()
            & (w.issue_at + 9 * DAY < first)
            & w.target_available_at.lt(first)
        ]
        test = w.loc[isyear & w.cells_last.notna() & w.review_band.notna()]
        assert not train.retro_only.any() and train.target_available_at.max() < first
        assert (train.issue_at + 9 * DAY).max() < first and test.review_date.max() < END
        y = "target_band"
    assert train[y].nunique() == 3
    assert train.target_date.max() < first <= test.issue_at.min()
    assert not set(train.issue_at) & set(test.issue_at)
    row = {
        "task": task,
        "year": year,
        "train": len(train),
        "train_weeks": train.issue_at.nunique(),
        "last_train_issue": train.issue_at.max().date(),
        "last_target": (train.target_date if task == "stage" else train.target_sample_date)
        .max()
        .date(),
        "last_release": train.target_available_at.max() if task == "cells" else None,
        "train_2": train[y].eq(2).sum(),
        "train_up": train.state_t7.gt(train.state_asof).sum() if task == "stage" else None,
        "validation": len(test) if task == "stage" else test.target_band.count(),
        "validation_with_review": len(test),
        "calendar": isyear.sum(),
    }
    return train, test, y, row


if __name__ == "__main__":
    panel = read()
    for task in ("stage", "cells"):
        for year in YEARS:
            print(split(panel, task, year)[-1])
