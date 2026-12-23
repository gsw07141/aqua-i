"""주간 자료를 고정해 모형과 표를 재생성하고 결과를 독립적으로 검증한다."""

import hashlib

import draw
import models
import numpy as np
import pandas as pd
import panel
import score
from panel import DATA, KEY, LOCAL, OUT, ROOT
from pathspec import GitIgnoreSpec
from PIL import Image
from sklearn.metrics import confusion_matrix, f1_score


def inputs():
    paths = [DATA / "processed" / f"weekly_{n}.csv" for n in ["integrated", "inputs", "targets"]]
    paths.extend(
        DATA / "interim" / (name + ".csv")
        for name in ("rolling_predictions", "weather_daily", "dam_daily")
    )
    paths.append(DATA / "external/annual/weekly_targets_review.csv")
    return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def check(pred, summary, importance):
    stats = summary.set_index(["task", "model", "event"])
    assert pred.issue_at.min() >= pd.Timestamp("2022-01-01")
    assert (pred.issue_at + pd.Timedelta(days=7)).max() < panel.END
    for (task, name), g in pred.dropna(subset=["truth"]).groupby(["task", "model"]):
        key = (task, name, "high" if task == "cells" else "up")
        line = stats.loc[key]
        assert not g.duplicated(KEY).any()
        truth = g.truth
        guess = g.pred
        if task == "stage":
            y = truth > g.state_asof
            p = guess > g.state_asof
        else:
            cutoff = 1 if task == "up" else 2
            y = truth >= cutoff
            p = guess >= cutoff
        tn, fp, fn, tp = confusion_matrix(y, p, labels=[False, True]).ravel()
        assert (line.TP, line.FP, line.FN, line.TN) == (tp, fp, fn, tn)
        f = np.mean([f1_score(b.truth, b.pred, average="macro") for _, b in g.groupby("site_id")])
        assert np.isclose(f, line.site_macro)
        if task == "up":
            assert (g.loc[g.state_asof.eq(2), "p1"] == 0).all()
    for key, want in {
        ("stage", "hold", "up"): (624, 0, 21, 0),
        ("stage", "XGB_water", "up"): (624, 10, 11, 10),
        ("up", "XGB_water", "up"): (624, 8, 13, 0),
        ("up", "LGB_weighted", "up"): (624, 15, 6, 23),
        ("cells", "hold", "high"): (296, 25, 23, 19),
        ("cells", "XGB_weighted", "high"): (296, 26, 22, 8),
    }.items():
        r = stats.loc[key]
        assert (r.n, r.TP, r.FN, r.FP) == want, (key, r)
    assert stats.loc[("cells", "XGB_weighted", "high"), "entry_hit"] == 4
    assert importance.max_sum_error.max() < 3e-5
    assert importance.query("task=='up' and model=='XGB_water' and span=='all'").n.eq(574).all()
    assert not set(summary).intersection(KEY)
    for file in OUT.glob("*.csv"):
        table = pd.read_csv(file)
        assert not set(table).intersection(
            {"source_record_id", "issue_at", "target_sample_date", "sample_date", "file"}
        )
        assert not np.isinf(table.select_dtypes(include="number")).any().any()
    exclude = GitIgnoreSpec.from_lines((ROOT / ".gitignore").read_text().splitlines())
    for f in LOCAL.iterdir():
        assert exclude.match_file(f.relative_to(ROOT).as_posix())
    for name in ("cells", "stage", "up", "shap"):
        with Image.open(LOCAL / (name + ".png")) as im:
            assert im.width > 3800 and min(im.info["dpi"]) > 299
            im.verify()
        assert (OUT / (name + ".svg")).is_file()
    print("검산 통과. 2026년 미사용, 1주차 기준선 재현, SHAP 합계와 혼동행렬 확인")


def main():
    if not __debug__:
        raise RuntimeError("검증을 위해 Python 최적화 옵션을 끄고 실행하세요.")
    hashes = inputs()
    w = panel.read()
    print("기간과 공개 시각, 일별 기상·댐 집계 검증 완료", flush=True)
    pred, shap = models.run(w)
    summary, importance = score.run(pred, shap)
    draw.run()
    check(pred, summary, importance)
    assert inputs() == hashes
    print("입력 파일 7개 해시 보존. 지점·발행일별 예측값은 data/external/week2에만 저장")


if __name__ == "__main__":
    main()
