#!/usr/bin/env python3
"""Validate the private weekly ledger and summarize only mature, pre-recorded forecasts."""

from datetime import datetime, timedelta
from statistics import median
from pathlib import Path
from io import StringIO
import argparse
import csv
import json
import sys

sys.dont_write_bytecode = True
from record import base, clock, issue_date, make_record, reopen, validate_observation
from core import check, load, SITES
from paths import OUT, code, pin
from prospective import KST, digest, REQUIRED, TRUTH

TIMES = ["day", "site_id", "viewed_at", "effective_at", "evidence"]


def blob(rows, columns):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def timestamp(value, at):
    parsed = datetime.fromisoformat(value)
    check(parsed.tzinfo == KST and parsed <= at, "KST 시각과 관찰 시점")
    return parsed


def ledger(root, at):
    pin()
    gate = load(OUT[8] / "gate.json")
    check(gate["status"] == "PASS" and code(8) == gate["code"], "사전 고정 코드 변경")
    records = {}
    for group in ("early", "monday", "observed"):
        items = {}
        for file in sorted((root / group).glob("*.json")):
            d = file.stem
            issue_date(d)
            rec = reopen(file)
            check(rec["day"] == d, "주차와 기록 파일명")
            if group != "observed":
                when = timestamp(rec["created_at"], at)
                expected = make_record(d, blob(rec["inputs"], REQUIRED), when)
                # CSV spelling and line endings are not part of the normalized rows.
                expected["source_sha256"] = rec["source_sha256"]
                check(
                    rec["group"] == group and digest(expected) == digest(rec),
                    "사전 기록·지문·고정 예측 불일치",
                )
            else:
                check(d in records["monday"], "정식 예측 없이 채점 불가")
                when = timestamp(rec["observed_at"], at)
                expected = validate_observation(
                    records["monday"][d], blob(rec["labels"], TRUTH), when
                )
                check(digest(rec) == digest(expected), "관측과 예측 연결 불일치")
            items[d] = rec
        records[group] = items
    return records


def with_timing(path, records, at):
    pairs = {}
    if path is None:
        return pairs
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        check(reader.fieldnames == TIMES, "시각 양식")
        for x in reader:
            day, site = x["day"], x["site_id"]
            key = day, site
            check(
                list(x) == TIMES
                and None not in x.values()
                and key not in pairs
                and day in records["observed"]
                and site in SITES,
                "관측 완료 주의 지점과 중복",
            )
            target = next(
                r for r in records["observed"][day]["comparisons"] if r["site"] == site
            )
            t = issue_date(day)
            viewed = timestamp(x["viewed_at"], at) if x["viewed_at"] else None
            eff = timestamp(x["effective_at"], at) if x["effective_at"] else None
            check(viewed is None or viewed >= t, "열람 시각")
            check(viewed or eff, "시각 근거 없음")
            check(
                eff is None
                or (
                    target["actual_up"]
                    and t <= eff < t + timedelta(days=7)
                    and x["evidence"].strip()
                ),
                "상향 시각·원문 근거",
            )
            pairs[key] = (viewed, eff)
    return pairs


def stats(rows, label, method):
    known = [r for r in rows if r[label] is not None]
    shown = [r for r in known if not r["deferred"]]
    pos = [r for r in known if r[label]]
    counted = [r for r in shown if r[method]]
    fp = [r for r in counted if not r[label]]
    tp = len(counted) - len(fp)
    negatives = sum(not r[label] for r in shown)
    streak = 0
    for site in SITES:
        prev = None
        run = 0
        for day in sorted(r["day"] for r in fp if r["site"] == site):
            run = run + 1 if prev and day - prev == timedelta(days=7) else 1
            streak = max(run, streak)
            prev = day
    return dict(
        known=len(known),
        missing=len(rows) - len(known),
        positive=len(pos),
        positive_deferred=sum(r["deferred"] for r in pos),
        shown_known=len(shown),
        shown_negatives=negatives,
        all_signals=sum(bool(r[method]) for r in rows),
        known_signals=len(counted),
        tp=tp,
        fp=len(fp),
        fn_including_deferred=len(pos) - tp,
        recall_including_deferred=tp / len(pos) if pos else None,
        precision=tp / len(counted) if counted else None,
        shown_fpr=len(fp) / negatives if negatives else None,
        longest_confirmed_fp_weeks=streak,
    )


def timing(rows):
    def hours(a, b):
        return (a - b).total_seconds() / 3600

    def describe(values):
        return dict(
            n=len(values), median_hours=round(median(values), 3) if values else None
        )

    active = [r for r in rows if r["actual_up"] and r["effective"]]
    stats = dict(
        event_hours_known=len(active),
        event_hours_unknown=sum(r["actual_up"] for r in rows) - len(active),
        until_first_view=describe(
            [hours(r["view"], r["day"]) for r in rows if r["view"]]
        ),
        until_effect=describe([hours(r["effective"], r["day"]) for r in active]),
    )
    for m in ["rule_up", "rf_signal"]:
        left = [hours(r["effective"], r["view"]) for r in active if r["view"] and r[m]]
        stats[m] = dict(
            after_view=describe(left),
            before_effect=sum(t > 0 for t in left),
            at_least_hours={str(h): sum(t >= h for t in left) for h in (24, 48, 168)},
        )
    return stats


def assess(root, at, times=None):
    records = ledger(root, at)
    info = with_timing(times, records, at)
    pending = sorted(set(records["monday"]) - set(records["observed"]))
    result = dict(
        early_excluded_weeks=len(records["early"]),
        issued_weeks=len(records["monday"]),
        pending_weeks=pending,
        observed_weeks=len(records["observed"]),
        automatic_dispatch=False,
        scores=None,
    )
    rows = []
    for day, q in records["observed"].items():
        for r in q["comparisons"]:
            seen, eff = info.get((day, r["site"]), (None, None))
            issued = next(
                k
                for k in records["monday"][day]["predictions"]
                if k["site"] == r["site"]
            )
            rows.append(
                {
                    **r,
                    "day": issue_date(day),
                    "view": seen,
                    "effective": eff,
                    "active": issued["official_active"],
                    "lgb_high": r["lgb_band"] == 2 if not r["deferred"] else None,
                }
            )
    if not rows:
        return result
    summary = {}
    for name, truth, model, simple in [
        ("up", "actual_up", "rf_signal", "rule_up"),
        ("high", "actual_high", "lgb_high", "persistence_high"),
    ]:
        summary[name] = {
            model: stats(rows, truth, model),
            simple: stats(rows, truth, simple),
            "model_only_hits": sum(
                bool(r[truth] and r[model] and not r[simple]) for r in rows
            ),
            "simple_only_hits": sum(
                bool(r[truth] and r[simple] and not r[model]) for r in rows
            ),
        }
    summary["timing"] = timing(rows)
    summary["scope"] = dict(
        site_weeks=len(rows),
        deferred=sum(r["deferred"] for r in rows),
        active=sum(r["active"] for r in rows),
        manual_model=sum(
            bool(r["active"] or r["rf_signal"] or r["lgb_high"]) for r in rows
        ),
        manual_rule=sum(bool(r["active"] or r["rule_up"]) for r in rows),
    )
    result["scores"] = summary
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="정식 발행·사후 관측 쌍만 검증해 화면에 표시"
    )
    parser.add_argument("--times", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            assess(base / "private", clock(), args.times),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )
