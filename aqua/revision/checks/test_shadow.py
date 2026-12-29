"""Exercise the scoring workflow only in a fresh temporary tree using artificial dates and data."""

from pathlib import Path
from datetime import timedelta
from tempfile import TemporaryDirectory
import json
import sys

sys.dont_write_bytecode = True
REV = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REV / "shadow"))
from assess import (
    assess,
    blob,
    issue_date,
    make_record,
    validate_observation,
    REQUIRED,
    TRUTH,
    SITES,
    TIMES,
)
from prospective import store_record
from core import sha, check


def run():
    dates = [
        issue_date(day)
        for day in ("2027-01-04", "2027-01-11", "2027-01-18", "2027-01-25")
    ]
    floor = dates[0]
    end = dates[-1] + timedelta(days=15)

    def day(t, n=0):
        return (t + timedelta(days=n)).date().isoformat()

    def forecast(t, early=False):
        rows = [
            dict(
                zip(
                    REQUIRED,
                    [
                        s,
                        0,
                        day(t, -5),
                        12345,
                        day(t, -7 if i == 0 else -21),
                        day(t, -3),
                        2500,
                        23456,
                    ],
                    strict=True,
                )
            )
            for i, s in enumerate(SITES)
        ]
        return make_record(
            day(t),
            blob(rows, REQUIRED),
            t - (timedelta(days=1) if early else timedelta(minutes=10)),
        )

    def scored(t, issued):
        labels = [
            dict(
                zip(
                    TRUTH,
                    [
                        s,
                        int(i == 1 or (i == 0 and t == dates[2])),
                        day(t, 10),
                        "simulation",
                        day(t, 7) if i != 2 else "",
                        12000 if i == 1 else 500 if i == 0 else "",
                        day(t, 9) if i != 2 else "",
                        "simulation" if i != 2 else "",
                        "미확인" if i == 2 else "",
                    ],
                    strict=True,
                )
            )
            for i, s in enumerate(SITES)
        ]
        return validate_observation(issued, blob(labels, TRUTH), t + timedelta(days=11))

    tests = []

    def passed(name, condition):
        check(condition, name)
        tests.append(name)

    def rejected(name, fn):
        try:
            fn()
        except ValueError:
            tests.append(name)
            return
        raise ValueError(name)

    with TemporaryDirectory(dir=REV / ".local") as tmp:
        root = Path(tmp)

        def save(folder, t, obj):
            store_record(root / folder / (day(t) + ".json"), obj)

        passed("빈 원장", assess(root, end)["scores"] is None)
        save("early", floor, forecast(floor, True))
        passed("예행 기록의 성적 제외", assess(root, end)["scores"] is None)
        for t in dates:
            issued = forecast(t)
            save("monday", t, issued)
            if t != dates[-1]:
                save("observed", t, scored(t, issued))
        z = assess(root, end)
        passed(
            "결과 대기 주 분리",
            z["observed_weeks"] == 3 and z["pending_weeks"] == [day(dates[-1])],
        )
        up = z["scores"]["up"]["rule_up"]
        high = z["scores"]["high"]["persistence_high"]
        passed(
            "연속 오탐",
            up["longest_confirmed_fp_weeks"] == 2 and up["fp"] == 2 and up["tp"] == 1,
        )
        passed(
            "보류에서 발생한 상향",
            up["positive_deferred"] == 3
            and up["fn_including_deferred"] == 3
            and up["recall_including_deferred"] == 0.25,
        )
        passed(
            "미확인·고농도 분리",
            high["missing"] == 3
            and high["known"] == 6
            and high["positive_deferred"] == 3
            and high["precision"] is None,
        )
        passed(
            "열람·발효 시각 미확인",
            z["scores"]["timing"]["event_hours_unknown"] == 4
            and z["scores"]["timing"]["until_effect"]["median_hours"] is None,
        )
        f = root / "times.csv"
        t = dates[2]

        def case(site, seen, eff):
            return dict(
                zip(
                    TIMES,
                    [
                        day(t),
                        site,
                        (t + timedelta(hours=seen)).isoformat(),
                        (t + timedelta(hours=eff)).isoformat(),
                        "simulation",
                    ],
                    strict=True,
                )
            )

        def timed(rows):
            f.write_bytes(blob(rows, TIMES))
            return assess(root, end, f)

        row = case(SITES[0], 20, 18)
        late = timed([row])["scores"]["timing"]["rule_up"]
        passed(
            "발효 후 열람은 음수",
            late["after_view"]["median_hours"] == -2 and late["before_effect"] == 0,
        )
        early = timed([case(SITES[0], 2, 26)])["scores"]["timing"]["rule_up"]
        passed(
            "24시간 경계 포함", early["at_least_hours"] == {"24": 1, "48": 0, "168": 0}
        )
        rejected("미래 생성 기록", lambda: assess(root, floor))
        rejected("동일 지점 열람 중복", lambda: timed([row, row]))
        rejected("기간 밖 발효", lambda: timed([case(SITES[0], 1, 168)]))
        rejected("비상향 시각 허위 연결", lambda: timed([case(SITES[2], 1, 18)]))
        t = dates[-1]
        wrong = scored(t, issued)
        wrong["prediction_digest"] = "0" * 64
        save("observed", t, wrong)
        rejected("잘못 연결한 관측", lambda: assess(root, end))
    return dict(
        status="PASS",
        count=len(tests),
        checks=tests,
        simulation_only=True,
        source=sha(REV / "shadow/assess.py"),
        test=sha(Path(__file__)),
        template=sha(REV / "shadow/times.csv"),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
