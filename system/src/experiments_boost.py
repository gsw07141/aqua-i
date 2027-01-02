#!/usr/bin/env python3
"""성능을 올려 보는 실험 네 가지를 한 번에 돌린다. 2026년 행은 읽자마자 버린다.

평가는 2017~2025년 안의 확장 창 교차검증이다. 평가 연도 Y(2021~2025)마다 Y 이전 해로만 학습한다.
문턱, 보정, 앙상블 구성처럼 골라야 하는 값은 Y 이전 3개 해를 같은 방식으로 예측한 안쪽 검증에서만 고른다.

  1 순서형 분해     P(관심 이상), P(경계 이상) 이진 분류기 2개. 문턱은 안쪽 검증에서 macro-F1 이 가장 높은 값
  2 변화량 회귀     다음 채수의 log 세포수 변화량을 회귀로 맞히고 지금 값에 더해 단계로 바꾼다
  3 변수 추가·교체  물리 변수(더운 날 수, 무강우 지속일, 일사량 누적, 회남과의 농도 차이)와
                   종 조성·추세 변수(속별 세포수, 마이크로시스티스 비율, 최근 3회 최대, 2회 전 대비 증가, 연속 증가 횟수 등)
  4 앙상블과 보정   XGBoost, LightGBM, CatBoost, 로지스틱 회귀. 평균, 부분집합 선택, 쌓기, Platt·등위 보정
'+결합'은 직전 공개 채수가 경계 이상이면 경계 이상으로 두는 규칙을 더한 것이다.

쓰는 파일: outputs/experiments_boost.csv, experiments_boost_by_year.csv, experiments_boost_onset_misses.csv
실행: python src/experiments_boost.py        (CPU 2코어에서 몇 분)
"""
from __future__ import annotations

import argparse
import itertools
import warnings
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier, XGBRegressor

try:
    from catboost import CatBoostClassifier
except ImportError:                                        # 없으면 CatBoost 만 빼고 돈다
    CatBoostClassifier = None

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
HOLDOUT, CV_YEARS, INNER, SEED = 2026, [2021, 2022, 2023, 2024, 2025], 3, 42
GRID = np.round(np.arange(0.10, 0.91, 0.05), 2)
OFFS = np.round(np.arange(-1.5, 1.51, 0.25), 2)
CUT1, CUT2 = np.log1p(1000), np.log1p(10000)
META = ["site_id", "issue_at", "target_sample_date", "year", "month", "week", "cells_last", "target_stage", "target_stage_name",
        "target_cells", "log_target_cells", "target_chla"]
WX = ["air_temp_7d", "air_temp_change_7d", "rain_7d", "rain_14d", "sunshine_7d", "wind_7d"]
CORE = ["log_cells_last", "cells_age_days", "cells_change_1w", "last_stage", "chla_last", "water_temp_last", "ph_last", "do_last",
        "transparency_last", "turbidity_last", "log_cells_hoenam", "lake_max_log_cells", "season_sin", "season_cos", "site_회남", "site_문의", "site_추동"]
PHYS = ["hot_days_30", "water_hot_weeks", "dry_days", "gsr_7d", "gsr_14d", "hoenam_minus_site", "hoenam_change_1w"]
GEN = ["log_micro", "log_anab", "log_osc", "log_aph", "micro_share", "log_cells_max3", "growth_2", "up_streak", "n_samples_14",
       "chla_change", "days_since_1000", "hoenam_log_micro"]
AUTO = ["dc_chla_7d", "dc_chla_chg", "jg_chla_7d", "jg_chla_chg", "dc_ph_7d", "jg_ph_7d", "dc_do_7d", "dc_tp_7d", "jg_tp_7d", "iw_tp_7d", "iw_turb_7d", "oc_tp_7d"]
RIVER = ["oc_tp", "oc_ss", "oc_chla", "iw_flow", "bc_tp", "bc_flow", "cp_tp"]
STATION = {"추동": "대전", "문의": "청주", "회남": "보은"}


def upstream_features(base: Path, issues: pd.DatetimeIndex, auto_lag: int, river_lag: int) -> pd.DataFrame:
    """발행일마다 상류 자료 요약. 자동측정망은 발행 auto_lag 일 전까지, 하천 지점은 river_lag 일 전까지의 값만 쓴다.
    자동측정망(일 자료): 대청호 S03003, 장계 S03007, 이원 S03011, 옥천천 S03010. 하천: 옥천 3006A10, 이원 3006A05, 보청천3 3007A40, 추풍천 3008A05."""
    out = pd.DataFrame(index=pd.DatetimeIndex(sorted(set(issues))))
    a = pd.read_csv(base / "data/raw/upstream/auto/upstream_auto_2017_2026.csv", dtype=str)
    a["date"] = pd.to_datetime(a["msrDate"], errors="coerce")
    def daily(site, col):
        s = pd.to_numeric(a.loc[a["siteId"] == site, col], errors="coerce"); s.index = a.loc[a["siteId"] == site, "date"]
        s = s[s > -900].groupby(level=0).mean()                               # -999 는 정량한계 미만 표시다
        return s.reindex(pd.date_range("2016-12-01", out.index.max())).astype(float)
    def roll(s, lag):
        r = s.rolling(7, min_periods=3).mean(); r.index = r.index + pd.Timedelta(days=lag)   # lag 일 전까지의 7일 평균
        return r
    spec = {"dc_chla_7d": ("S03003", "m29"), "jg_chla_7d": ("S03007", "m29"), "dc_ph_7d": ("S03003", "m39"), "jg_ph_7d": ("S03007", "m39"),
            "dc_do_7d": ("S03003", "m41"), "dc_tp_7d": ("S03003", "m28"), "jg_tp_7d": ("S03007", "m28"), "iw_tp_7d": ("S03011", "m28"),
            "iw_turb_7d": ("S03011", "m73"), "oc_tp_7d": ("S03010", "m28")}
    for k, (site, col) in spec.items():
        out[k] = roll(daily(site, col), auto_lag).reindex(out.index)
    for k, site in (("dc_chla_chg", "S03003"), ("jg_chla_chg", "S03007")):
        r = roll(daily(site, "m29"), auto_lag)
        out[k] = (r - r.shift(7)).reindex(out.index)
    r = pd.read_csv(base / "data/raw/upstream/river/upstream_river_2017_2026.csv", dtype=str)
    r["date"] = pd.to_datetime(r["wmcymd"], format="%Y.%m.%d", errors="coerce")
    def last(pt, col, name):
        s = r.loc[r["ptNo"] == pt, ["date", col]].assign(v=lambda d: pd.to_numeric(d[col], errors="coerce")).dropna(subset=["date", "v"]).sort_values("date")
        s["avail"] = s["date"] + pd.Timedelta(days=river_lag)
        q = pd.merge_asof(pd.DataFrame({"issue_at": out.index}), s[["avail", "v"]], left_on="issue_at", right_on="avail", direction="backward", allow_exact_matches=False)
        out[name] = q["v"].to_numpy()
    for name, (pt, col) in {"oc_tp": ("3006A10", "itemTp"), "oc_ss": ("3006A10", "itemSs"), "oc_chla": ("3006A10", "itemCloa"), "iw_flow": ("3006A05", "itemAmnt"),
                            "bc_tp": ("3007A40", "itemTp"), "bc_flow": ("3007A40", "itemAmnt"), "cp_tp": ("3008A05", "itemTp")}.items():
        last(pt, col, name)
    return out.rename_axis("issue_at").reset_index()


def sample_features(base: Path) -> pd.DataFrame:
    """채수 하나하나에 대해, 그 채수와 그 앞 채수들만으로 만든 종 조성과 추세 변수."""
    al = pd.read_csv(sorted((base / "data/raw/algae").glob("daecheong_algae_*.csv"))[-1], dtype=str)
    d = pd.DataFrame({"site_id": al["swmnDetailNm"], "last_date": pd.to_datetime(al["chckDe"], format="%Y.%m.%d", errors="coerce")})
    for k, c in {"cells": "iemBgalageCellCo", "micro": "iemBgalageMicrosts", "anab": "iemBgalageAnba", "osc": "iemBgalageOsrtria",
                 "aph": "iemBgalageApzo", "chla": "iemChla"}.items():
        d[k] = pd.to_numeric(al[c], errors="coerce")
    d = d.dropna(subset=["last_date", "cells"]).sort_values(["site_id", "last_date"]).reset_index(drop=True)
    out = []
    for site, g in d.groupby("site_id"):
        g = g.copy(); lc = np.log1p(g["cells"])
        for k in ("micro", "anab", "osc", "aph"):
            g[f"log_{k}"] = np.log1p(g[k])
        g["micro_share"] = (g["micro"] / g["cells"]).where(g["cells"] > 0, 0.0)
        g["log_cells_max3"] = lc.rolling(3, min_periods=1).max()
        g["growth_2"] = lc - lc.shift(2)
        up = (lc.diff() > 0).astype(int)
        g["up_streak"] = up.groupby((up == 0).cumsum()).cumsum()
        days = g["last_date"].values.astype("datetime64[D]").astype(int)
        g["n_samples_14"] = [int(((days > x - 14) & (days <= x)).sum()) for x in days]
        g["chla_change"] = g["chla"].diff()
        first = g[g["cells"] >= 1000].groupby(g["last_date"].dt.year)["last_date"].min()
        f = g["last_date"].dt.year.map(first)
        g["days_since_1000"] = ((g["last_date"] - f).dt.days).where(g["last_date"] >= f, -1).fillna(-1)
        out.append(g)
    return pd.concat(out)[["site_id", "last_date", "log_micro", "log_anab", "log_osc", "log_aph", "micro_share", "log_cells_max3", "growth_2",
                           "up_streak", "n_samples_14", "chla_change", "days_since_1000"]]


def load(base: Path, wq_lag: int | None = None, drop_holdout: bool = True, upstream: tuple | None = None) -> pd.DataFrame:
    """통합 표에 물리 변수와 종·추세 변수를 붙인다. wq_lag 를 주면 수질측정망 변수를 그 날수만큼 늦춰 다시 만든다.
    drop_holdout=False 는 저장한 모델로 새 주를 예측할 때만 쓴다 (평가에 쓰지 않는다)."""
    m = pd.read_csv(base / "data/processed/daecheong_weekly_master.csv", parse_dates=["issue_at"])
    if drop_holdout:
        m = m[m["year"] < HOLDOUT].reset_index(drop=True)  # 남겨 둔 해는 여기서 버린다
        assert m["year"].max() < HOLDOUT
    if wq_lag is not None:
        import build_master as bm
        wq = sorted((base / "data/raw/water_quality").glob("daecheong_water_quality_*.csv"))[-1]
        m = bm.add_water_quality(m.drop(columns=[c for c in bm.WQ_COLS if c in m.columns]), wq, wq_lag)
    w = pd.read_csv(sorted((base / "data/raw/weather").glob("daecheong_asos_*.csv"))[-1], usecols=["station", "tm", "avgTa", "sumRn", "sumGsr"])
    w["date"] = pd.to_datetime(w["tm"])
    gsr = w.pivot(index="date", columns="station", values="sumGsr")
    parts = []
    for stn, g in w.groupby("station"):
        g = g.set_index("date").sort_index().asfreq("D")
        rain = g["sumRn"].fillna(0)
        dry = (rain <= 0).astype(int)
        run = dry.groupby((dry == 0).cumsum()).cumsum()                       # 비가 오지 않은 날이 이어진 날수
        sun = g["sumGsr"] if g["sumGsr"].notna().mean() > 0.5 else gsr["청주"].reindex(g.index)   # 보은은 일사량이 없어 청주 값을 쓴다
        s = pd.DataFrame({"hot_days_30": (g["avgTa"] >= 25).rolling(30, min_periods=20).sum(), "dry_days": run,
                          "gsr_7d": sun.rolling(7, min_periods=5).sum(), "gsr_14d": sun.rolling(14, min_periods=10).sum()})
        s.index = s.index + pd.Timedelta(days=1)                               # 전날까지의 값을 발행일에 맞춘다
        parts.append(s.assign(station=stn).reset_index().rename(columns={"date": "issue_at"}))
    m["station"] = m["site_id"].map(STATION)
    m = m.merge(pd.concat(parts), on=["station", "issue_at"], how="left").drop(columns="station")
    m = m.sort_values(["site_id", "issue_at"]).reset_index(drop=True)
    hot = (m["water_temp_last"] >= 25).astype(int)
    m["water_hot_weeks"] = hot.groupby([m["site_id"], (hot == 0).groupby(m["site_id"]).cumsum()]).cumsum()   # 수온 25°C 이상이 이어진 발행 주 수
    m["hoenam_minus_site"] = m["log_cells_hoenam"] - m["log_cells_last"]
    hc = m[m["site_id"] == "회남"].set_index("issue_at")["cells_change_1w"]
    m["hoenam_change_1w"] = m["issue_at"].map(hc)
    m["last_date"] = m["issue_at"] - pd.to_timedelta(m["cells_age_days"], unit="D")      # 발행일에 공개돼 있던 마지막 채수
    m = m.merge(sample_features(base), on=["site_id", "last_date"], how="left").drop(columns="last_date")
    hm = m[m["site_id"] == "회남"].set_index("issue_at")["log_micro"]
    m["hoenam_log_micro"] = m["issue_at"].map(hm)
    if upstream is not None:                                 # (자동측정망 지연 일수, 하천 지점 지연 일수)
        m = m.merge(upstream_features(base, pd.DatetimeIndex(m["issue_at"]), *upstream), on="issue_at", how="left")
    return m.sort_values(["issue_at", "site_id"]).reset_index(drop=True)


def mf1(y, p):
    f = []
    for c in (0, 1, 2):
        tp = ((y == c) & (p == c)).sum()
        f.append(2 * tp / (2 * tp + ((y != c) & (p == c)).sum() + ((y == c) & (p != c)).sum()) if tp else 0.0)
    return float(np.mean(f))


def f1c(y, p, c):
    tp = ((y == c) & (p == c)).sum()
    return float(2 * tp / (2 * tp + ((y != c) & (p == c)).sum() + ((y == c) & (p != c)).sum())) if tp else 0.0


def clf(name, y):
    pos = max(float(np.mean(y)), 1e-6)
    if name == "xgb":
        return XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                             scale_pos_weight=(1 - pos) / pos, random_state=SEED, n_jobs=2, eval_metric="logloss")
    if name == "lgb":
        return LGBMClassifier(n_estimators=200, max_depth=3, num_leaves=8, learning_rate=0.05, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, class_weight="balanced", random_state=SEED, n_jobs=2, verbose=-1)
    if name == "cat":
        return CatBoostClassifier(iterations=300, depth=4, learning_rate=0.05, auto_class_weights="Balanced", random_seed=SEED, verbose=0, thread_count=2)
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, class_weight="balanced", max_iter=3000))


def reg(name):
    if name == "xgb":
        return XGBRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, random_state=SEED, n_jobs=2)
    if name == "lgb":
        return LGBMRegressor(n_estimators=200, max_depth=3, num_leaves=8, learning_rate=0.05, subsample=0.8, subsample_freq=1,
                             colsample_bytree=0.8, random_state=SEED, n_jobs=2, verbose=-1)
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=10.0))


def folds(m):
    """(평가 연도, 안쪽 검증 [(학습, 검증)], 바깥 학습, 바깥 평가) 를 행 번호로 돌려준다."""
    yr = m["year"].to_numpy()
    for Y in CV_YEARS:
        inner = [(np.where(yr < v)[0], np.where(yr == v)[0]) for v in range(Y - INNER, Y)]
        yield Y, inner, np.where(yr < Y)[0], np.where(yr == Y)[0]


def binary_probs(m, name, feats):
    """모델 하나의 P(>=1), P(>=2). 안쪽 검증 예측과 바깥 예측을 fold 마다 모은다."""
    X, y = m[feats], m["target_stage"].to_numpy()
    def fit(tr, te):
        out = np.zeros((len(te), 2))
        for k in (1, 2):
            t = (y[tr] >= k).astype(int)
            out[:, k - 1] = t.mean() if t.min() == t.max() else clf(name, t).fit(X.iloc[tr], t).predict_proba(X.iloc[te])[:, 1]
        return out
    res = {}
    for Y, inner, tr, te in folds(m):
        iv = np.concatenate([v for _, v in inner])
        res[Y] = {"iv": iv, "ip": np.vstack([fit(a, v) for a, v in inner]), "te": te, "tp": fit(tr, te)}
    return res


def decode(p, t1, t2):
    return np.where(p[:, 1] >= t2, 2, np.where(p[:, 0] >= t1, 1, 0))


def tune(p, y, last=None):
    best, arg = -1.0, (0.5, 0.5)
    for t1, t2 in itertools.product(GRID, GRID):
        d = decode(p, t1, t2)
        if last is not None:
            d = np.where(last == 2, 2, d)
        s = mf1(y, d)
        if s > best:
            best, arg = s, (t1, t2)
    return arg


def run_ordinal(m, res, pred, tag, transform=None):
    """res: fold 별 확률. transform(ip, iy, tp) 이 있으면 안쪽 검증으로 맞춘 보정을 두 확률에 적용한다."""
    y, last = m["target_stage"].to_numpy(), m["last_stage"].to_numpy()
    a, b, c = (np.full(len(m), -1) for _ in range(3))
    for Y, r in res.items():
        ip, tp = r["ip"], r["tp"]
        if transform is not None:
            ip, tp = transform(ip, y[r["iv"]], tp)
        a[r["te"]] = decode(tp, 0.5, 0.5)
        b[r["te"]] = decode(tp, *tune(ip, y[r["iv"]]))
        c[r["te"]] = np.where(last[r["te"]] == 2, 2, decode(tp, *tune(ip, y[r["iv"]], last[r["iv"]])))
    pred[f"{tag} · 문턱 0.5"], pred[f"{tag} · 문턱 CV"], pred[f"{tag} · 문턱 CV +결합"] = a, b, c


def calibrate(kind):
    def f(ip, iy, tp):
        io, to = np.zeros_like(ip), np.zeros_like(tp)
        for k in (1, 2):
            t = (iy >= k).astype(int)
            if t.min() == t.max():
                io[:, k - 1], to[:, k - 1] = ip[:, k - 1], tp[:, k - 1]
            elif kind == "isotonic":
                g = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(ip[:, k - 1], t)
                io[:, k - 1], to[:, k - 1] = g.predict(ip[:, k - 1]), g.predict(tp[:, k - 1])
            else:
                lg = lambda v: np.log(np.clip(v, 1e-6, 1 - 1e-6) / (1 - np.clip(v, 1e-6, 1 - 1e-6))).reshape(-1, 1)
                g = LogisticRegression(C=1e3, max_iter=2000).fit(lg(ip[:, k - 1]), t)
                io[:, k - 1], to[:, k - 1] = g.predict_proba(lg(ip[:, k - 1]))[:, 1], g.predict_proba(lg(tp[:, k - 1]))[:, 1]
        return io, to
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    ap.add_argument("--seed", type=int, default=SEED, help="모델의 난수 씨앗")
    ap.add_argument("--quick", action="store_true", help="변수 묶음을 '기존 35개'와 '기존 + 물리 7개'만 돌린다 (씨앗을 바꿔 가며 볼 때)")
    ap.add_argument("--upstream", choices=["none", "delayed", "realtime"], default="none",
                    help="상류 자료 변수. delayed: 공개 주기대로 (자동측정망 90일, 하천 60일 전까지). realtime: 자동측정망 전날, 하천 7일 전까지 안다고 가정 (참고용)")
    ap.add_argument("--wq-lag-days", type=int, default=None, help="수질측정망 변수를 채수 뒤 이 날수부터 쓴다 (기본: 통합 표에 든 값 그대로, 7일)")
    a = ap.parse_args()
    globals()["SEED"] = a.seed
    sfx = ("" if a.seed == 42 and not a.quick else f"_seed{a.seed}") + ("" if a.wq_lag_days is None else f"_wq{a.wq_lag_days}") + ("" if a.upstream == "none" else f"_up{a.upstream}")
    base = Path(a.base); out = base / "outputs"
    up = {"none": None, "delayed": (90, 60), "realtime": (1, 7)}[a.upstream]
    m = load(base, a.wq_lag_days, upstream=up)
    y, last, yr = m["target_stage"].to_numpy(), m["last_stage"].to_numpy(), m["year"].to_numpy()
    BASE = [c for c in m.columns if c not in META + PHYS + GEN + AUTO + RIVER]
    SETS = {"기존 35개": BASE, "기존 + 물리 7개": BASE + PHYS, "기상 6개를 물리 7개로 교체": [c for c in BASE if c not in WX] + PHYS, "채수 17개 + 물리 7개": CORE + PHYS,
            "기존 + 종·추세 12개": BASE + GEN, "기존 + 물리 + 종·추세": BASE + PHYS + GEN}
    if a.quick:
        SETS = {k: SETS[k] for k in ("기존 35개", "기존 + 물리 7개")}
    if up is not None:
        SETS = {"기존 35개": BASE, "기존 + 물리 7개": BASE + PHYS, "물리 + 자동측정망 12개": BASE + PHYS + AUTO, "물리 + 상류 하천 7개": BASE + PHYS + RIVER,
                "물리 + 자동측정망 + 상류 하천": BASE + PHYS + AUTO + RIVER}
    ev = np.isin(yr, CV_YEARS)
    pred, exp = {}, {}
    def add(e, names):
        for n in names: exp[n] = e

    # 0 기준
    pred["기준선 (지난 값 유지)"] = last.copy()
    p3 = np.full(len(m), -1)
    for Y, _, tr, te in folds(m):
        cls = np.unique(y[tr]); wt = {c: len(tr) / (len(cls) * (y[tr] == c).sum()) for c in cls}
        g = XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, random_state=SEED, n_jobs=2)
        p3[te] = g.fit(m[BASE].iloc[tr], y[tr], sample_weight=np.array([wt[c] for c in y[tr]])).predict(m[BASE].iloc[te])
    pred["XGBoost 3단계 분류"], pred["XGBoost 3단계 분류 +결합"] = p3, np.where(last == 2, 2, p3)
    add("0 기준", list(pred))

    # 1 순서형 분해, 3 물리 변수
    cache = {}
    for fs, feats in SETS.items():
        for mdl in ("xgb", "lgb"):
            cache[(mdl, fs)] = binary_probs(m, mdl, feats)
            print("fit", mdl, fs, flush=True)
    for mdl, nm in (("xgb", "XGBoost"), ("lgb", "LightGBM")):
        k0 = set(pred); run_ordinal(m, cache[(mdl, "기존 35개")], pred, f"{nm} 순서형"); add("1 순서형 분해", set(pred) - k0)
        for fs in list(SETS)[1:]:
            k0 = set(pred); run_ordinal(m, cache[(mdl, fs)], pred, f"{nm} 순서형 [{fs}]")
            for n in set(pred) - k0:
                if "0.5" in n: pred.pop(n)
                else: exp[n] = "3 변수 추가·교체"

    # 2 변화량 회귀
    cur = m["log_cells_last"].to_numpy(); dlt = m["log_target_cells"].to_numpy() - cur
    for mdl, nm in (("lgb", "LightGBM"), ("xgb", "XGBoost"), ("ridge", "Ridge")):
        a0, a1, a2 = (np.full(len(m), -1) for _ in range(3))
        for Y, inner, tr, te in folds(m):
            fit = lambda q, v: cur[v] + reg(mdl).fit(m[BASE].iloc[q], dlt[q]).predict(m[BASE].iloc[v])
            iv = np.concatenate([v for _, v in inner]); ih = np.concatenate([fit(q, v) for q, v in inner]); th = fit(tr, te)
            stage = lambda h, o1, o2: np.where(h + o2 >= CUT2, 2, np.where(h + o1 >= CUT1, 1, 0))
            best = {False: (-1, 0, 0), True: (-1, 0, 0)}
            for o1, o2 in itertools.product(OFFS, OFFS):
                d = stage(ih, o1, o2)
                for hyb in (False, True):
                    s = mf1(y[iv], np.where(last[iv] == 2, 2, d) if hyb else d)
                    if s > best[hyb][0]: best[hyb] = (s, o1, o2)
            a0[te] = stage(th, 0, 0); a1[te] = stage(th, *best[False][1:]); a2[te] = np.where(last[te] == 2, 2, stage(th, *best[True][1:]))
        pred[f"{nm} 변화량 회귀 · 경계값 그대로"], pred[f"{nm} 변화량 회귀 · 경계값 CV"], pred[f"{nm} 변화량 회귀 · 경계값 CV +결합"] = a0, a1, a2
        add("2 변화량 회귀", [k for k in pred if k.startswith(f"{nm} 변화량")])
        print("fit reg", mdl, flush=True)

    # 4 앙상블과 보정
    members = ["xgb", "lgb", "lr"] + (["cat"] if CatBoostClassifier is not None else [])
    for fs in [k for k in SETS if k != "채수 17개 + 물리 7개" and k != "기상 6개를 물리 7개로 교체"]:
        for mdl in ("lr", "cat"):
            if mdl in members:
                cache[(mdl, fs)] = binary_probs(m, mdl, SETS[fs]); print("fit", mdl, fs, flush=True)
        R = {k: cache[(k, fs)] for k in members}
        label = {"xgb": "XGBoost", "lgb": "LightGBM", "lr": "로지스틱", "cat": "CatBoost"}
        k0 = set(pred)
        for k in ("lr", "cat"):
            if k in members: run_ordinal(m, R[k], pred, f"{label[k]} 순서형 [{fs}]")
        avg = {Y: {"iv": R["xgb"][Y]["iv"], "te": R["xgb"][Y]["te"], "ip": np.mean([R[k][Y]["ip"] for k in members], axis=0),
                   "tp": np.mean([R[k][Y]["tp"] for k in members], axis=0)} for Y in CV_YEARS}
        run_ordinal(m, avg, pred, f"앙상블 평균({len(members)}종) [{fs}]")
        run_ordinal(m, avg, pred, f"앙상블 평균 + 등위 보정 [{fs}]", calibrate("isotonic"))
        run_ordinal(m, avg, pred, f"앙상블 평균 + Platt 보정 [{fs}]", calibrate("platt"))
        subs = [s for r in range(1, len(members) + 1) for s in itertools.combinations(members, r)]
        pick = {}
        for Y in CV_YEARS:                                   # 안쪽 검증 macro-F1 이 가장 높은 부분집합
            iv = R["xgb"][Y]["iv"]; sc = []
            for s in subs:
                ip = np.mean([R[k][Y]["ip"] for k in s], axis=0)
                sc.append(mf1(y[iv], np.where(last[iv] == 2, 2, decode(ip, *tune(ip, y[iv], last[iv])))))
            s = subs[int(np.argmax(sc))]
            pick[Y] = {"iv": iv, "te": R["xgb"][Y]["te"], "ip": np.mean([R[k][Y]["ip"] for k in s], axis=0), "tp": np.mean([R[k][Y]["tp"] for k in s], axis=0)}
            print("  부분집합", fs, Y, s, flush=True)
        run_ordinal(m, pick, pred, f"앙상블 부분집합 선택 [{fs}]")
        stk = {}
        for Y in CV_YEARS:                                   # 쌓기: 안쪽 검증 확률로 로지스틱 회귀
            iv, te = R["xgb"][Y]["iv"], R["xgb"][Y]["te"]
            zi = np.hstack([R[k][Y]["ip"] for k in members]); zt = np.hstack([R[k][Y]["tp"] for k in members])
            ip, tp = np.zeros((len(iv), 2)), np.zeros((len(te), 2))
            for k in (1, 2):
                t = (y[iv] >= k).astype(int); g = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(zi, t)
                ip[:, k - 1], tp[:, k - 1] = g.predict_proba(zi)[:, 1], g.predict_proba(zt)[:, 1]
            stk[Y] = {"iv": iv, "te": te, "ip": ip, "tp": tp}
        run_ordinal(m, stk, pred, f"앙상블 쌓기 [{fs}]")
        add("4 앙상블과 보정", set(pred) - k0)

    # 점수
    onset = ev & (y == 2) & (last < 2)
    rows, byyear = [], []
    for n, p in pred.items():
        yy, pp = y[ev], p[ev]
        hit, fp, miss = int(((yy == 2) & (pp == 2)).sum()), int(((yy != 2) & (pp == 2)).sum()), int(((yy == 2) & (pp != 2)).sum())
        per = [mf1(y[yr == Y], p[yr == Y]) for Y in CV_YEARS]
        rows.append({"실험": exp[n], "방법": n, "macro_F1": round(mf1(yy, pp), 3), "macro_F1_연도평균": round(float(np.mean(per)), 3), "관심_F1": round(f1c(yy, pp, 1), 3),
                     "경계이상_재현율": round(hit / max(hit + miss, 1), 3), "경계이상_적중/오탐/미탐": f"{hit}/{fp}/{miss}",
                     "신규진입_포착": int((onset & (p == 2)).sum()), "신규진입_실제": int(onset.sum()), "정확도": round(float((yy == pp).mean()), 3)})
        byyear += [{"방법": n, "연도": Y, "macro_F1": round(s, 3)} for Y, s in zip(CV_YEARS, per)]
    r = pd.DataFrame(rows).sort_values(["실험", "macro_F1"], ascending=[True, False])
    r.to_csv(out / f"experiments_boost{sfx}.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(byyear).to_csv(out / f"experiments_boost_by_year{sfx}.csv", index=False, encoding="utf-8-sig")
    best = r.iloc[r["macro_F1"].to_numpy().argmax()]["방법"]
    d = m.loc[onset, ["site_id", "issue_at", "year", "month", "cells_last", "cells_age_days", "last_stage", "target_cells"]].copy()
    d["기준선_결합_XGBoost"] = pred["XGBoost 3단계 분류 +결합"][onset]; d["최고_방법"] = pred[best][onset]
    d.to_csv(out / f"experiments_boost_onset_misses{sfx}.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 60)
    print(f"\n평가 {int(ev.sum())}주 (2021~2025), 실제 경계 이상 {int((y[ev] == 2).sum())}주, 신규 진입 {int(onset.sum())}주, 입력 행 {len(m)}")
    print(r.drop(columns=["신규진입_실제"]).to_string(index=False))
    print("\n가장 높은 방법:", best)


if __name__ == "__main__":
    main()
