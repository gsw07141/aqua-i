"""고정 설정으로 세 지점 통합 모형을 비교한다. 학습 데이터로만 전처리와 가중치를 결정한다."""

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from panel import (
    BASE,
    DATA,
    EXTERNAL,
    FEATURES,
    KEY,
    LAST,
    MODELS,
    WATER,
    YEARS,
    save,
    split,
)
from scipy.special import expit, softmax
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

ROUNDS = 60
SEED = 42


def logit(train, y, test, cols):
    fitted = make_pipeline(
        SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=1, max_iter=2000)
    )
    return fitted.fit(train[cols], y).predict_proba(test[cols])


def tree(kind, train, y, test, cols, binary, weighted, explain):
    check = set(BASE + LAST + WATER + EXTERNAL + ["state_asof"])
    assert set(cols) <= check and len(cols) == len(set(cols))
    a = train[cols].to_numpy(dtype=float)
    b = test[cols].to_numpy(dtype=float)
    weights = compute_sample_weight("balanced", y) if weighted else None
    parts = None
    n = 1 if binary else 3
    if kind == "xgb":
        params = {
            "device": "cpu",
            "tree_method": "hist",
            "max_depth": 3,
            "eta": 0.05,
            "min_child_weight": 2,
            "reg_lambda": 1,
            "subsample": 1,
            "colsample_bytree": 1,
            "nthread": 1,
            "seed": SEED,
            "objective": "binary:logistic" if binary else "multi:softprob",
        }
        if not binary:
            params["num_class"] = 3
        model = xgb.train(
            params, xgb.DMatrix(a, label=y, weight=weights, nthread=1), num_boost_round=ROUNDS
        )
        matrix = xgb.DMatrix(b, nthread=1)
        pred = model.predict(matrix)
        if explain:
            parts = model.predict(matrix, pred_contribs=True)
            margin = model.predict(matrix, output_margin=True)
    else:
        params = {
            "objective": "binary" if binary else "multiclass",
            "device_type": "cpu",
            "num_threads": 1,
            "max_depth": 3,
            "num_leaves": 8,
            "min_data_in_leaf": 10,
            "learning_rate": 0.05,
            "lambda_l2": 1,
            "verbosity": -1,
            "deterministic": True,
            "force_col_wise": True,
            "seed": SEED,
        }
        if not binary:
            params["num_class"] = 3
        model = lgb.train(params, lgb.Dataset(a, label=y, weight=weights), num_boost_round=ROUNDS)
        pred = model.predict(b, num_threads=1)
        if explain:
            parts = model.predict(b, pred_contrib=True, num_threads=1)
            margin = model.predict(b, raw_score=True, num_threads=1)
    if explain:
        parts = parts.reshape(len(b), n, len(cols) + 1)
        np.testing.assert_allclose(parts.sum(-1), margin.reshape(len(b), n), atol=2e-5, rtol=1e-5)
        implied = expit(margin) if binary else softmax(margin, axis=1)
        np.testing.assert_allclose(pred, implied, atol=1e-6)
    return np.column_stack([1 - pred, pred]) if binary else pred, parts


def run(w):
    predictions, contrib, folds = [], [], []
    for task in ("stage", "cells", "up"):
        for year in YEARS:
            tr, v, label, meta = split(w, "stage" if task == "up" else task, year)
            meta["task"] = task
            binary = task == "up"
            iscell = task == "cells"
            if binary:
                # 현재 최상위 단계인 주는 추가 상향 불가. 이 주는 학습에서 제외하고 점수 0을 부여한다.
                tr = tr[tr.state_asof < 2]
                meta.update(train=len(tr), train_weeks=tr.issue_at.nunique(), train_2=None)
                y = tr.state_t7.gt(tr.state_asof).astype(int).to_numpy()
            else:
                y = tr[label].astype(int).to_numpy()
            folds.append(meta)
            base = BASE + ([] if iscell else ["state_asof"])

            def collect(
                model,
                prob,
                inputs,
                parts=None,
                *,
                v=v,
                year=year,
                iscell=iscell,
                task=task,
                binary=binary,
            ):
                assert prob.shape == (len(v), 2 if binary else 3)
                if binary:
                    prob[v.state_asof.eq(2).to_numpy()] = [1.0, 0.0]
                np.testing.assert_allclose(prob.sum(1), 1, atol=1e-6)
                assert np.isfinite(prob).all() and prob.min() >= -1e-6
                tab = v[[*KEY, "state_asof", "cells_age_days", "strict_d7", "retro_only"]].copy()
                tab["task"] = task
                tab["year"] = year
                tab["model"] = model
                tab["truth"] = (
                    v.target_band
                    if iscell
                    else (v.state_t7.gt(v.state_asof).astype(int) if binary else v.state_t7)
                )
                tab["prev"] = v.target_band_prev if iscell else v.state_asof
                tab["review"] = v.review_band if iscell else tab.truth
                tab["prev_review"] = v.review_band_prev if iscell else tab.prev
                tab["pred"] = prob.argmax(1) if not binary else (prob[:, 1] >= 0.5).astype(int)
                tab["p0"] = prob[:, 0]
                tab["p1"] = prob[:, 1]
                tab["p2"] = 0 if binary else prob[:, 2]
                tab["has_external"] = bool(set(inputs) & set(EXTERNAL))
                predictions.append(tab)
                if parts is not None:
                    # 세 구간 분류의 경계 이상 또는 고농도 점수, 이진의 상향 점수에 대한 기여도.
                    values = parts[:, -1, :]
                    t = tab[[*KEY, "year", "task", "model", "truth", "pred", "state_asof"]].copy()
                    t["bias"] = values[:, -1]
                    t["score"] = values.sum(axis=1)
                    for i, feature in enumerate(inputs):
                        t["shap_" + feature] = values[:, i]
                    if binary:
                        t = t[t.state_asof < 2]
                    contrib.append(t)

            h = v.last_band if iscell else v.state_asof
            hold = np.zeros(len(v), int) if binary else h.astype(int).to_numpy()
            collect("hold", np.eye(2 if binary else 3)[hold], [])
            for name, cols in [("season", base), ("recent", base + LAST)]:
                collect(name, logit(tr, y, v, cols), cols)
            for family, kind in MODELS.items():
                for group, add in FEATURES.items():
                    if binary and group not in ("water", "weighted"):
                        continue
                    cols = base + add
                    assert not iscell or "state_asof" not in cols
                    prob, parts = tree(
                        kind, tr, y, v, cols, binary, group == "weighted", group == "water"
                    )
                    collect(family + "_" + group, prob, cols, parts)
                if task == "stage":
                    cols = BASE + LAST + WATER
                    prob, _ = tree(kind, tr, y, v, cols, False, False, False)
                    collect(family + "_no_state", prob, cols)
    pred = pd.concat(predictions, ignore_index=True)
    assert not pred.duplicated(["task", "model", *KEY]).any()
    assert pred.issue_at.dt.year.max() == 2025 and pred.issue_at.max() < pd.Timestamp("2025-12-26")
    prv = (
        pd.read_csv(DATA / "interim/rolling_predictions.csv", parse_dates=["issue_at"])
        .set_index(KEY)
        .sort_index()
    )
    for name, ref in zip(["hold", "season", "recent"], ["B0", "B1", "B2"], strict=True):
        a = (
            pred[pred.task.eq("cells") & pred.model.eq(name) & pred.truth.notna()]
            .set_index(KEY)
            .sort_index()
        )
        assert a.index.equals(prv.index) and len(a) == 296
        np.testing.assert_array_equal(a.pred, prv[ref])
        np.testing.assert_allclose(a.prev, prv.actual_prev, equal_nan=True)
    save(pred, "predictions", private=True)
    shap = pd.concat(contrib, ignore_index=True)
    save(shap, "shap_rows", private=True)
    save(pd.DataFrame(folds), "folds")
    return pred, shap


if __name__ == "__main__":
    from panel import read

    pred, shap = run(read())
    print(pred.shape, shap.shape)
    print(pred.groupby(["task", "model"]).size().groupby(level=0).agg(["count", "min", "max"]))
