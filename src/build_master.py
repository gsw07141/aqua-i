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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(HERE.parent), help="beomdo/ 가 있는 저장소 폴더")
    ap.add_argument("--out", default=None, help="data/ 를 쓸 폴더 (기본: --root)")
    a = ap.parse_args()
    root = Path(a.root); out = Path(a.out or a.root) / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    m = build(root)
    m.to_csv(out / "daecheong_weekly_master.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(DICT, columns=["열", "뜻", "단위", "출처", "쓰임"]).to_csv(out / "daecheong_weekly_master_dictionary.csv", index=False, encoding="utf-8-sig")
    print(f"행 {len(m)}, 열 {m.shape[1]}, 기간 {m['issue_at'].min().date()} ~ {m['issue_at'].max().date()}")
    print(m.groupby(["year", "site_id"]).size().unstack().to_string())
    print("정답 단계:", m["target_stage_name"].value_counts().to_dict())
    na = m.isna().sum(); print("결측:", na[na > 0].to_dict())
    print("없는 기간: 2017~2021년과 2026년 (행 단위 자료가 저장소에 없음), 매년 겨울~이른 봄 (채수 정답이 없는 주)")


if __name__ == "__main__":
    main()
