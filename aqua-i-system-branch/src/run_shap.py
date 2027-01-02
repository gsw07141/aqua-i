#!/usr/bin/env python3
"""3단계. 주력 트리 모델의 SHAP 분석 (FR-40~42).

models/main_model.pkl (전체 행으로 학습한 주력 모델)과 통합 표를 읽어 TreeSHAP 값을 계산한다.
XGBoost와 LightGBM에 들어 있는 TreeSHAP 계산(pred_contribs)을 쓰므로 shap 패키지가 없어도 돈다.
기여도는 모형이 그 변수를 얼마나 썼는지를 보여 줄 뿐 원인을 뜻하지 않는다.

쓰는 파일 (outputs/shap/)
  shap_importance_overall.csv    변수별 평균 |SHAP| (단계별, 전체)
  shap_importance_by_site.csv    지점별 평균 |SHAP| ('경계 이상' 단계 기준)
  shap_values_high_stage.csv     행 단위 SHAP 값 ('경계 이상' 단계)
  shap_summary.png               전체 변수 중요도
  shap_by_site.png               지점별 핵심 요인
함수 explain_one(site, issue_date) 는 한 건의 예측을 올린 변수와 내린 변수를 돌려준다.

실행:  python src/run_shap.py            (train_all_models.py 다음에)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
SITES = ["회남", "문의", "추동"]
SITE_COLOR = {"회남": "#B4432E", "문의": "#C98A1B", "추동": "#1F6F8B"}
SITE_HATCH = {"회남": "", "문의": "//", "추동": ".."}
LABEL = {"log_cells_last": "직전 세포수 (log)", "cells_age_days": "직전 채수 뒤 날수", "cells_change_1w": "지난주 대비 세포수 변화",
         "last_stage": "직전 채수 구간", "chla_last": "직전 클로로필-a", "water_temp_last": "직전 수온", "air_temp_7d": "7일 평균 기온",
         "log_cells_hoenam": "회남 직전 세포수 (log)", "lake_max_log_cells": "세 지점 최대 세포수 (log)", "season_sin": "계절 (사인)",
         "season_cos": "계절 (코사인)", "site_회남": "지점: 회남", "site_문의": "지점: 문의", "site_추동": "지점: 추동",
         "ph_last": "직전 pH", "do_last": "직전 용존산소", "transparency_last": "직전 투명도", "turbidity_last": "직전 탁도",
         "wq_tp": "총인 (표층)", "wq_tn": "총질소 (표층)", "wq_np_ratio": "질소/인 비", "wq_toc": "총유기탄소 (표층)", "wq_chla": "클로로필-a (수질측정망)",
         "wq_temp_diff": "표층-저층 수온차", "wq_do_bottom": "저층 용존산소", "wq_age_days": "수질측정망 채수 뒤 날수",
         "air_temp_change_7d": "7일 평균 기온 변화", "rain_7d": "7일 누적 강수량", "rain_14d": "14일 누적 강수량",
         "sunshine_7d": "7일 평균 일조시간", "wind_7d": "7일 평균 풍속",
         "log_inflow_7d": "7일 평균 유입량 (log)", "log_outflow_7d": "7일 평균 방류량 (log)", "dam_level": "댐 수위", "dam_level_change_7d": "7일 수위 변화"}


def korean_font() -> bool:
    have = {f.name for f in font_manager.fontManager.ttflist}
    for name in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR", "Noto Sans KR", "Noto Sans CJK JP"]:
        if name in have:
            plt.rcParams["font.family"] = name
            plt.rcParams["axes.unicode_minus"] = False
            return True
    return False


def shap_values(pack, X: pd.DataFrame) -> np.ndarray:
    """(행, 변수, 단계) 배열로 돌려준다."""
    clf, n, f = pack["classifier"], len(X), X.shape[1]
    if pack["kind"] == "XGBoost":
        import xgboost as xgb
        c = clf.get_booster().predict(xgb.DMatrix(X), pred_contribs=True)          # (행, 단계, 변수+1)
        v = np.transpose(c[:, :, :f], (0, 2, 1))
    else:
        c = clf.predict(X, pred_contrib=True).reshape(n, 3, f + 1)                  # LightGBM
        v = np.transpose(c[:, :, :f], (0, 2, 1))
    assert v.shape == (n, f, 3), v.shape
    return v


def explain_one(site: str, issue_date: str, base: Path = HERE.parent, top: int = 5) -> pd.DataFrame:
    """한 지점·한 발행 주의 '경계 이상' 확률을 올린 변수와 내린 변수."""
    pack = joblib.load(base / "models" / "main_model.pkl")
    m = pd.read_csv(base / "data" / "processed" / "daecheong_weekly_master.csv", parse_dates=["issue_at"])
    row = m[(m["site_id"] == site) & (m["issue_at"] == pd.Timestamp(issue_date))]
    if row.empty:
        raise ValueError("그 지점·발행 주가 통합 표에 없다")
    X = row[pack["features"]]
    v = shap_values(pack, X)[0, :, 2]
    out = pd.DataFrame({"변수": [LABEL.get(f, f) for f in pack["features"]], "값": X.iloc[0].to_numpy(), "SHAP": v})
    out["방향"] = np.where(out["SHAP"] > 0, "올림", "내림")
    return out.reindex(out["SHAP"].abs().sort_values(ascending=False).index).head(top).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(HERE.parent))
    a = ap.parse_args()
    base = Path(a.base); out = base / "outputs" / "shap"; out.mkdir(parents=True, exist_ok=True)
    pack = joblib.load(base / "models" / "main_model.pkl")
    m = pd.read_csv(base / "data" / "processed" / "daecheong_weekly_master.csv", parse_dates=["issue_at"])
    m = m[m["issue_at"] <= pd.Timestamp(pack["trained_period"][1])].reset_index(drop=True)      # 학습에 쓴 기간만
    feats = pack["features"]; X = m[feats]
    v = shap_values(pack, X)
    ko = korean_font()
    lab = [LABEL.get(f, f) if ko else f for f in feats]

    overall = pd.DataFrame({"변수": feats, "이름": [LABEL.get(f, f) for f in feats],
                            "미발생": np.abs(v[:, :, 0]).mean(0), "관심": np.abs(v[:, :, 1]).mean(0), "경계 이상": np.abs(v[:, :, 2]).mean(0)})
    overall["전체"] = overall[["미발생", "관심", "경계 이상"]].sum(axis=1)
    overall = overall.sort_values("전체", ascending=False).reset_index(drop=True)
    overall.insert(0, "순위", np.arange(1, len(overall) + 1))
    overall.to_csv(out / "shap_importance_overall.csv", index=False, encoding="utf-8-sig")

    by = pd.DataFrame({"변수": feats, "이름": [LABEL.get(f, f) for f in feats]})
    for s in SITES:
        by[s] = np.abs(v[(m["site_id"] == s).to_numpy(), :, 2]).mean(0)
    by["3개 지점"] = np.abs(v[:, :, 2]).mean(0)
    by = by.sort_values("3개 지점", ascending=False).reset_index(drop=True)
    for s in SITES:
        by[f"{s}_순위"] = by[s].rank(ascending=False).astype(int)
    by.to_csv(out / "shap_importance_by_site.csv", index=False, encoding="utf-8-sig")

    rows = m[["site_id", "issue_at", "target_stage"]].copy()
    for j, f in enumerate(feats):
        rows[f] = v[:, j, 2]
    rows.to_csv(out / "shap_values_high_stage.csv", index=False, encoding="utf-8-sig")

    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    name = dict(zip(feats, lab))
    # 그림 1: 전체 변수 중요도 (단계별로 쌓음)
    o = overall.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.2, max(5.2, 0.3 * len(o) + 1.2)), layout="constrained")
    left = np.zeros(len(o))
    cls = [("미발생", "Below 1k", "#7FA8A0", ""), ("관심", "1k to 10k", "#D9A441", "//"), ("경계 이상", "10k or more", "#B4432E", "xx")]
    for k, en, col, hatch in cls:
        ax.barh([name[f] for f in o["변수"]], o[k], left=left, color=col, hatch=hatch, edgecolor="white", linewidth=0.5, label=k if ko else en)
        left += o[k].to_numpy()
    ax.set_xlabel("평균 |SHAP| (단계별 합)" if ko else "Mean |SHAP| (summed over classes)")
    ax.set_title(f"{pack['kind']}: 예측에 많이 쓰인 변수" if ko else f"{pack['kind']}: features the model used most", loc="left")
    ax.legend(title="단계" if ko else "Class", frameon=False, loc="lower right")
    fig.savefig(out / "shap_summary.png", dpi=200); plt.close(fig)

    # 그림 2: 지점별 핵심 요인 ('경계 이상' 단계, 상위 8개)
    b = by.head(8).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 5.0), layout="constrained")
    h = 0.26; ypos = np.arange(len(b))
    for i, s in enumerate(SITES):
        ax.barh(ypos + (1 - i) * h, b[s], height=h, color=SITE_COLOR[s], hatch=SITE_HATCH[s], edgecolor="white", linewidth=0.5,
                label=s if ko else {"회남": "Hoenam", "문의": "Munui", "추동": "Chudong"}[s])
    ax.set_yticks(ypos, [name[f] for f in b["변수"]])
    ax.set_xlabel("평균 |SHAP| ('경계 이상' 단계)" if ko else "Mean |SHAP| (class: 10k or more)")
    ax.set_title("지점별 핵심 요인" if ko else "Key features by site", loc="left")
    ax.legend(title="지점" if ko else "Site", frameon=False, loc="lower right")
    fig.savefig(out / "shap_by_site.png", dpi=200); plt.close(fig)

    print("== 전체 중요도 상위 8"); print(overall.head(8).round(3).drop(columns="변수").to_string(index=False))
    print("\n== 지점별 ('경계 이상')"); print(by.head(8).round(3).drop(columns="변수").to_string(index=False))
    hi = m[m["target_stage"] == 2].sort_values("issue_at").iloc[-1]
    print(f"\n== 개별 예측 예시: {hi['site_id']} {hi['issue_at'].date()} 발행")
    print(explain_one(hi["site_id"], str(hi["issue_at"].date()), base).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
