"""Private, manual, prospective records. No network requests, alerting or cron.
A preview issued early is never eligible for the Monday assessment.
"""

import csv
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from io import StringIO
import numpy as np
import pandas as pd
import joblib
from core import SITES, check, load, sha
from features import columns
from learn import forecast
from paths import SNAPSHOT, SELECT, pin, P

KST = timezone(timedelta(hours=9))
REQUIRED = [
    "site_id",
    "state",
    "state_registered",
    "state_board",
    "sample",
    "published",
    "cells",
    "sample_board",
]
TRUTH = [
    "site_id",
    "state_end",
    "state_checked",
    "state_ref",
    "sample",
    "cells",
    "published",
    "sample_ref",
    "gap_reason",
]


def digest(obj):
    return hashlib.sha256(
        json.dumps(
            obj,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def clock():
    return datetime.now(KST)


def read_rows(data, expected):
    rows = list(csv.DictReader(StringIO(data.decode("utf-8-sig"))))
    check(
        len(rows) == 3 and {x["site_id"] for x in rows} == set(SITES),
        "세 지점 각 한 행",
    )
    check(
        all(list(r) == expected and None not in r.values() for r in rows),
        "미허용 열 또는 필수 값 유실",
    )
    return sorted(rows, key=lambda x: SITES.index(x["site_id"]))


def issue_date(day):
    dt = datetime.fromisoformat(day).replace(tzinfo=KST)
    check(
        day == dt.date().isoformat() and day >= "2027-01-04" and dt.weekday() == 0,
        "새 검증은 2027년 이후 월요일만 가능",
    )
    return dt


def recent(rows, dt, at):
    parts = []
    for x in rows:
        state = int(x["state"])
        check(state in (0, 1, 2) and x["state_board"].isdecimal(), "단계와 공지 번호")
        check(
            x["state_registered"]
            == datetime.fromisoformat(x["state_registered"]).date().isoformat()
            and x["state_registered"] < at.date().isoformat(),
            "등록일 마지막 초",
        )
        row = dict(
            site_id=x["site_id"],
            state_asof=state,
            issue_at=pd.Timestamp(dt.date()),
            fresh=False,
        )
        if x["sample"]:
            date = datetime.strptime(x["sample"], "%Y-%m-%d").date()
            pub = datetime.strptime(x["published"], "%Y-%m-%d").date()
            check(
                date <= pub < at.date()
                and x["cells"].isdecimal()
                and x["sample_board"].isdecimal(),
                "채수일·공개일·세포수·게시물",
            )
            age = (dt.date() - date).days
            row.update(cells_age_days=age, cells_last=int(x["cells"]), fresh=age <= 14)
        else:
            check(
                not any(x[k] for k in ("published", "cells", "sample_board")),
                "일부 열만 있는 채수",
            )
            row.update(cells_age_days=np.nan, cells_last=np.nan)
        parts.append(row)
    return pd.DataFrame(parts)


def outputs(v):
    from features import build

    v = v.copy()
    for field in ["cells", "water_temp", "chla"]:
        for suffix in ["_last", "_age_days", "_gap", "_prev"]:
            if field + suffix not in v:
                v[field + suffix] = np.nan
    f = build(v)
    v = v.sort_values("site_id").reset_index(drop=True)
    check(f.site_id.equals(v.site_id), "지점 매핑")
    scaled = pd.read_csv(StringIO(f.to_csv(index=False, float_format="%.10g")))
    by_site = {}
    for r in v.itertuples():
        by_site[r.site_id] = dict(
            site=r.site_id,
            official_active=bool(r.state_asof > 0),
            deferred=not r.fresh,
            rule_up=bool(r.cells_last >= [1000, 10000, float("inf")][r.state_asof])
            if r.fresh
            else None,
            persistence_high=bool(r.cells_last >= 10000) if r.fresh else None,
        )
    snap = load(SNAPSHOT)
    for task in ["up", "cells"]:
        spec = load(SELECT)["selected"][task]
        rel = f"estimators/{task}_{spec['name']}.joblib"
        file = SNAPSHOT.parent / rel
        check(sha(file) == snap["files"][rel], "고정 파일")
        artifact = joblib.load(file)
        check(
            artifact["columns"] == columns("recent", task) and artifact["spec"] == spec,
            "변수·모델",
        )
        p = forecast(
            artifact["model"], task, scaled[artifact["columns"]].to_numpy(float)
        )
        for j, r in enumerate(v.itertuples()):
            q = by_site[r.site_id]
            if task == "up":
                s = 0.0 if r.state_asof == 2 else float(p[j, 1])
                q.update(
                    rf_score=s if r.fresh else None,
                    rf_signal=bool(s >= spec["threshold"]) if r.fresh else None,
                )
            else:
                q.update(
                    lgb_band=int(p[j].argmax()) if r.fresh else None,
                    lgb_high_score=float(p[j, 2]) if r.fresh else None,
                )
    return [by_site[s] for s in SITES]


def make_record(day, blob, at):
    pin()
    dt = issue_date(day)
    left = dt - at
    check(
        timedelta(0) < left <= timedelta(days=7),
        "기준일 7일 전부터 기준 시각 직전까지만 기록 가능",
    )
    rows = read_rows(blob, REQUIRED)
    v = recent(rows, dt, at)
    # A final entry can only be made in the last 30 minutes before the cutoff.
    group = "monday" if left <= timedelta(minutes=30) else "early"
    return dict(
        group=group,
        day=day,
        created_at=at.isoformat(timespec="seconds"),
        target_end=(dt + timedelta(days=7)).isoformat(),
        inputs=rows,
        source_sha256=hashlib.sha256(blob).hexdigest(),
        selection_sha256=sha(SELECT),
        evaluation_sha256=P["frozen_predictions_sha256"],
        implementation=sha(Path(__file__)),
        predictions=outputs(v),
        automatic_dispatch=False,
    )


def store_record(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = dict(record=obj, sha256=digest(obj))
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write(chr(10))
        f.flush()
        os.fsync(f.fileno())
    return data


def reopen(file):
    row = load(file)
    check(digest(row["record"]) == row["sha256"], "저장 후 내용 변경")
    return row["record"]


def validate_observation(rec, blob, at):
    check(rec["group"] == "monday", "사전 점검은 주간 평가에서 항상 제외")
    dt = issue_date(rec["day"])
    check(
        dt - timedelta(minutes=30) <= datetime.fromisoformat(rec["created_at"]) < dt,
        "기록 시각",
    )
    check(at >= dt + timedelta(days=10), "채수 창 미종료")
    labels = read_rows(blob, TRUTH)
    for r in labels:
        observed = datetime.strptime(r["state_checked"], "%Y-%m-%d").date()
        check(
            int(r["state_end"]) in [0, 1, 2]
            and bool(r["state_ref"])
            and (dt + timedelta(days=7)).date() <= observed <= at.date(),
            "공식 단계 판정 근거",
        )
        if r["sample"]:
            date = datetime.strptime(r["sample"], "%Y-%m-%d").date()
            posted = datetime.strptime(r["published"], "%Y-%m-%d").date()
            check(
                5 <= (date - dt.date()).days <= 9
                and date <= posted <= at.date()
                and r["cells"].isdecimal()
                and bool(r["sample_ref"])
                and not r["gap_reason"],
                "사후 관측",
            )
        else:
            check(
                not any(r[k] for k in ("cells", "published", "sample_ref"))
                and r["gap_reason"] in ["미채수", "채수불가", "미확인", "충돌"],
                "누락 사유",
            )
    comparisons = []
    for x, y, p in zip(rec["inputs"], labels, rec["predictions"], strict=True):
        check(y["site_id"] == x["site_id"] == p["site"], "관측 지점")
        up = int(y["state_end"]) > int(x["state"])
        high = int(y["cells"]) >= 10000 if y["sample"] else None
        comparisons.append(
            dict(
                site=y["site_id"],
                actual_up=up,
                actual_high=high,
                **{
                    k: p[k]
                    for k in [
                        "deferred",
                        "rf_signal",
                        "rule_up",
                        "persistence_high",
                        "lgb_band",
                    ]
                },
            )
        )
    return dict(
        day=rec["day"],
        observed_at=at.isoformat(),
        labels=labels,
        prediction_digest=digest(rec),
        comparisons=comparisons,
    )
