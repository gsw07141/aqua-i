#!/usr/bin/env python3
"""1단계. 저장소 안의 행 단위 자료를 모아 주간 통합 표 한 개를 만든다 (FR-10~14).

읽는 파일 (저장소에서 행 단위로 남아 있는 것은 이 셋뿐이다)
  beomdo/app/data/oof_demo_2022_2025.csv       지점 × 발행 주의 입력 4개와 다음 주 세포수·구간
  beomdo/app/data/oof_reg_chla_2022_2025.csv   다음 주 클로로필-a
  beomdo/app/data/oof_reg_cells_2022_2025.csv  다음 주 log(세포수) (대조용)

쓰는 파일
  data/processed/daecheong_weekly_master.csv
  data/processed/daecheong_weekly_master_dictionary.csv   열 이름, 뜻, 단위, 출처, 쓰임

정답 단계(target_stage)는 다음 주 채수 세포수를 별표 3의 경계값(1천, 1만)으로 나눈 것이다.
공식 발령 이력(2회 연속 조건 적용)은 행 단위 자료가 저장소에 없어 넣지 못했다.

실행:  python src/build_master.py            (aqua-i 폴더에서)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SITES = ["회남", "문의", "추동"]              # 상류 → 하류
STAGE = {0: "미발생", 1: "관심", 2: "경계 이상"}
B = "beomdo/app/data/"


def last_before(g: pd.DataFrame, col: str) -> tuple[pd.Series, pd.Series]:
    """발행일보다 먼저 채수된 가장 최근 값과 그 경과일. 표 안의 과거 목표값만 쓴다."""
    val, age = [], []
    for _, r in g.iterrows():
        past = g[(g["target_sample_date"] < r["issue_at"]) & g[col].notna()]
        if len(past):
            p = past.iloc[-1]
            val.append(p[col]); age.append((r["issue_at"] - p["target_sample_date"]).days)
        else:
            val.append(np.nan); age.append(np.nan)
    return pd.Series(val, index=g.index), pd.Series(age, index=g.index)


def build(root: Path) -> pd.DataFrame:
    x = pd.read_csv(root / (B + "oof_demo_2022_2025.csv"), parse_dates=["issue_at", "target_sample_date"])
    c = pd.read_csv(root / (B + "oof_reg_chla_2022_2025.csv"), parse_dates=["issue_at"])[["site_id", "issue_at", "target_chla"]]
    lc = pd.read_csv(root / (B + "oof_reg_cells_2022_2025.csv"), parse_dates=["issue_at"])[["site_id", "issue_at", "log_target_cells"]]
    keep = ["site_id", "issue_at", "target_sample_date", "year", "cells_last", "cells_age_days", "water_temp_last",
            "air_temp_7d", "B0_Persistence", "target_cells", "target_band"]
    m = x[keep].merge(c, on=["site_id", "issue_at"], how="left", validate="1:1").merge(lc, on=["site_id", "issue_at"], how="left", validate="1:1")
    assert not m.duplicated(["site_id", "issue_at"]).any()
    assert np.allclose(np.log1p(m["target_cells"]), m["log_target_cells"], atol=1e-3), "log(세포수) 대조 실패"
    assert (pd.cut(m["target_cells"], [-1, 999.999, 9999.999, np.inf], labels=False) == m["target_band"]).all(), "구간 경계 대조 실패"
    m = m.rename(columns={"B0_Persistence": "last_stage", "target_band": "target_stage"}).sort_values(["site_id", "issue_at"]).reset_index(drop=True)

    # 파생변수 (FR-13). 모두 발행일에 알 수 있는 값으로만 만든다.
    m["week"] = m["issue_at"].dt.isocalendar().week.astype(int)
    m["month"] = m["issue_at"].dt.month
    ang = 2 * np.pi * m["issue_at"].dt.dayofyear / 365.25
    m["season_sin"], m["season_cos"] = np.sin(ang), np.cos(ang)
    m["log_cells_last"] = np.log1p(m["cells_last"])
    prev = m.groupby("site_id")["log_cells_last"].shift(1)
    gap = m.groupby("site_id")["issue_at"].diff().dt.days
    m["cells_change_1w"] = np.where(gap == 7, m["log_cells_last"] - prev, np.nan)     # 지난주 대비 변화
    parts = [last_before(g, "target_chla") for _, g in m.groupby("site_id")]
    m["chla_last"] = pd.concat([p[0] for p in parts]).sort_index()
    m["chla_age_days"] = pd.concat([p[1] for p in parts]).sort_index()
    wide = m.pivot(index="issue_at", columns="site_id", values="log_cells_last")
    m["log_cells_hoenam"] = m["issue_at"].map(wide["회남"])                            # 상류 회남의 직전 값
    m["lake_max_log_cells"] = m["issue_at"].map(wide.max(axis=1))
    for s in SITES:
        m[f"site_{s}"] = (m["site_id"] == s).astype(int)
    m["target_stage_name"] = m["target_stage"].map(STAGE)
    order = ["site_id", "issue_at", "target_sample_date", "year", "month", "week",
             "cells_last", "log_cells_last", "cells_age_days", "cells_change_1w", "last_stage", "chla_last", "chla_age_days",
             "water_temp_last", "air_temp_7d", "log_cells_hoenam", "lake_max_log_cells", "season_sin", "season_cos",
             "site_회남", "site_문의", "site_추동",
             "target_stage", "target_stage_name", "target_cells", "log_target_cells", "target_chla"]
    return m[order].sort_values(["issue_at", "site_id"]).reset_index(drop=True)


API_COLS = {"iemBgalageCellCo": "cells", "iemChla": "chla", "iemWtrtp": "water_temp", "iemPh": "ph", "iemDoc": "do", "iemTrp": "transparency", "iemTur": "turbidity"}


def build_from_api(algae_csv: Path, obs_lag_days: int = 1, bulletins: Path | None = None, fallback_days: int = 14) -> pd.DataFrame:
    """조류경보제 측정결과(collect_algae.py 가 받은 표)로 지점 × 발행 월요일 표를 만든다.
    정답: 발행일 5~9일 뒤 채수 중 7일 뒤에 가장 가까운 것 (거리가 같으면 앞선 날).
    입력: 발행일 전에 공개된 가장 최근 채수값.
      bulletins 가 있으면 채수일 뒤 처음 올라온 금강유역환경청 조류현황 공지의 게시일을 공개일로 본다.
      그 공지가 fallback_days 일 안에 없으면 (공지가 없는 철) 채수 fallback_days 일 뒤에 알게 된다고 가정한다.
      bulletins 가 없으면 채수 obs_lag_days 일 뒤에 알게 된다고 가정한다."""
    a = pd.read_csv(algae_csv, dtype=str)
    a["site_id"] = a["swmnDetailNm"]
    a["date"] = pd.to_datetime(a["chckDe"], format="%Y.%m.%d", errors="coerce")
    for src, dst in API_COLS.items():
        a[dst] = pd.to_numeric(a[src], errors="coerce")
    a = a.dropna(subset=["date", "cells"]).sort_values(["site_id", "date"])
    D = pd.Timedelta(days=1)
    if bulletins is not None:
        pub = pd.DatetimeIndex(sorted(pd.to_datetime(pd.read_csv(bulletins)["published"]).unique()))
        k = np.searchsorted(pub.values, a["date"].values, side="right")          # 채수일보다 뒤에 올라온 첫 공지
        nxt = pd.Series(pd.NaT, index=a.index, dtype="datetime64[ns]")
        ok = k < len(pub)
        nxt[ok] = pub[k[ok]]
        late = nxt.isna() | ((nxt - a["date"]).dt.days > fallback_days)
        a["avail"] = nxt.where(~late, a["date"] + fallback_days * D)
        a["posted"] = (~late).astype(int)
    else:
        a["avail"] = a["date"] + (obs_lag_days - 1) * D
        a["posted"] = 0
    first = a["date"].min() + obs_lag_days * D
    mondays = pd.date_range(first + pd.Timedelta(days=(7 - first.weekday()) % 7), a["date"].max() - 5 * D, freq="W-MON")
    rows = []
    for site, g in a.groupby("site_id"):
        g = g.reset_index(drop=True)
        for t in mondays:
            cand = g[(g["date"] >= t + 5 * D) & (g["date"] <= t + 9 * D)]
            past = g[g["avail"] < t]
            if cand.empty or past.empty:
                continue
            tg = cand.assign(_d=(cand["date"] - (t + 7 * D)).abs()).sort_values(["_d", "date"]).iloc[0]
            p = past.iloc[-1]
            chg = np.nan
            if len(past) > 1 and (p["date"] - past.iloc[-2]["date"]).days <= 10:
                chg = np.log1p(p["cells"]) - np.log1p(past.iloc[-2]["cells"])
            rows.append({"site_id": site, "issue_at": t, "target_sample_date": tg["date"], "year": t.year,
                         "cells_last": p["cells"], "cells_age_days": (t - p["date"]).days, "cells_change_1w": chg,
                         "chla_last": p["chla"], "water_temp_last": p["water_temp"], "ph_last": p["ph"], "do_last": p["do"],
                         "transparency_last": p["transparency"], "turbidity_last": p["turbidity"],
                         "target_cells": tg["cells"], "target_chla": tg["chla"]})
    m = pd.DataFrame(rows).sort_values(["site_id", "issue_at"]).reset_index(drop=True)
    stage = lambda s: pd.cut(s, [-1, 999.999, 9999.999, np.inf], labels=False).astype(int)
    m["last_stage"], m["target_stage"] = stage(m["cells_last"]), stage(m["target_cells"])
    m["log_cells_last"], m["log_target_cells"] = np.log1p(m["cells_last"]), np.log1p(m["target_cells"])
    m["week"], m["month"] = m["issue_at"].dt.isocalendar().week.astype(int), m["issue_at"].dt.month
    ang = 2 * np.pi * m["issue_at"].dt.dayofyear / 365.25
    m["season_sin"], m["season_cos"] = np.sin(ang), np.cos(ang)
    wide = m.pivot(index="issue_at", columns="site_id", values="log_cells_last")
    m["log_cells_hoenam"] = m["issue_at"].map(wide["회남"])
    m["lake_max_log_cells"] = m["issue_at"].map(wide.max(axis=1))
    for s in SITES:
        m[f"site_{s}"] = (m["site_id"] == s).astype(int)
    m["target_stage_name"] = m["target_stage"].map(STAGE)
    order = ["site_id", "issue_at", "target_sample_date", "year", "month", "week",
             "cells_last", "log_cells_last", "cells_age_days", "cells_change_1w", "last_stage", "chla_last",
             "water_temp_last", "ph_last", "do_last", "transparency_last", "turbidity_last",
             "log_cells_hoenam", "lake_max_log_cells", "season_sin", "season_cos", "site_회남", "site_문의", "site_추동",
             "target_stage", "target_stage_name", "target_cells", "log_target_cells", "target_chla"]
    return m[order].sort_values(["issue_at", "site_id"]).reset_index(drop=True)


A = "data/raw/algae (국립환경과학원 조류경보제 측정결과조회)"
DICT_API = [
    ("site_id", "조류경보 지점", "", A, "키"),
    ("issue_at", "발행 기준 월요일", "날짜", "계산", "키"),
    ("target_sample_date", "정답이 된 채수일 (발행 5~9일 뒤 중 7일 뒤에 가장 가까운 날)", "날짜", A, "정답 날짜"),
    ("year / month / week", "발행일의 연도, 월, ISO 주차", "", "issue_at에서 계산", "분할·입력"),
    ("cells_last", "발행일보다 먼저 채수된 가장 최근 유해남조류 세포수", "세포/mL", A, "입력"),
    ("log_cells_last", "log(1 + cells_last)", "", "계산", "입력"),
    ("cells_age_days", "그 채수 뒤 지난 날수", "일", "계산", "입력"),
    ("cells_change_1w", "그 직전 채수 대비 log 세포수 변화 (두 채수가 10일 이내일 때만)", "", "계산", "입력"),
    ("last_stage", "가장 최근 채수 농도 구간 (0 미발생, 1 관심, 2 경계 이상)", "", "계산", "입력·기준선"),
    ("chla_last", "가장 최근 채수의 클로로필-a", "mg/m³", A, "입력·기준선"),
    ("water_temp_last / ph_last / do_last", "가장 최근 채수의 수온, pH, 용존산소", "°C, -, mg/L", A, "입력"),
    ("transparency_last / turbidity_last", "가장 최근 채수의 투명도, 탁도", "m, NTU", A, "입력"),
    ("log_cells_hoenam", "같은 발행 주 회남의 log_cells_last (상류 상태)", "", "계산", "입력"),
    ("lake_max_log_cells", "같은 발행 주 세 지점 중 가장 큰 log_cells_last", "", "계산", "입력"),
    ("season_sin / season_cos", "연중 위치의 사인·코사인", "", "계산", "입력"),
    ("site_회남 / site_문의 / site_추동", "지점 표시 변수", "0/1", "계산", "입력"),
    ("target_stage", "다음 주 채수 농도 구간 (0 미발생 <1천, 1 관심 1천~1만, 2 경계 이상 ≥1만)", "", "계산", "정답 (분류)"),
    ("target_stage_name", "위 구간의 이름", "", "계산", "표시용"),
    ("target_cells", "다음 주 채수 유해남조류 세포수", "세포/mL", A, "정답 (회귀 원값)"),
    ("log_target_cells", "log(1 + target_cells)", "", "계산", "정답 (회귀)"),
    ("target_chla", "다음 주 채수 클로로필-a", "mg/m³", A, "정답 (회귀)"),
]

WQ_COLS = ["wq_tp", "wq_tn", "wq_np_ratio", "wq_toc", "wq_chla", "wq_temp_diff", "wq_do_bottom", "wq_age_days"]
WQ_SITE = {"3008B30": "회남", "3008B40": "추동", "3008B50": "문의"}


def add_water_quality(m: pd.DataFrame, wq_csv: Path, lag_days: int) -> pd.DataFrame:
    """수질측정망 자료(collect_water_quality.py 가 받은 표)에서 지점별 최근 값을 붙인다.
    발행일보다 lag_days 일 이상 먼저 채수된 것만 쓴다. 실제 공개 시점은 확인하지 못해 가정으로 둔 값이다.
    표층은 가장 얕은 수심, 저층은 가장 깊은 수심의 측정값이다. '정량한계미만'은 빈 값으로 둔다."""
    w = pd.read_csv(wq_csv, dtype=str)
    w["site_id"] = w["ptNo"].map(WQ_SITE)
    w["date"] = pd.to_datetime(w["wmcymd"], format="%Y.%m.%d", errors="coerce")
    for c in ["wmdep", "itemTp", "itemTn", "itemToc", "itemCloa", "itemTemp", "itemDoc"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w = w.dropna(subset=["site_id", "date", "wmdep"]).sort_values(["site_id", "date", "wmdep"])
    top = w.drop_duplicates(["site_id", "date"], keep="first").reset_index(drop=True)     # 가장 얕은 수심의 행
    bot = w.drop_duplicates(["site_id", "date"], keep="last").reset_index(drop=True)      # 가장 깊은 수심의 행
    assert (top["date"].values == bot["date"].values).all()
    # 표층이 저층보다 2°C 넘게 차가운 날은 원자료의 층 기록이 뒤바뀐 것으로 보고 쓰지 않는다 (그 전 채수값이 대신 쓰인다)
    odd = (top["itemTemp"] - bot["itemTemp"]) < -2
    if odd.any():
        print("층 기록이 이상해 뺀 채수:", ", ".join(f"{a} {b.date()}" for a, b in zip(top.loc[odd, "site_id"], top.loc[odd, "date"])))
    top, bot = top[~odd].reset_index(drop=True), bot[~odd].reset_index(drop=True)
    s = top[["site_id", "date"]].copy()
    s["wq_tp"], s["wq_tn"], s["wq_toc"], s["wq_chla"] = top["itemTp"], top["itemTn"], top["itemToc"], top["itemCloa"]
    s["wq_np_ratio"] = top["itemTn"] / top["itemTp"].where(top["itemTp"] > 0)
    two = bot["wmdep"] > top["wmdep"]                                # 수심이 둘 이상 있을 때만 저층 값을 쓴다
    s["wq_temp_diff"] = (top["itemTemp"] - bot["itemTemp"]).where(two)   # 표층 − 저층 수온 (성층 정도)
    s["wq_do_bottom"] = bot["itemDoc"].where(two)
    out = []
    for site, g in m.groupby("site_id"):
        g = g.sort_values("issue_at").copy()
        g["_cut"] = g["issue_at"] - pd.Timedelta(days=lag_days)
        j = pd.merge_asof(g, s[s["site_id"] == site].drop(columns="site_id").sort_values("date"), left_on="_cut", right_on="date", direction="backward")
        j["wq_age_days"] = (j["issue_at"] - j["date"]).dt.days
        out.append(j.drop(columns=["_cut", "date"]))
    return pd.concat(out, ignore_index=True)


DICT_WQ = [
    ("wq_tp / wq_tn", "표층 총인, 총질소 (발행일보다 wq-lag-days 일 이상 먼저 채수된 가장 최근 값)", "mg/L", "data/raw/water_quality (국립환경과학원 수질 DB)", "입력"),
    ("wq_np_ratio", "총질소 ÷ 총인", "", "계산", "입력"),
    ("wq_toc / wq_chla", "표층 총유기탄소, 클로로필-a", "mg/L, mg/m³", "data/raw/water_quality", "입력"),
    ("wq_temp_diff", "표층 수온 − 저층 수온", "°C", "계산", "입력"),
    ("wq_do_bottom", "저층 용존산소", "mg/L", "data/raw/water_quality", "입력"),
    ("wq_age_days", "그 채수 뒤 지난 날수 (추동은 주 1회, 회남·문의는 월 1회 채수)", "일", "계산", "입력"),
]

DICT = [
    ("site_id", "조류경보 지점", "", B + "oof_demo_2022_2025.csv", "키"),
    ("issue_at", "발행 기준 월요일", "날짜", "〃", "키"),
    ("target_sample_date", "정답이 된 채수일 (발행 7~9일 뒤)", "날짜", "〃", "정답 날짜"),
    ("year / month / week", "발행일의 연도, 월, ISO 주차", "", "issue_at에서 계산", "분할·입력"),
    ("cells_last", "발행 전에 공개된 가장 최근 유해남조류 세포수", "세포/mL", B + "oof_demo_2022_2025.csv", "입력"),
    ("log_cells_last", "log(1 + cells_last)", "", "계산", "입력"),
    ("cells_age_days", "그 채수 뒤 지난 날수", "일", B + "oof_demo_2022_2025.csv", "입력"),
    ("cells_change_1w", "지난주 발행 때의 log 세포수 대비 변화 (바로 앞 주가 있을 때만)", "", "계산", "입력"),
    ("last_stage", "가장 최근 채수 농도 구간 (0 미발생, 1 관심, 2 경계 이상)", "", B + "oof_demo_2022_2025.csv (B0_Persistence)", "입력·기준선"),
    ("chla_last", "발행일보다 먼저 채수된 가장 최근 클로로필-a (이 표 안의 과거 목표값에서 만듦)", "mg/m³", "계산", "입력·기준선"),
    ("chla_age_days", "그 채수 뒤 지난 날수", "일", "계산", "입력"),
    ("water_temp_last", "가장 최근 수온", "°C", B + "oof_demo_2022_2025.csv", "입력"),
    ("air_temp_7d", "최근 7일 평균 기온", "°C", "〃", "입력"),
    ("log_cells_hoenam", "같은 발행 주 회남의 log_cells_last (상류 상태)", "", "계산", "입력"),
    ("lake_max_log_cells", "같은 발행 주 세 지점 중 가장 큰 log_cells_last", "", "계산", "입력"),
    ("season_sin / season_cos", "연중 위치의 사인·코사인", "", "계산", "입력"),
    ("site_회남 / site_문의 / site_추동", "지점 표시 변수", "0/1", "계산", "입력"),
    ("target_stage", "다음 주 채수 농도 구간 (0 미발생 <1천, 1 관심 1천~1만, 2 경계 이상 ≥1만)", "", B + "oof_demo_2022_2025.csv (target_band)", "정답 (분류)"),
    ("target_stage_name", "위 구간의 이름", "", "계산", "표시용"),
    ("target_cells", "다음 주 채수 유해남조류 세포수", "세포/mL", B + "oof_demo_2022_2025.csv", "정답 (회귀 원값)"),
    ("log_target_cells", "log(1 + target_cells)", "", B + "oof_reg_cells_2022_2025.csv", "정답 (회귀)"),
    ("target_chla", "다음 주 채수 클로로필-a", "mg/m³", B + "oof_reg_chla_2022_2025.csv", "정답 (회귀)"),
]


WX_STATION = {"추동": "대전", "문의": "청주", "회남": "보은"}      # 지점마다 가까운 ASOS 관측소
WX_COLS = ["air_temp_7d", "air_temp_change_7d", "rain_7d", "rain_14d", "sunshine_7d", "wind_7d"]
DICT_WX = [
    ("air_temp_7d", "발행 전날까지 7일 평균 기온 (추동은 대전, 문의는 청주, 회남은 보은 관측소)", "°C", "data/raw/weather (기상청 ASOS 일자료)", "입력"),
    ("air_temp_change_7d", "그 7일 평균 − 바로 앞 7일 평균", "°C", "계산", "입력"),
    ("rain_7d / rain_14d", "발행 전날까지 7일, 14일 누적 강수량 (강수 없는 날은 0)", "mm", "data/raw/weather", "입력"),
    ("sunshine_7d", "발행 전날까지 7일 평균 일조시간", "시간/일", "data/raw/weather", "입력"),
    ("wind_7d", "발행 전날까지 7일 평균 풍속", "m/s", "data/raw/weather", "입력"),
]


def add_weather(m: pd.DataFrame, wx_csv: Path) -> pd.DataFrame:
    """ASOS 일자료(collect_asos.py 가 받은 표)에서 발행 전날까지의 기온·강수·일조·풍속 요약을 붙인다.
    일자료는 다음 날 공개되므로 발행 당일 값은 쓰지 않는다. 예보는 쓰지 않는다."""
    w = pd.read_csv(wx_csv, usecols=["station", "tm", "avgTa", "sumRn", "sumSsHr", "avgWs"])
    w["date"] = pd.to_datetime(w["tm"])
    parts = []
    for stn, g in w.groupby("station"):
        g = g.set_index("date").sort_index().asfreq("D")
        rain = g["sumRn"].fillna(0)                       # 강수량 빈칸은 비가 오지 않은 날이다
        t7 = g["avgTa"].rolling(7, min_periods=5).mean()
        s = pd.DataFrame({"air_temp_7d": t7, "air_temp_change_7d": t7 - t7.shift(7),
                          "rain_7d": rain.rolling(7).sum(), "rain_14d": rain.rolling(14).sum(),
                          "sunshine_7d": g["sumSsHr"].rolling(7, min_periods=5).mean(),
                          "wind_7d": g["avgWs"].rolling(7, min_periods=5).mean()})
        s.index = s.index + pd.Timedelta(days=1)          # 전날까지의 요약을 발행일에 맞춘다
        s["station"] = stn
        parts.append(s.reset_index().rename(columns={"date": "issue_at"}))
    s = pd.concat(parts)
    m = m.drop(columns=[c for c in WX_COLS if c in m.columns])
    m["station"] = m["site_id"].map(WX_STATION)
    m = m.merge(s, on=["station", "issue_at"], how="left").drop(columns="station")
    return m.round({c: 3 for c in WX_COLS})


DAM_COLS = ["log_inflow_7d", "log_outflow_7d", "dam_level", "dam_level_change_7d"]
DICT_DAM = [
    ("log_inflow_7d / log_outflow_7d", "발행 전날까지 7일 평균 대청댐 유입량, 총방류량에 log(1+x)", "㎥/s의 log", "data/raw/dam (한국수자원공사 수문 운영 정보)", "입력"),
    ("dam_level", "발행 전날 대청댐 수위", "EL.m", "data/raw/dam", "입력"),
    ("dam_level_change_7d", "발행 전날 수위 − 그 7일 전 수위", "m", "계산", "입력"),
]


def add_dam(m: pd.DataFrame, dam_csv: Path) -> pd.DataFrame:
    """대청댐 일별 수문 자료(collect_dam.py 가 받은 표)에서 발행 전날까지의 유입·방류·수위 요약을 붙인다. 세 지점에 같은 값이 들어간다."""
    d = pd.read_csv(dam_csv, dtype=str)
    for c in ["inflowqy", "totdcwtrqy", "lowlevel"]:
        d[c] = pd.to_numeric(d[c].str.replace(",", ""), errors="coerce")
    d = d.assign(date=pd.to_datetime(d["obsryymtde"])).set_index("date").sort_index().asfreq("D")
    s = pd.DataFrame({"log_inflow_7d": np.log1p(d["inflowqy"].clip(lower=0).rolling(7, min_periods=5).mean()),
                      "log_outflow_7d": np.log1p(d["totdcwtrqy"].clip(lower=0).rolling(7, min_periods=5).mean()),
                      "dam_level": d["lowlevel"], "dam_level_change_7d": d["lowlevel"] - d["lowlevel"].shift(7)})
    s.index = s.index + pd.Timedelta(days=1)              # 전날까지의 값을 발행일에 맞춘다
    m = m.drop(columns=[c for c in DAM_COLS if c in m.columns])
    return m.merge(s.reset_index().rename(columns={"date": "issue_at"}), on="issue_at", how="left").round({c: 3 for c in DAM_COLS})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--availability", choices=["board", "lag"], default="board",
                    help="board: 조류현황 공지 게시일 기준 (data/raw/board/bulletins.csv 가 있을 때), lag: 채수 obs-lag-days 일 뒤 가정")
    ap.add_argument("--root", default=str(HERE.parent), help="beomdo/ 가 있는 저장소 폴더")
    ap.add_argument("--out", default=None, help="data/ 를 쓸 폴더 (기본: --root)")
    ap.add_argument("--algae", default=None, help="조류경보제 측정결과 CSV (기본: data/raw/algae/daecheong_algae_*.csv 가 있으면 사용)")
    ap.add_argument("--obs-lag-days", type=int, default=1, help="조류 채수 뒤 며칠 지나야 쓸 수 있다고 볼지 (가정)")
    ap.add_argument("--wq", default=None, help="수질측정망 CSV (기본: data/raw/water_quality/daecheong_water_quality_*.csv 가 있으면 사용)")
    ap.add_argument("--wx", default=None, help="ASOS 일자료 CSV (기본: data/raw/weather/daecheong_asos_*.csv 가 있으면 사용)")
    ap.add_argument("--dam", default=None, help="대청댐 일별 수문 CSV (기본: data/raw/dam/daecheong_dam_*.csv 가 있으면 사용)")
    ap.add_argument("--wq-lag-days", type=int, default=7, help="채수 뒤 며칠 지나야 쓸 수 있다고 볼지 (가정)")
    a = ap.parse_args()
    root = Path(a.root); base = Path(a.out or a.root); out = base / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    alg = sorted((base / "data" / "raw" / "algae").glob("daecheong_algae_*.csv"))
    algae = Path(a.algae) if a.algae else (alg[-1] if alg else None)
    if algae is not None:
        bf = base / "data" / "raw" / "board" / "bulletins.csv"
        use_board = a.availability == "board" and bf.exists()
        m = build_from_api(algae, a.obs_lag_days, bf if use_board else None)
        DICT[:] = DICT_API
        print(f"조류경보제 측정결과로 만듦 ({algae.name}, " + ("공개일: 조류현황 공지 게시일, 공지 없는 철은 채수 14일 뒤 가정)" if use_board else f"채수 {a.obs_lag_days}일 뒤부터 사용 가정)"))
    else:
        m = build(root)
        print("조류 원자료가 없어 beomdo/app/data 의 2022~2025년 표로 만듦")
    found = sorted((base / "data" / "raw" / "water_quality").glob("daecheong_water_quality_*.csv"))
    wq = Path(a.wq) if a.wq else (found[-1] if found else None)
    d = list(DICT)
    if wq is not None:
        tcols = ["target_stage", "target_stage_name", "target_cells", "log_target_cells", "target_chla"]
        m = add_water_quality(m, wq, a.wq_lag_days)
        m = m[[c for c in m.columns if c not in tcols] + tcols].sort_values(["issue_at", "site_id"]).reset_index(drop=True)
        d = d[:-5] + DICT_WQ + d[-5:]
        print(f"수질측정망 변수 {len(WQ_COLS)}개 추가 ({wq.name}, 채수 뒤 {a.wq_lag_days}일부터 사용 가정)")
    else:
        print("수질측정망 CSV가 없어 영양염 변수는 넣지 않았다")
    fw = sorted((base / "data" / "raw" / "weather").glob("daecheong_asos_*.csv"))
    wx = Path(a.wx) if a.wx else (fw[-1] if fw else None)
    if wx is not None:
        tcols = ["target_stage", "target_stage_name", "target_cells", "log_target_cells", "target_chla"]
        m = add_weather(m, wx)
        m = m[[c for c in m.columns if c not in tcols] + tcols].sort_values(["issue_at", "site_id"]).reset_index(drop=True)
        d = [r for r in d if r[0] != "air_temp_7d"]
        d = d[:-5] + DICT_WX + d[-5:]
        print(f"기상 변수 {len(WX_COLS)}개 추가 ({wx.name}, 발행 전날까지의 값)")
    else:
        print("ASOS CSV가 없어 기상 변수는 넣지 않았다")
    fd = sorted((base / "data" / "raw" / "dam").glob("daecheong_dam_*.csv"))
    dam = Path(a.dam) if a.dam else (fd[-1] if fd else None)
    if dam is not None:
        tcols = ["target_stage", "target_stage_name", "target_cells", "log_target_cells", "target_chla"]
        m = add_dam(m, dam)
        m = m[[c for c in m.columns if c not in tcols] + tcols].sort_values(["issue_at", "site_id"]).reset_index(drop=True)
        d = d[:-5] + DICT_DAM + d[-5:]
        print(f"댐 수문 변수 {len(DAM_COLS)}개 추가 ({dam.name}, 발행 전날까지의 값)")
    else:
        print("댐 수문 CSV가 없어 수문 변수는 넣지 않았다")
    m.to_csv(out / "daecheong_weekly_master.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(d, columns=["열", "뜻", "단위", "출처", "쓰임"]).to_csv(out / "daecheong_weekly_master_dictionary.csv", index=False, encoding="utf-8-sig")
    print(f"행 {len(m)}, 열 {m.shape[1]}, 기간 {m['issue_at'].min().date()} ~ {m['issue_at'].max().date()}")
    print(m.groupby(["year", "site_id"]).size().unstack().to_string())
    print("정답 단계:", m["target_stage_name"].value_counts().to_dict())
    na = m.isna().sum(); print("결측:", na[na > 0].to_dict())
    if algae is None:
        print("없는 기간: 2017~2021년과 2026년, 매년 겨울~이른 봄 (채수 정답이 없는 주)")


if __name__ == "__main__":
    main()
