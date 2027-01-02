#!/usr/bin/env python3
"""남겨 둔 해(기본 2026년)를 한 번 평가한다.

비교하는 것은 미리 정한 한 쌍이다.
  기준선           직전 공개 채수의 농도 구간을 그대로 낸다
  모델 + 기준선 결합  직전 공개 채수가 경계 이상이면 경계 이상, 아니면 models/main_model.pkl 의 판정
참고로 모델 판정 그대로와 보조 회귀(세포수, 클로로필-a) 오차도 함께 적는다.
main_model.pkl 은 남겨 둔 해 이전 행으로만 학습한 것이다. 이 해의 행은 학습, 모델 선택, 규칙 선택에 쓰지 않았다.

이미 돌린 적이 있으면 (outputs/holdout_YYYY.csv 가 있으면) 멈춘다. 다시 만들려면 --again 을 준다. 결과는 같다.
쓰는 파일: outputs/holdout_YYYY.csv, holdout_YYYY_by_site.csv, holdout_YYYY_onset.csv, holdout_YYYY_regression.csv, holdout_YYYY_predictions.csv
실행: python src/evaluate_holdout.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from decision_rules import score  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    base = Path(a.base); out = base / "outputs"; f = out / f"holdout_{a.year}.csv"
    if f.exists() and not a.again:
        sys.exit(f"{f.name} 이 이미 있다. 남겨 둔 해는 한 번만 본다. 같은 표를 다시 만들려면 --again")
    pack = joblib.load(base / "models" / "main_model.pkl")
    if int(str(pack["trained_period"][1])[:4]) >= a.year:
        sys.exit("저장된 모델이 남겨 둔 해의 행으로 학습돼 있다. 평가하지 않는다.")
    m = pd.read_csv(base / "data" / "processed" / "daecheong_weekly_master.csv")
    h = m[m["year"] >= a.year].reset_index(drop=True)
    y, last = h["target_stage"].to_numpy(), h["last_stage"].to_numpy()
    X = h[pack["features"]]
    mdl = np.asarray(pack["classifier"].predict(X)).astype(int)
    rules = {"기준선 (지난 값 유지)": last, f"{pack['kind']}, 기준선 결합": np.where(last == 2, 2, mdl), f"{pack['kind']} 그대로 (참고)": mdl}
    tot = pd.DataFrame([{"판정": k, **score(y, v)} for k, v in rules.items()])
    site = pd.DataFrame([{"지점": s, "판정": k, **score(y[(h["site_id"] == s).to_numpy()], v[(h["site_id"] == s).to_numpy()])}
                         for s in ["회남", "문의", "추동"] for k, v in rules.items()])
    high, stay = y == 2, last == 2
    onset = pd.DataFrame([{"판정": k, "신규_실제": int((high & ~stay).sum()), "신규_적중": int((high & ~stay & (v == 2)).sum()),
                           "지속_실제": int((high & stay).sum()), "지속_적중": int((high & stay & (v == 2)).sum())} for k, v in rules.items()])
    reg = []
    for nm, col, basecol in [("log(1+세포수)", "log_target_cells", "log_cells_last"), ("클로로필-a (mg/m³)", "target_chla", "chla_last")]:
        key = [k for k in pack["regressors"] if (("chla" in k) == ("chla" in col))][0]
        ok = h[col].notna() & h[basecol].notna()
        for who, p in [("기준선 (지난 값 유지)", h.loc[ok, basecol].to_numpy()), (pack["kind"], np.asarray(pack["regressors"][key].predict(X[ok])))]:
            e = p - h.loc[ok, col].to_numpy()
            reg.append({"정답": nm, "모델": who, "주": int(ok.sum()), "RMSE": round(float(np.sqrt((e ** 2).mean())), 3), "MAE": round(float(np.abs(e).mean()), 3)})
    reg = pd.DataFrame(reg)
    pred = h[["site_id", "issue_at", "cells_age_days", "last_stage", "target_stage", "target_cells"]].assign(pred_모델=mdl, pred_결합=rules[f"{pack['kind']}, 기준선 결합"])
    tot.to_csv(f, index=False, encoding="utf-8-sig")
    site.to_csv(out / f"holdout_{a.year}_by_site.csv", index=False, encoding="utf-8-sig")
    onset.to_csv(out / f"holdout_{a.year}_onset.csv", index=False, encoding="utf-8-sig")
    reg.to_csv(out / f"holdout_{a.year}_regression.csv", index=False, encoding="utf-8-sig")
    pred.to_csv(out / f"holdout_{a.year}_predictions.csv", index=False, encoding="utf-8-sig")
    print(f"{a.year}년 {len(h)}행, 단계별 {np.bincount(y, minlength=3).tolist()}, 모델 학습 기간 {pack['trained_period']}")
    for t in (tot, site, onset, reg):
        print(t.to_string(index=False)); print()
    cm = pd.crosstab(pd.Series(y, name="실제"), pd.Series(rules[f"{pack['kind']}, 기준선 결합"], name="결합 판정")); print(cm.to_string())
    cm = pd.crosstab(pd.Series(y, name="실제"), pd.Series(last, name="기준선")); print(cm.to_string())


if __name__ == "__main__":
    main()
