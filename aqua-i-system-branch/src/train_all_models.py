#!/usr/bin/env python3
"""2단계. 기준선·XGBoost·LightGBM·LSTM·GRU를 같은 자료, 같은 시간 순서 분할로 비교한다 (FR-20~34).

분할: 평가 연도 Y(2023, 2024, 2025)마다 Y 이전 연도의 행으로만 학습한다. 무작위 분할은 쓰지 않는다.
      2022년은 그보다 앞선 학습 자료가 없어 평가하지 못한다.
과제: 다음 주 단계 분류(미발생/관심/경계 이상), 보조 회귀(log 세포수, 클로로필-a).
불균형: 클래스 빈도의 역수로 가중치를 준다 (FR-25).
딥러닝: 같은 지점의 최근 4개 발행 주 입력을 순서대로 넣는다. 앞 주가 없으면 가장 이른 주를 반복한다.
        분류와 회귀 두 개를 한 신경망이 함께 낸다. 씨앗 5개의 평균을 쓴다.

쓰는 파일
  outputs/model_comparison.csv            분류 성능 (2023~2025 합계)
  outputs/model_comparison_by_year.csv    연도별
  outputs/regression_comparison.csv       보조 회귀 RMSE·MAE
  outputs/confusion_matrices.csv          모델별 혼동행렬
  outputs/predictions_oof.csv             행 단위 예측
  models/main_model.pkl                   전체 행으로 다시 학습한 주력 트리 모델 묶음 (대시보드용)
  models/xgboost.pkl, models/lightgbm.pkl, models/lstm.pt, models/gru.pt, models/model_card.json

실행:  python src/build_master.py && python src/train_all_models.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from lightgbm import LGBMClassifier, LGBMRegressor
from torch import nn
from xgboost import XGBClassifier, XGBRegressor

HERE = Path(__file__).resolve().parent
STAGE = {0: "미발생", 1: "관심", 2: "경계 이상"}
CANDIDATES = ["log_cells_last", "cells_age_days", "cells_change_1w", "last_stage", "chla_last", "water_temp_last",
              "ph_last", "do_last", "transparency_last", "turbidity_last",
              "log_cells_hoenam", "lake_max_log_cells", "season_sin", "season_cos", "site_회남", "site_문의", "site_추동"]
FEATURES: list[str] = []          # main() 에서 통합 표에 있는 열로 채운다
WQ_FEATURES = ["wq_tp", "wq_tn", "wq_np_ratio", "wq_toc", "wq_chla", "wq_temp_diff", "wq_do_bottom", "wq_age_days"]   # 통합 표에 있으면 추가
WX_FEATURES = ["air_temp_7d", "air_temp_change_7d", "rain_7d", "rain_14d", "sunshine_7d", "wind_7d"]                      # 〃
DAM_FEATURES = ["log_inflow_7d", "log_outflow_7d", "dam_level", "dam_level_change_7d"]                                              # 〃
TARGETS = {"log_cells": "log_target_cells", "chla": "target_chla"}
SEED, SEQ, DL_SEEDS = 42, 4, 5
XGB = dict(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, random_state=SEED, n_jobs=2)
LGB = dict(n_estimators=200, max_depth=3, num_leaves=7, learning_rate=0.05, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
           min_child_samples=5, random_state=SEED, n_jobs=2, verbose=-1)


def class_weights(y):
    n = np.bincount(y, minlength=3).astype(float)
    w = len(y) / (3 * np.maximum(n, 1))
    return w[y], w


# ---------------------------------------------------------------- 트리 모델
def fit_tree(kind, Xtr, tr):
    C, R = (XGBClassifier, XGBRegressor) if kind == "XGBoost" else (LGBMClassifier, LGBMRegressor)
    P = XGB if kind == "XGBoost" else LGB
    sw, _ = class_weights(tr["target_stage"].to_numpy())
    clf = C(**P).fit(Xtr, tr["target_stage"], sample_weight=sw)
    regs = {k: R(**P).fit(Xtr, tr[t]) for k, t in TARGETS.items()}
    return clf, regs


# ---------------------------------------------------------------- 딥러닝
class Net(nn.Module):
    def __init__(self, kind, n_in, hidden=32):
        super().__init__()
        self.rnn = (nn.LSTM if kind == "LSTM" else nn.GRU)(n_in, hidden, batch_first=True)
        self.drop = nn.Dropout(0.2)
        self.cls, self.reg = nn.Linear(hidden, 3), nn.Linear(hidden, 2)

    def forward(self, x):
        h = self.drop(self.rnn(x)[0][:, -1])
        return self.cls(h), self.reg(h)


def sequences(m, Z):
    """행마다 같은 지점의 최근 SEQ개 발행 주(7일 간격으로 이어진 것만) 입력을 쌓는다."""
    out = np.zeros((len(m), SEQ, Z.shape[1]), dtype=np.float32)
    pos = {(s, d): i for i, (s, d) in enumerate(zip(m["site_id"], m["issue_at"]))}
    for i, (s, d) in enumerate(zip(m["site_id"], m["issue_at"])):
        rows = [i]
        for k in range(1, SEQ):
            j = pos.get((s, d - pd.Timedelta(days=7 * k)))
            if j is None:
                break
            rows.append(j)
        rows = rows + [rows[-1]] * (SEQ - len(rows))
        out[i] = Z[rows[::-1]]
    return out


def fit_dl(kind, Xs, tr_idx, y, R, seed, epochs=200):
    torch.manual_seed(seed); np.random.seed(seed)
    net = Net(kind, Xs.shape[2])
    _, w = class_weights(y[tr_idx])
    ce, mse = nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float32)), nn.MSELoss()
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=1e-4)
    xb, yb, rb = torch.tensor(Xs[tr_idx]), torch.tensor(y[tr_idx]), torch.tensor(R[tr_idx], dtype=torch.float32)
    net.train()
    for _ in range(epochs):
        opt.zero_grad()
        lo, rg = net(xb)
        (ce(lo, yb) + 0.5 * mse(rg, rb)).backward()
        opt.step()
    return net.eval()


def predict_dl(nets, Xs, idx):
    with torch.no_grad():
        outs = [n(torch.tensor(Xs[idx])) for n in nets]
    prob = np.mean([torch.softmax(o[0], 1).numpy() for o in outs], axis=0)
    reg = np.mean([o[1].numpy() for o in outs], axis=0)
    return prob, reg


# ---------------------------------------------------------------- 평가
def cls_metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    rec, f1 = {}, []
    for k in (0, 1, 2):
        tp, fp, fn = ((p == k) & (y == k)).sum(), ((p == k) & (y != k)).sum(), ((p != k) & (y == k)).sum()
        rec[k] = tp / (tp + fn) if tp + fn else np.nan
        f1.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0)
    hi_tp, hi_fp, hi_fn = ((p == 2) & (y == 2)).sum(), ((p == 2) & (y != 2)).sum(), ((p != 2) & (y == 2)).sum()
    return {"주": len(y), "정확도": (y == p).mean(), "macro_F1": float(np.mean(f1)),
            "재현율_미발생": rec[0], "재현율_관심": rec[1], "재현율_경계이상": rec[2],
            "경계이상_적중": int(hi_tp), "경계이상_오탐": int(hi_fp), "경계이상_미탐": int(hi_fn),
            "관심이상_재현율": ((p >= 1) & (y >= 1)).sum() / max((y >= 1).sum(), 1)}


def reg_metrics(y, p):
    e = np.asarray(p) - np.asarray(y)
    return {"RMSE": float(np.sqrt(np.mean(e ** 2))), "MAE": float(np.mean(np.abs(e)))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent), help="data/, models/, outputs/ 가 있는 폴더")
    ap.add_argument("--no-wq", action="store_true", help="수질측정망 변수를 빼고 학습 (비교용)")
    ap.add_argument("--no-wx", action="store_true", help="기상 변수를 빼고 학습 (비교용)")
    ap.add_argument("--no-dam", action="store_true", help="댐 수문 변수를 빼고 학습 (비교용)")
    ap.add_argument("--eval-start", type=int, default=2022, help="이 해부터 평가한다 (그 전 해는 학습에만 쓴다)")
    ap.add_argument("--holdout-year", type=int, default=2026, help="이 해 이후 발행분은 학습과 평가에서 뺀다 (마지막에 한 번 평가할 몫)")
    a = ap.parse_args()
    base = Path(a.base); out = base / "outputs"; mdl = base / "models"
    out.mkdir(exist_ok=True); mdl.mkdir(exist_ok=True)
    m = pd.read_csv(base / "data" / "processed" / "daecheong_weekly_master.csv", parse_dates=["issue_at", "target_sample_date"])
    m = m.sort_values(["issue_at", "site_id"]).reset_index(drop=True)
    held = int((m["year"] >= a.holdout_year).sum())
    m = m[m["year"] < a.holdout_year].reset_index(drop=True)
    FEATURES[:] = [c for c in CANDIDATES if c in m.columns] + ([] if a.no_wq else [c for c in WQ_FEATURES if c in m.columns]) + ([] if a.no_wx else [c for c in WX_FEATURES if c in m.columns]) + ([] if a.no_dam else [c for c in DAM_FEATURES if c in m.columns])
    print(f"입력 변수 {len(FEATURES)}개, 행 {len(m)} ({a.holdout_year}년 이후 {held}행은 쓰지 않음)")
    y = m["target_stage"].to_numpy()
    years = [Y for Y in sorted(m["year"].unique()) if Y >= a.eval_start and (m["year"] < Y).sum() >= 30]
    names = ["기준선(지난 값 유지)", "XGBoost", "LightGBM", "LSTM", "GRU"]
    pred = {n: np.full(len(m), -1) for n in names}
    prob2 = {n: np.full(len(m), np.nan) for n in names}
    regp = {n: {k: np.full(len(m), np.nan) for k in TARGETS} for n in names}

    for Y in years:
        tr = (m["year"] < Y) & (m["target_sample_date"] < pd.Timestamp(f"{Y}-01-01"))
        te = m["year"] == Y
        tri, tei = np.where(tr)[0], np.where(te)[0]
        med = m.loc[tr, FEATURES].median()
        print(f"{Y}년 평가: 학습 {tr.sum()}행 (단계별 {np.bincount(y[tri], minlength=3).tolist()}), 평가 {te.sum()}행")

        # 기준선: 단계와 세포수는 지난 값, 클로로필-a는 지난 값(없으면 학습 구간 중앙값)
        pred[names[0]][tei] = m.loc[te, "last_stage"]
        regp[names[0]]["log_cells"][tei] = m.loc[te, "log_cells_last"]
        regp[names[0]]["chla"][tei] = m.loc[te, "chla_last"].fillna(m.loc[tr, "target_chla"].median())

        Xtr, Xte = m.loc[tr, FEATURES], m.loc[te, FEATURES]       # 트리는 결측을 그대로 다룬다
        for kind in ("XGBoost", "LightGBM"):
            clf, regs = fit_tree(kind, Xtr, m[tr])
            p = clf.predict_proba(Xte)
            pred[kind][tei], prob2[kind][tei] = p.argmax(1), p[:, 2]
            for k in TARGETS:
                regp[kind][k][tei] = regs[k].predict(Xte)

        F = m[FEATURES].fillna(med)
        mu, sd = F[tr].mean(), F[tr].std().replace(0, 1)
        Xs = sequences(m, ((F - mu) / sd).to_numpy(dtype=np.float32))
        T = m[list(TARGETS.values())]
        tmu, tsd = T[tr].mean(), T[tr].std()
        R = ((T - tmu) / tsd).to_numpy()
        for kind in ("LSTM", "GRU"):
            nets = [fit_dl(kind, Xs, tri, y, R, SEED + s) for s in range(DL_SEEDS)]
            p, r = predict_dl(nets, Xs, tei)
            pred[kind][tei], prob2[kind][tei] = p.argmax(1), p[:, 2]
            for j, k in enumerate(TARGETS):
                regp[kind][k][tei] = r[:, j] * tsd.iloc[j] + tmu.iloc[j]

    ev = m["year"].isin(years).to_numpy()
    rows, byyear, regrows, conf = [], [], [], []
    for n in names:
        rows.append({"모델": n, "평가_연도": f"{years[0]}~{years[-1]}", **cls_metrics(y[ev], pred[n][ev])})
        for Y in years:
            k = (m["year"] == Y).to_numpy()
            byyear.append({"모델": n, "연도": Y, **cls_metrics(y[k], pred[n][k])})
        for k, t in TARGETS.items():
            for scope, mask in [("3개 지점", ev)] + [(s, ev & (m["site_id"] == s).to_numpy()) for s in ["회남", "문의", "추동"]]:
                regrows.append({"정답": {"log_cells": "log(1+세포수)", "chla": "클로로필-a (mg/m³)"}[k], "범위": scope, "모델": n,
                                "주": int(mask.sum()), **reg_metrics(m.loc[mask, t], regp[n][k][mask])})
        cm = pd.crosstab(pd.Series(y[ev], name="실제").map(STAGE), pd.Series(pred[n][ev], name="예측").map(STAGE)).reindex(
            index=list(STAGE.values()), columns=list(STAGE.values()), fill_value=0)
        for act in cm.index:
            conf.append({"모델": n, "실제": act, **{f"예측_{c}": int(cm.loc[act, c]) for c in cm.columns}})
    comp = pd.DataFrame(rows)
    comp.to_csv(out / "model_comparison.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(byyear).to_csv(out / "model_comparison_by_year.csv", index=False, encoding="utf-8-sig")
    reg = pd.DataFrame(regrows)
    reg.to_csv(out / "regression_comparison.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(conf).to_csv(out / "confusion_matrices.csv", index=False, encoding="utf-8-sig")
    oof = m.loc[ev, ["site_id", "issue_at", "year", "target_stage", "target_cells", "target_chla"]].copy()
    for n in names:
        tag = n.split("(")[0]
        oof[f"pred_stage_{tag}"] = pred[n][ev]
        if n != names[0]: oof[f"prob_경계이상_{tag}"] = prob2[n][ev]
        oof[f"pred_log_cells_{tag}"] = regp[n]["log_cells"][ev]; oof[f"pred_chla_{tag}"] = regp[n]["chla"][ev]
    oof.to_csv(out / "predictions_oof.csv", index=False, encoding="utf-8-sig")
    print("\n== model_comparison.csv"); print(comp.round(3).to_string(index=False))
    print("\n== regression_comparison.csv (3개 지점)"); print(reg[reg["범위"] == "3개 지점"].round(3).to_string(index=False))

    # 주력 모델: 두 트리 중 macro-F1이 높은 쪽. 전체 행으로 다시 학습해 저장한다 (FR-26).
    tree = comp[comp["모델"].isin(["XGBoost", "LightGBM"])].set_index("모델")["macro_F1"]
    main_kind = tree.idxmax()
    med = m[FEATURES].median()
    packs = {}
    for kind in ("XGBoost", "LightGBM"):
        clf, regs = fit_tree(kind, m[FEATURES], m)
        packs[kind] = {"kind": kind, "classifier": clf, "regressors": regs, "features": FEATURES, "stage_names": STAGE,
                       "trained_rows": len(m), "trained_period": [str(m["issue_at"].min().date()), str(m["issue_at"].max().date())]}
        joblib.dump(packs[kind], mdl / f"{kind.lower()}.pkl")
    joblib.dump(packs[main_kind], mdl / "main_model.pkl")
    F = m[FEATURES].fillna(med); mu, sd = F.mean(), F.std().replace(0, 1)
    Xs = sequences(m, ((F - mu) / sd).to_numpy(dtype=np.float32)); T = m[list(TARGETS.values())]
    R = ((T - T.mean()) / T.std()).to_numpy()
    for kind in ("LSTM", "GRU"):
        net = fit_dl(kind, Xs, np.arange(len(m)), y, R, SEED)
        torch.save({"state_dict": net.state_dict(), "kind": kind, "features": FEATURES, "seq": SEQ, "median": med.to_dict(),
                    "mean": mu.to_dict(), "std": sd.to_dict(), "target_mean": T.mean().to_dict(), "target_std": T.std().to_dict()}, mdl / f"{kind.lower()}.pt")
    card = {"main_model": main_kind, "selected_by": "시간 순서 검증 macro-F1 (평가 연도 전체)", "features": FEATURES, "stage_names": STAGE,
            "label": "다음 주 채수 농도 구간 (별표 3의 세포수 경계값 1천·1만)", "trained_rows": len(m), "eval_years": [int(v) for v in years], "holdout_year_not_used": a.holdout_year,
            "macro_F1": {k: round(float(v), 4) for k, v in comp.set_index("모델")["macro_F1"].items()}, "seed": SEED}
    (mdl / "model_card.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n주력 모델: {main_kind} → models/main_model.pkl")


if __name__ == "__main__":
    main()
