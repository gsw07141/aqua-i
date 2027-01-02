#!/usr/bin/env python3
"""주력 모델을 2017~2025년 전체로 학습해 저장하고, 한 주 예측 함수를 제공한다.

주력  쌓기 앙상블: XGBoost·LightGBM·CatBoost·로지스틱 회귀의 순서형 확률을 로지스틱 회귀로 합침 → 문턱
비교  평균 앙상블: 같은 네 모델의 확률 평균 → 등위 보정 → 문턱 → 결합 규칙 (method="average")
입력  기존 35개 + 물리 변수 7개. 수질측정망 변수는 채수 60일 뒤부터 쓴다 (API 설명서의 공개 주기가 약 2개월).
트리 모델은 씨앗을 바꿔 여러 번 학습해 평균한다.
보정, 쌓기, 문턱은 마지막 3개 해(2023~2025)를 각각 그 이전 해로 학습해 예측한 값에서 정한다.
2026년 행은 학습에 쓰지 않는다. 이 스크립트는 2026년 성능을 재지 않는다.

쓰는 파일: models/final_ensemble.pkl, models/final_ensemble_card.json
실행: python src/train_final_ensemble.py
쓰기:  from train_final_ensemble import predict_site_week, predict_one_week
       predict_site_week("추동", "2025-08-04")
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import experiments_boost as eb  # noqa: E402

STAGE = ["미발생", "관심", "경계 이상"]
MEMBERS = ["xgb", "lgb", "cat", "lr"]
_CACHE = {}


def fit_members(X, y, seeds):
    out = {}
    for name in MEMBERS:
        out[name] = []
        for s in (seeds if name != "lr" else seeds[:1]):      # 로지스틱 회귀는 씨앗에 따라 달라지지 않는다
            eb.SEED = s
            pair = []
            for k in (1, 2):
                t = (y >= k).astype(int)
                pair.append(eb.clf(name, t).fit(X, t))
            out[name].append(pair)
    return out


def member_probs(members, X):
    """모델마다 씨앗 평균을 낸 (행, 2) 확률."""
    return {name: np.mean([np.column_stack([p[0].predict_proba(X)[:, 1], p[1].predict_proba(X)[:, 1]]) for p in fits], axis=0)
            for name, fits in members.items()}


def _combine(pack, probs, method):
    if method == "average":
        a = np.mean([probs[k] for k in MEMBERS], axis=0)
        p = np.column_stack([pack["isotonic"][k].predict(a[:, k]) for k in (0, 1)])
    else:
        z = np.hstack([probs[k] for k in MEMBERS])
        p = np.column_stack([pack["stack"][k].predict_proba(z)[:, 1] for k in (0, 1)])
    return p


def predict_frame(X: pd.DataFrame, pack: dict, method: str = "stacking") -> pd.DataFrame:
    """입력 변수와 last_stage 가 든 표를 받아 예측 단계와 단계별 확률을 돌려준다."""
    p = _combine(pack, member_probs(pack["members"], X[pack["features"]]), method)
    t1, t2 = pack["thresholds"][method]
    stage = eb.decode(p, t1, t2)
    if method == "average":                                   # 결합 규칙: 직전 공개 채수가 경계 이상이면 경계 이상
        stage = np.where(X["last_stage"].to_numpy() == 2, 2, stage)
    if method == "stacking":                                  # 쌓기 점수는 보정 전 값이라, 보여 줄 확률은 등위 보정을 거친다
        p = np.column_stack([pack["stack_isotonic"][k].predict(p[:, k]) for k in (0, 1)])
    p2 = np.minimum(p[:, 1], p[:, 0])
    return pd.DataFrame({"예측_단계": [STAGE[i] for i in stage], "예측_단계_번호": stage, "확률_미발생": 1 - p[:, 0], "확률_관심": p[:, 0] - p2,
                         "확률_경계이상": p2, "확률_관심이상": p[:, 0]}, index=X.index).round(4)


def load_pack(base: Path = HERE.parent) -> dict:
    return joblib.load(Path(base) / "models" / "final_ensemble.pkl")


def predict_one_week(features, pack: dict | None = None, method: str = "stacking", base: Path = HERE.parent) -> dict:
    """한 지점 한 주의 입력값(dict 또는 Series)을 받아 예측 단계와 단계별 확률을 돌려준다.
    예측 단계는 보정 전 점수에 문턱을 적용해 정한다. 확률은 등위 보정을 거친 값이라, 확률이 가장 큰 단계와 예측 단계가 다를 수 있다."""
    pack = pack or load_pack(base)
    X = pd.DataFrame([dict(features)])
    for c in pack["features"]:
        if c not in X: X[c] = np.nan
    r = predict_frame(X, pack, method).iloc[0]
    return {"단계": r["예측_단계"], "확률": {"미발생": float(r["확률_미발생"]), "관심": float(r["확률_관심"]), "경계 이상": float(r["확률_경계이상"])},
            "방법": "평균 앙상블 + 등위 보정 + 결합" if method == "average" else "쌓기 앙상블"}


def predict_site_week(site: str, issue_date: str, method: str = "stacking", base: Path = HERE.parent, pack: dict | None = None) -> dict:
    """지점과 발행 월요일을 주면 통합 표에서 그 주의 입력값을 찾아 예측한다."""
    base = Path(base); pack = pack or load_pack(base)
    if base not in _CACHE:
        _CACHE[base] = eb.load(base, pack["wq_lag_days"], drop_holdout=False)
    m = _CACHE[base]
    row = m[(m["site_id"] == site) & (m["issue_at"] == pd.Timestamp(issue_date))]
    if row.empty:
        raise ValueError(f"통합 표에 {site} {issue_date} 행이 없다")
    out = predict_one_week(row.iloc[0], pack, method, base)
    out.update({"지점": site, "발행일": str(pd.Timestamp(issue_date).date()), "직전_공개_세포수": float(row.iloc[0]["cells_last"]),
                "직전_채수_뒤_날수": int(row.iloc[0]["cells_age_days"])})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    ap.add_argument("--seeds", default="1,2,3,4,5")
    ap.add_argument("--wq-lag-days", type=int, default=60)
    a = ap.parse_args()
    base = Path(a.base); seeds = [int(s) for s in a.seeds.split(",")]
    m = eb.load(base, a.wq_lag_days)                          # 2026년 행은 여기서 빠진다
    feats = [c for c in m.columns if c not in eb.META + eb.GEN]
    X, y, last, yr = m[feats], m["target_stage"].to_numpy(), m["last_stage"].to_numpy(), m["year"].to_numpy()
    top = int(yr.max()); val_years = [top - 2, top - 1, top]
    oof = {k: np.zeros((len(m), 2)) for k in MEMBERS}
    for v in val_years:                                       # 보정·쌓기·문턱을 정할 예측: 그 해 이전으로만 학습
        tr, te = yr < v, yr == v
        pr = member_probs(fit_members(X[tr], y[tr], seeds), X[te])
        for k in MEMBERS: oof[k][te] = pr[k]
        print(f"{v}년 예측 (학습 {int(tr.sum())}행)", flush=True)
    iv = np.isin(yr, val_years); yi, li = y[iv], last[iv]
    avg = np.mean([oof[k][iv] for k in MEMBERS], axis=0)
    iso = [IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(avg[:, k], (yi >= k + 1).astype(int)) for k in (0, 1)]
    pa = np.column_stack([iso[k].predict(avg[:, k]) for k in (0, 1)])
    z = np.hstack([oof[k][iv] for k in MEMBERS])
    stk = [LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(z, (yi >= k + 1).astype(int)) for k in (0, 1)]
    ps = np.column_stack([stk[k].predict_proba(z)[:, 1] for k in (0, 1)])
    iso_s = [IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(ps[:, k], (yi >= k + 1).astype(int)) for k in (0, 1)]
    th = {"average": tuple(float(v) for v in eb.tune(pa, yi, li)), "stacking": tuple(float(v) for v in eb.tune(ps, yi))}
    fit_score = {"average": round(eb.mf1(yi, np.where(li == 2, 2, eb.decode(pa, *th["average"]))), 3), "stacking": round(eb.mf1(yi, eb.decode(ps, *th["stacking"])), 3)}
    members = fit_members(X, y, seeds)                        # 최종: 2017~2025년 전체
    pack = {"features": feats, "members": members, "isotonic": iso, "stack": stk, "stack_isotonic": iso_s, "thresholds": th, "seeds": seeds, "wq_lag_days": a.wq_lag_days,
            "stage_names": STAGE, "trained_rows": int(len(m)), "trained_period": [str(m["issue_at"].min().date()), str(m["issue_at"].max().date())],
            "tuned_on_years": val_years}
    (base / "models").mkdir(exist_ok=True)
    joblib.dump(pack, base / "models" / "final_ensemble.pkl", compress=3)
    card = {"main": "쌓기 앙상블(XGBoost, LightGBM, CatBoost, 로지스틱 회귀의 순서형 확률을 로지스틱 회귀로 합침) + 문턱", "comparison": "평균 앙상블 + 등위 보정 + 문턱 + 결합 규칙 (method=\"average\")",
            "features": feats, "n_features": len(feats), "seeds": seeds, "wq_lag_days": a.wq_lag_days, "thresholds": th,
            "trained_rows": pack["trained_rows"], "trained_period": pack["trained_period"], "tuned_on_years": val_years,
            "macro_F1_on_tuning_years": fit_score, "note": "macro_F1_on_tuning_years 는 문턱을 고른 자료에서 잰 값이라 성능 추정치가 아니다. 성능은 outputs/experiments_boost_wq60_summary.csv 를 본다."}
    (base / "models" / "final_ensemble_card.json").write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: models/final_ensemble.pkl (학습 {len(m)}행, 변수 {len(feats)}개, 씨앗 {len(seeds)}개)")
    print("문턱:", th, "| 문턱을 고른 해에서의 macro-F1:", fit_score)


if __name__ == "__main__":
    main()
