#!/usr/bin/env python3
"""Manual, private records for weeks after the retrospective analysis."""

from pathlib import Path
import sys
import os
import argparse

sys.dont_write_bytecode = True
base = Path(__file__).resolve().parent
os.umask(0o077)
sys.path[:0] = [
    str(base.parent / "src"),
    str(base.parents[1] / "scripts"),
    str(base.parent / ".local/vendor"),
]
os.environ.update(
    CUDA_VISIBLE_DEVICES="",
    OMP_NUM_THREADS="1",
    OPENBLAS_NUM_THREADS="1",
    MKL_NUM_THREADS="1",
)
from core import check, sha, load
from paths import OUT
from prospective import (
    clock,
    make_record,
    reopen,
    store_record,
    validate_observation,
    issue_date,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["forecast", "observe", "verify"])
    ap.add_argument("day", help="YYYY-MM-DD")
    ap.add_argument("input", type=Path, nargs="?")
    args = ap.parse_args()
    day = args.day
    dt = issue_date(day)
    at = clock()
    path = base / "private"
    if args.action == "verify":
        for name in ("early", "monday", "observed"):
            f = path / name / (day + ".json")
            if f.exists():
                rec = reopen(f)
                check(rec["day"] == day, "발행일")
                print(name, day, sha(f))
        return
    gate = load(OUT[8] / "gate.json")
    check(
        gate["status"] == "PASS"
        and gate["code"]["src/prospective.py"]
        == sha(base.parent / "src/prospective.py"),
        "검증 코드 판본 변경",
    )
    check(args.input and args.input.is_file(), "입력 CSV 필요")
    data = args.input.read_bytes()
    if args.action == "forecast":
        record = make_record(day, data, at)
        name = record["group"]
        check(clock() < dt, "기준 시각 초과")
    else:
        anchor = reopen(path / "monday" / (day + ".json"))
        check(anchor["day"] == day, "발행일 변경")
        record = validate_observation(anchor, data, at)
        name = "observed"
    file = path / name / (day + ".json")
    store_record(file, record)
    print(name, file.relative_to(base), sha(file))


if __name__ == "__main__":
    main()
