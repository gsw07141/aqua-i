#!/usr/bin/env python3
"""조류경보제 채수에서 실제로 잰 지오스민 값으로 활성탄 주입률과 비용을 계산한다.

response_guide.py 의 단계별 준비 주입률은 가정이다. 여기서는 측정값이 있는 채수만 모아 같은 조견표(Kim & Choi 2015)와
대전 3개 정수장 2022년 실적(원수량, 활성탄 단가)으로 실제 값 기준 시나리오를 낸다.
지오스민은 경보가 난 시기에만 분석돼 있어 측정값이 적다. 측정 지점은 호수 안 조류경보 지점이고 정수장 유입 원수가 아니다.
단위는 ng/L 로 봤다. 조견표 범위(10~300 ng/L) 밖은 10 미만이면 주입 없음으로 센다.

쓰는 파일: outputs/geosmin_by_stage.csv, outputs/geosmin_chudong_by_year.csv, outputs/geosmin_measurements.csv
실행: python src/geosmin_scenario.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import response_guide as rg  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    ap.add_argument("--root", default=None, help="seungwon/ 이 있는 폴더 (기본: --base)")
    a = ap.parse_args()
    base = Path(a.base); root = Path(a.root or a.base); out = base / "outputs"
    al = pd.read_csv(sorted((base / "data/raw/algae").glob("daecheong_algae_*.csv"))[-1], dtype=str)
    d = pd.DataFrame({"site_id": al["swmnDetailNm"], "date": pd.to_datetime(al["chckDe"], format="%Y.%m.%d"),
                      "cells": pd.to_numeric(al["iemBgalageCellCo"], errors="coerce"), "geosmin": pd.to_numeric(al["iemGeosm"], errors="coerce"),
                      "below_limit": (al["iemGeosm"] == "정량한계미만").astype(int)})
    d["stage"] = pd.cut(d["cells"], [-1, 999.999, 9999.999, np.inf], labels=["미발생", "관심", "경계 이상"])
    g = d[d["geosmin"].notna() | (d["below_limit"] == 1)].copy()            # 분석한 채수: 값이 있거나 정량한계미만으로 적힌 것
    g["dose_mg_per_L"] = [0.0 if pd.isna(v) else rg.dose_from_geosmin(v, root) for v in g["geosmin"]]
    g["week_cost_million_won"] = [rg.carbon_scenario(x, root)["한_주_비용_백만원"] if x else 0.0 for x in g["dose_mg_per_L"]]
    g.to_csv(out / "geosmin_measurements.csv", index=False, encoding="utf-8-sig")

    def summ(x):
        v = x["geosmin"].dropna()
        return {"분석": len(x), "정량한계미만": int(x["below_limit"].sum()), "값_있음": len(v), "10ng_이상": int((v >= 10).sum()),
                "10ng_이상_비율": round(float((v >= 10).sum()) / len(x), 3), "지오스민_최대": float(v.max()) if len(v) else None,
                "주입률_중앙값": float(x["dose_mg_per_L"].median()), "주입률_75%": float(x["dose_mg_per_L"].quantile(0.75)),
                "주입률_90%": float(x["dose_mg_per_L"].quantile(0.9)), "주입률_최대": float(x["dose_mg_per_L"].max()),
                "한주비용_90%_백만원": round(float(x["week_cost_million_won"].quantile(0.9)), 1), "한주비용_최대_백만원": round(float(x["week_cost_million_won"].max()), 1)}
    by_stage = pd.DataFrame([{"단계": s, **summ(x)} for s, x in g.groupby("stage", observed=True)])
    ch = g[g["site_id"] == "추동"]
    by_year = pd.DataFrame([{"연도": int(y), **summ(x)} for y, x in ch.groupby(ch["date"].dt.year)])
    by_stage.to_csv(out / "geosmin_by_stage.csv", index=False, encoding="utf-8-sig")
    by_year.to_csv(out / "geosmin_chudong_by_year.csv", index=False, encoding="utf-8-sig")
    print(f"지오스민을 분석한 채수 {len(g)}건 (값 있음 {int(g['geosmin'].notna().sum())}건, 추동 {len(ch)}건), 전체 채수 {len(d)}건")
    print(by_stage.to_string(index=False)); print(by_year.to_string(index=False))
    print(g.groupby([g["date"].dt.year]).size().to_dict())


if __name__ == "__main__":
    main()
