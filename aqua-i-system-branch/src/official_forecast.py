#!/usr/bin/env python3
"""다음 주 채수 뒤의 공식 단계를 예측한다 (새로 학습하지 않는다).

공식 단계는 official_stage.py 가 채수 자료에 2회 연속 기준을 적용해 다시 만든 것이다.
다음 주 채수의 농도 구간 예측(이미 만들어 둔 것)에 같은 기준을 적용해 다음 주 공식 단계를 낸다.
  단계 유지          지금 공식 단계가 그대로 간다고 본다
  직전 채수 규칙      다음 채수가 직전 공개 채수와 같은 구간일 것으로 보고 기준을 적용한다
                     (직전 공개 채수가 지금 단계보다 높으면 상향으로 본다는 뜻이다)
  XGBoost 결합 규칙   다음 채수 구간을 'XGBoost + 기준선 결합' 예측으로 넣고 기준을 적용한다
  XGBoost 규칙       다음 채수 구간을 XGBoost 예측 그대로 넣는다 (참고)
지금 공식 단계는 발행일에 공개돼 있던 마지막 채수까지 반영한 값이다.
2026년은 농도 구간 평가에서 이미 본 해라서 참고로만 적는다.

쓰는 파일: outputs/official_forecast.csv
실행: python src/official_forecast.py   (official_stage.py, train_all_models.py, evaluate_holdout.py 다음에)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from decision_rules import score  # noqa: E402


def apply_rule(cur, prev, nxt):
    lo, hi = np.minimum(prev, nxt), np.maximum(prev, nxt)
    return np.where(lo > cur, lo, np.where(hi < cur, hi, cur))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    a = ap.parse_args()
    base = Path(a.base); out = base / "outputs"
    m = pd.read_csv(base / "data/processed/daecheong_weekly_master.csv", parse_dates=["issue_at", "target_sample_date"])
    rec = pd.read_csv(base / "data/processed/official_stage_reconstructed.csv", parse_dates=["date"])[["site_id", "date", "official_stage"]]
    m["last_date"] = m["issue_at"] - pd.to_timedelta(m["cells_age_days"], unit="D")
    m = m.merge(rec.rename(columns={"date": "last_date", "official_stage": "cur"}), on=["site_id", "last_date"], how="left")
    m = m.merge(rec.rename(columns={"date": "target_sample_date", "official_stage": "actual"}), on=["site_id", "target_sample_date"], how="left")
    o = pd.read_csv(out / "predictions_oof.csv", parse_dates=["issue_at"])
    o = o[o["pred_stage_기준선"] >= 0][["site_id", "issue_at", "pred_stage_XGBoost"]].rename(columns={"pred_stage_XGBoost": "mdl"})
    parts = [("2022~2025", m.merge(o, on=["site_id", "issue_at"]))]
    hf = out / "holdout_2026_predictions.csv"
    if hf.exists():
        h = pd.read_csv(hf, parse_dates=["issue_at"])[["site_id", "issue_at", "pred_모델"]].rename(columns={"pred_모델": "mdl"})
        parts.append(("2026 (참고)", m.merge(h, on=["site_id", "issue_at"])))
    rows = []
    for name, d in parts:
        d = d.dropna(subset=["cur", "actual"]); cur = d["cur"].to_numpy().astype(int); y = d["actual"].to_numpy().astype(int)
        last = d["last_stage"].to_numpy().astype(int); mdl = d["mdl"].to_numpy().astype(int)
        preds = {"단계 유지": cur, "직전 채수 규칙": apply_rule(cur, last, last),
                 "XGBoost 결합 규칙": apply_rule(cur, last, np.where(last == 2, 2, mdl)), "XGBoost 규칙 (참고)": apply_rule(cur, last, mdl)}
        up = y > cur
        for k, p in preds.items():
            s = score(y, p)
            rows.append({"기간": name, "방법": k, "주": len(y), "정확도": s["정확도"], "macro_F1": s["macro_F1"],
                         "실제 상향": int(up.sum()), "상향 적중": int((up & (p > cur)).sum()), "상향 오탐": int((~up & (p > cur)).sum()),
                         "실제 하향": int((y < cur).sum()), "하향 적중": int(((y < cur) & (p < cur)).sum()), "하향 오탐": int(((y >= cur) & (p < cur)).sum())})
    r = pd.DataFrame(rows); r.to_csv(out / "official_forecast.csv", index=False, encoding="utf-8-sig")
    print(r.to_string(index=False))


if __name__ == "__main__":
    main()
