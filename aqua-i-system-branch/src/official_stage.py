#!/usr/bin/env python3
"""채수 자료에 발령 기준(물환경보전법 시행령 별표 3)을 적용해 공식 단계를 다시 만들고, 실제 발령 보도자료와 맞춰 본다.

규칙: 최근 두 번의 채수가 모두 지금 단계보다 높은 구간이면 그 둘 중 낮은 구간으로 올린다.
      최근 두 번의 채수가 모두 지금 단계보다 낮은 구간이면 그 둘 중 높은 구간으로 내린다.
      구간은 유해남조류 1천 세포/mL 미만 0, 1천~1만 1(관심), 1만 이상 2(경계).
이것은 수치만으로 다시 만든 것이다. 실제 발령은 발령권자가 정하고 발효 시각이 따로 있다.

data/raw/board/alert_notices.csv 는 금강유역환경청 보도자료 게시판에서 '조류경보'로 찾은 대청호 발령·해제 글의 목록이다.
2024년 글은 게시판에 없었다. 해마다 빠진 글이 있을 수 있다.

쓰는 파일: data/processed/official_stage_reconstructed.csv (지점·채수일별 다시 만든 단계)
           outputs/official_stage_check.csv (보도자료 한 건마다 가장 가까운 다시 만든 전환일)
실행: python src/official_stage.py
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SITES = ["회남", "문의", "추동"]


def reconstruct(a: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for site, g in a.groupby("site_id"):
        g = g.sort_values("date"); cur = 0; prev = None
        for d, c in zip(g["date"], g["cat"]):
            new = cur
            if prev is not None:
                if min(prev, c) > cur: new = min(prev, c)
                elif max(prev, c) < cur: new = max(prev, c)
            rows.append({"site_id": site, "date": d, "sample_stage": c, "official_stage": new, "changed": int(new != cur), "from_stage": cur})
            cur, prev = new, c
    return pd.DataFrame(rows)


def parse_notice(n: pd.DataFrame) -> pd.DataFrame:
    out = []
    for r in n.itertuples():
        t = r.title
        m = re.match(r"(\d{6})\s", t)
        day = pd.to_datetime("20" + m.group(1), format="%Y%m%d") if m else pd.to_datetime(r.registered)
        sites = [s for s in SITES if s in t] or SITES
        if "해제" in t: to = 0
        elif "하향" in t: to = 1
        elif "경계" in t: to = 2
        elif "관심" in t: to = 1
        else: to = None
        for s in sites:
            out.append({"notice_date": day, "registered": r.registered, "board_id": r.board_id, "site_id": s, "to_stage": to,
                        "site_named": int(any(x in t for x in SITES)), "title": t})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    a = ap.parse_args()
    base = Path(a.base)
    al = pd.read_csv(sorted((base / "data/raw/algae").glob("daecheong_algae_*.csv"))[-1], dtype=str)
    al = pd.DataFrame({"site_id": al["swmnDetailNm"], "date": pd.to_datetime(al["chckDe"], format="%Y.%m.%d", errors="coerce"),
                       "cells": pd.to_numeric(al["iemBgalageCellCo"], errors="coerce")}).dropna()
    al["cat"] = pd.cut(al["cells"], [-1, 999.999, 9999.999, np.inf], labels=False).astype(int)
    rec = reconstruct(al)
    rec.to_csv(base / "data/processed/official_stage_reconstructed.csv", index=False, encoding="utf-8-sig")
    tr = rec[rec["changed"] == 1]
    no = parse_notice(pd.read_csv(base / "data/raw/board/alert_notices.csv"))
    chk = []
    for r in no.itertuples():
        c = tr[(tr["site_id"] == r.site_id) & (tr["official_stage"] == r.to_stage)]
        gap = (c["date"] - r.notice_date).dt.days if len(c) else pd.Series(dtype=float)
        k = gap.abs().idxmin() if len(gap) else None
        chk.append({"notice_date": r.notice_date.date(), "site_id": r.site_id, "to_stage": r.to_stage, "site_named": r.site_named,
                    "nearest_reconstructed": c.loc[k, "date"].date() if k is not None else None,
                    "days_sample_to_notice": int(-gap.loc[k]) if k is not None else None, "title": r.title})
    chk = pd.DataFrame(chk)
    chk.to_csv(base / "outputs/official_stage_check.csv", index=False, encoding="utf-8-sig")
    named = chk[chk["site_named"] == 1]
    ok = named["days_sample_to_notice"].between(0, 10)
    print(f"다시 만든 전환 {len(tr)}건 (2017~2026), 보도자료 {no['board_id'].nunique()}건 → 지점별 {len(chk)}건, 지점이 제목에 적힌 것 {len(named)}건")
    print(f"그중 채수 0~10일 뒤에 같은 단계로 발령된 것: {int(ok.sum())}건")
    print(named.assign(year=pd.to_datetime(named["notice_date"]).dt.year, ok=ok).groupby("year")["ok"].agg(["size", "sum"]).to_string())
    print("맞은 것의 채수→발령 날수:", named.loc[ok, "days_sample_to_notice"].value_counts().sort_index().to_dict())
    print(named.loc[~ok, ["notice_date", "site_id", "to_stage", "nearest_reconstructed", "days_sample_to_notice"]].to_string(index=False))
    print("해마다 다시 만든 전환 수:", tr.groupby(tr["date"].dt.year).size().to_dict())


if __name__ == "__main__":
    main()
