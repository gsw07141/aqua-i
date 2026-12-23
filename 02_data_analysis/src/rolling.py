"""도메인 팀의 연도별 순차 검증 규칙을 이용한 사건 단위 진단."""

import numpy as np
import pandas as pd

from utils import MID, TABLE, save


def run(w, a, fit, seasonal, fresh, macro):
    all_rows = []
    for year in range(2022, 2026):
        t = pd.Timestamp(year, 1, 1)
        train = a[(a.issue_at + pd.Timedelta(days=9) < t) & (a.target_available_at < t)]
        v = a[a.issue_at.dt.year == year].copy()
        v["B0"] = v.last_band
        v["B1"] = fit(train, v, seasonal)
        v["B2"] = fit(train, v, fresh)
        v["train_n"] = len(train)
        all_rows.append(v)
    seq = pd.concat(all_rows)
    prev = w[["site_id", "issue_at", "target_band"]].rename(columns={"target_band": "actual_prev"})
    prev.issue_at = prev.issue_at + pd.Timedelta(days=7)
    seq = seq.merge(prev, how="left", validate="1:1")
    save(
        seq[["site_id", "issue_at", "actual_prev", "target_band", "B0", "B1", "B2"]],
        MID / "rolling_predictions.csv",
    )
    stats = []
    for year, data in [("전체", seq), *seq.groupby(seq.issue_at.dt.year)]:
        for model in ["B0", "B1", "B2"]:
            f1 = [
                macro(s.target_band.to_numpy(), s[model].to_numpy())[0]
                for _, s in data.groupby("site_id")
                if s.target_band.nunique() == 3
            ]
            for threshold in [1, 2]:
                y = data.target_band >= threshold
                p = data[model] >= threshold
                entry = (data.actual_prev < threshold) & y
                stats.append(
                    {
                        "year": year,
                        "train_n": data.train_n.iloc[0] if year != "전체" else np.nan,
                        "model": model,
                        "threshold": 1000 if threshold == 1 else 10000,
                        "n": len(data),
                        "pooled_macro": macro(data.target_band.to_numpy(), data[model].to_numpy())[
                            0
                        ],
                        "site_macro": np.mean(f1) if len(f1) == 3 else np.nan,
                        "TP": sum(p & y),
                        "FN": sum(~p & y),
                        "FP": sum(p & ~y),
                        "TN": sum(~p & ~y),
                        "entry_n": sum(entry),
                        "entry_hit": sum(entry & p),
                        "high_as_low": sum((data.target_band == 2) & (data[model] == 0)),
                    }
                )
    save(pd.DataFrame(stats), TABLE / "rolling_scores.csv")
