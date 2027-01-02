#!/usr/bin/env python3
"""학습 모델의 '경계 이상' 판정 방식을 바꿔 본다 (train_all_models.py 다음에 돌린다).

outputs/predictions_oof.csv 의 평가 연도 예측만 쓴다. 모델을 다시 학습하지 않는다.
  확률 최대     모델이 낸 그대로 (확률이 가장 높은 단계)
  문턱 낮춤     경계 이상 확률이 문턱 이상이면 경계 이상. 문턱은 그 해보다 앞선 평가 연도의 예측에서 macro-F1이 가장 높은 값으로 고른다.
                첫 평가 연도는 앞선 예측이 없어 모델 판정을 그대로 쓴다.
  기준선 결합   직전 채수가 경계 이상이면 경계 이상, 아니면 모델 판정
  결합 + 문턱   위 둘을 함께

함께 보는 것
  범위별        직전 공개 채수가 14일 이내인 주와 그보다 오래된 주를 나눠서 잰다.
  신규·지속     실제 경계 이상 주를, 직전 공개 채수가 이미 경계 이상이던 주(지속)와 아니던 주(신규)로 나눠 적중을 센다.
  점검 순서     매주 한 곳 또는 두 곳만 더 볼 수 있을 때, 점수가 높은 지점부터 골라 실제 경계 이상을 몇 건 잡는지 센다.

쓰는 파일: outputs/decision_rules.csv, decision_rules_by_year.csv, decision_rules_by_scope.csv,
           decision_rules_onset.csv, weekly_priority.csv
실행: python src/decision_rules.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score

HERE = Path(__file__).resolve().parent
GRID = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]
BASE = "pred_stage_기준선"


def score(y, p):
    r = recall_score(y, p, labels=[0, 1, 2], average=None, zero_division=0)
    hit = int(((y == 2) & (p == 2)).sum()); fp = int(((y != 2) & (p == 2)).sum()); miss = int(((y == 2) & (p != 2)).sum())
    f2 = 5 * hit / (5 * hit + 4 * miss + fp) if hit else 0.0
    return {"주": len(y), "정확도": round(accuracy_score(y, p), 3), "macro_F1": round(f1_score(y, p, labels=[0, 1, 2], average="macro", zero_division=0), 3),
            "재현율_관심": round(r[1], 3), "재현율_경계이상": round(r[2], 3), "경계이상_적중": hit, "경계이상_오탐": fp, "경계이상_미탐": miss,
            "경계이상_오탐률": round(fp / max(int((y != 2).sum()), 1), 3), "경계이상_F2": round(f2, 3)}


def top_k(o, score, k):
    """매주 점수가 높은 k곳을 골랐을 때 잡는 실제 경계 이상 건수. 점수가 같으면 가장 나쁜 경우와 좋은 경우를 함께 낸다."""
    lo = hi = 0
    for _, g in o.groupby("issue_at"):
        s = g[score].to_numpy(); y = (g["target_stage"] == 2).to_numpy()
        if len(s) <= k:
            lo += int(y.sum()); hi += int(y.sum()); continue
        cut = np.sort(s)[::-1][k - 1]
        sure, tie = s > cut, s == cut
        need = k - int(sure.sum())
        lo += int(y[sure].sum()) + max(0, need - int((tie & ~y).sum()))
        hi += int(y[sure].sum()) + min(need, int((tie & y).sum()))
    return lo, hi


def with_threshold(o, model, start):
    """해마다 앞선 평가 연도에서 고른 문턱을 적용한다. (판정, 연도별 문턱)"""
    pred = o[f"pred_stage_{model}"].to_numpy().copy(); prob = o[f"prob_경계이상_{model}"].to_numpy()
    y = o["target_stage"].to_numpy(); chosen = {}
    for Y in sorted(o["year"].unique()):
        past = (o["year"] < Y).to_numpy()
        if past.sum() == 0:
            chosen[int(Y)] = None
            continue
        f = [f1_score(y[past], np.where(prob[past] >= g, 2, start[past]), labels=[0, 1, 2], average="macro", zero_division=0) for g in GRID]
        g = GRID[int(np.argmax(f))]; chosen[int(Y)] = g
        cur = (o["year"] == Y).to_numpy()
        pred[cur] = np.where(prob[cur] >= g, 2, start[cur])
    return pred, chosen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    a = ap.parse_args()
    out = Path(a.base) / "outputs"
    o = pd.read_csv(out / "predictions_oof.csv")
    o = o[o[BASE] >= 0].reset_index(drop=True)
    m = pd.read_csv(Path(a.base) / "data" / "processed" / "daecheong_weekly_master.csv", usecols=["site_id", "issue_at", "cells_age_days", "log_cells_last", "last_stage"])
    o = o.merge(m, on=["site_id", "issue_at"], how="left")
    y, base = o["target_stage"].to_numpy(), o[BASE].to_numpy()
    rules = {"기준선 (지난 값 유지)": base}
    notes = {"기준선 (지난 값 유지)": ""}
    for mdl in ["XGBoost", "LightGBM"]:
        p = o[f"pred_stage_{mdl}"].to_numpy()
        rules[f"{mdl} · 확률 최대"] = p; notes[f"{mdl} · 확률 최대"] = ""
        rules[f"{mdl} · 문턱 낮춤"], ch = with_threshold(o, mdl, p); notes[f"{mdl} · 문턱 낮춤"] = str(ch)
        hyb = np.where(base == 2, 2, p)
        rules[f"{mdl} · 기준선 결합"] = hyb; notes[f"{mdl} · 기준선 결합"] = ""
        rules[f"{mdl} · 결합 + 문턱"], ch = with_threshold(o, mdl, hyb)
        rules[f"{mdl} · 결합 + 문턱"] = np.where(base == 2, 2, rules[f"{mdl} · 결합 + 문턱"]); notes[f"{mdl} · 결합 + 문턱"] = str(ch)
    tot = pd.DataFrame([{"판정": k, **score(y, v), "연도별_문턱": notes[k]} for k, v in rules.items()])
    by = pd.DataFrame([{"판정": k, "연도": int(Y), **score(y[o["year"] == Y], v[(o["year"] == Y).to_numpy()])}
                       for k, v in rules.items() for Y in sorted(o["year"].unique())])
    tot.to_csv(out / "decision_rules.csv", index=False, encoding="utf-8-sig")
    by.to_csv(out / "decision_rules_by_year.csv", index=False, encoding="utf-8-sig")
    fresh = (o["cells_age_days"] <= 14).to_numpy()
    scope = pd.DataFrame([{"범위": nm, "판정": k, **score(y[mask], v[mask])} for nm, mask in [("직전 공개 채수 14일 이내", fresh), ("14일 넘음", ~fresh)]
                          for k, v in rules.items()])
    scope.to_csv(out / "decision_rules_by_scope.csv", index=False, encoding="utf-8-sig")
    high, stay = y == 2, (o["last_stage"] == 2).to_numpy()
    onset = pd.DataFrame([{"판정": k, "신규_실제": int((high & ~stay).sum()), "신규_적중": int((high & ~stay & (v == 2)).sum()),
                           "지속_실제": int((high & stay).sum()), "지속_적중": int((high & stay & (v == 2)).sum())} for k, v in rules.items()])
    onset.to_csv(out / "decision_rules_onset.csv", index=False, encoding="utf-8-sig")
    pr = []
    for nm, col in [("최근 세포수", "log_cells_last"), ("XGBoost 경계 이상 확률", "prob_경계이상_XGBoost"), ("LightGBM 경계 이상 확률", "prob_경계이상_LightGBM")]:
        for k in (1, 2):
            lo, hi = top_k(o, col, k)
            pr.append({"점검 순서": nm, "주당 점검": k, "평가 주": o["issue_at"].nunique(), "실제 경계 이상": int(high.sum()), "적중_최소": lo, "적중_최대": hi})
    pd.DataFrame(pr).to_csv(out / "weekly_priority.csv", index=False, encoding="utf-8-sig")
    print(tot.drop(columns="연도별_문턱").to_string(index=False))
    print(scope.to_string(index=False)); print(onset.to_string(index=False)); print(pd.DataFrame(pr).to_string(index=False))


if __name__ == "__main__":
    main()
