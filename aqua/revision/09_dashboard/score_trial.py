"""For the facilitator only. Run offline on anonymized, voluntarily supplied JSON files."""

from collections import defaultdict
from pathlib import Path
from statistics import median
import argparse
import json
import re


def require(value, message):
    if not value:
        raise ValueError(message)


def assess(d, keys):
    require(
        set(d) == {"session", "version", "group", "results"} and d["version"] == 2,
        "파일 종류",
    )
    require(
        re.fullmatch("[0-9a-f]{16}", d["session"])
        and type(d["group"]) is int
        and d["group"] in (1, 2),
        "배정 번호",
    )
    observed = d["results"]
    require(
        len(observed) == len(keys) == 8
        and set(x["case_index"] for x in observed) == set(range(8)),
        "8개 사례 중복·누락",
    )
    items = []
    for r in observed:
        require(
            set(r)
            == {
                "case_index",
                "method",
                "order",
                "choice",
                "meaning",
                "gap",
                "check_ms",
                "choice_ms",
                "total_ms",
                "tab_hidden",
            },
            "허용하지 않은 응답 열",
        )
        k = r["case_index"]
        require(type(k) is int, "사례 정수 번호")
        ref = keys[k]
        require(
            r["method"] == ("simple" if (k + d["group"]) % 2 == 0 else "rise"),
            "비교 방법",
        )
        require(
            all(type(x) is int for x in r["order"])
            and sorted(r["order"]) == [0, 1, 2]
            and (
                r["choice"] == "defer"
                or (type(r["choice"]) is int and r["choice"] in [0, 1, 2])
            ),
            "순서와 지점",
        )
        require(
            r["gap"] in ["usable", "verify", "safe"]
            and r["meaning"] in ["review", "state", "certain"],
            "선택지",
        )
        times = [r[name + "_ms"] for name in ["check", "choice", "total"]]
        require(
            all(type(x) is int for x in times)
            and 0 <= times[0] <= times[1] <= times[2],
            "경과 시간",
        )
        require(isinstance(r["tab_hidden"], bool), "화면 가림")
        choice = r["choice"]
        hold = choice == "defer"
        gap = ref["defer"]
        items.append(
            dict(
                method=r["method"],
                case=k + 1,
                choice="보류" if hold else ref["sites"][choice],
                event_week=bool(ref["event"]),
                hit=choice in ref["event"],
                interpret_error=r["meaning"] != "review",
                gap_case=gap,
                gap_handled=gap and hold and r["gap"] == "verify",
                gap_error=(r["gap"] != ("verify" if gap else "usable"))
                or (gap and not hold),
                tab_hidden=r["tab_hidden"],
                official_ms=times[0],
                choice_ms=times[1],
                total_ms=times[2],
            )
        )
    return items


def elapsed(rows):
    clean = [z for z in rows if not z["tab_hidden"]]
    return {
        "timed": len(clean),
        **{
            name + "_median_seconds": round(
                median(x[name + "_ms"] for x in clean) / 1000, 3
            )
            if clean
            else None
            for name in ["official", "choice", "total"]
        },
    }


def summarize(submissions, keys):
    groups = defaultdict(list)
    seen = set()
    allocations = {"1": 0, "2": 0}
    for data in submissions:
        require(data["session"] not in seen, "중복 응답")
        seen.add(data["session"])
        items = assess(data, keys)
        allocations[str(data["group"])] += 1
        for r in items:
            groups[r["method"]].append(r)
    summary = {}
    for k, rows in groups.items():
        metrics = {
            name: sum(x[name] for x in rows)
            for name in [
                "event_week",
                "hit",
                "interpret_error",
                "gap_case",
                "gap_handled",
                "gap_error",
                "tab_hidden",
            ]
        }
        cases = []
        for j in range(1, 9):
            a = [z for z in rows if z["case"] == j]
            if not a:
                continue
            cases.append(
                dict(
                    case=j,
                    n=len(a),
                    event_week=a[0]["event_week"],
                    gap_case=a[0]["gap_case"],
                    hits=sum(x["hit"] for x in a),
                    interpret_error=sum(x["interpret_error"] for x in a),
                    gap_error=sum(x["gap_error"] for x in a),
                    **elapsed(a),
                    selections={
                        option: sum(x["choice"] == option for x in a)
                        for option in ["문의", "추동", "회남", "보류"]
                    },
                )
            )
        summary[k] = dict(n=len(rows), **metrics, **elapsed(rows), cases=cases)
    return dict(
        sessions=len(seen),
        allocations=allocations,
        fully_counterbalanced=allocations["1"] > 0
        and allocations["1"] == allocations["2"],
        groups=summary,
        scope="사용자가 전달한 익명 응답의 기술 통계. 다른 탭으로 이탈한 응답은 시간 집계에서 제외. 사건 주에 실제 상향 지점을 택한 경우를 적중으로 집계.",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args()
    key = Path(__file__).parent / "private/trial_key.json"
    result = summarize(
        [json.loads(p.read_text(encoding="utf-8-sig")) for p in args.files],
        json.loads(key.read_text()),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
