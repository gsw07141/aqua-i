#!/usr/bin/env python3
"""Run the retrospective addendum in order. Does not call the original training workflow."""

import argparse
import importlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
base = Path(__file__).resolve().parent
os.chdir(base)
os.umask(0o077)
sys.path[:0] = [
    str(base / "src"),
    str(base.parent / "scripts"),
    str(base / ".local/vendor"),
]
for key in [
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
]:
    os.environ[key] = "1"
os.environ.update(
    CUDA_VISIBLE_DEVICES="",
    MPLCONFIGDIR=str(base / ".local/cache/mpl"),
    XDG_CACHE_HOME=str(base / ".local/cache"),
)
from core import check, dump, load, now, sha, ROOT, SRC
from paths import OUT, P, PLAN, R, pin, code
from integrity import verify_stage


def verify(i, shared=False):
    out = OUT[i]
    g = load(out / "gate.json")
    check(
        g["status"] == "PASS"
        and g["stage"] == i
        and g["plan"] == sha(PLAN)
        and g["criterion"] == P["gates"][i],
        f"{i:02d} 계획·판정",
    )
    check(code(i) == g["code"], f"{i:02d} 코드 변경")
    check(
        not i or sha(OUT[i - 1] / "gate.json") == g["previous"], f"{i:02d} 앞 단계 변경"
    )
    for k, v in g["files"].items():
        if shared and (
            k.startswith(("private/", "previews/"))
            or (i == 9 and k.endswith((".zip", ".pdf")))
            or (i == 9 and k in ("index.html", "trial.html"))
        ):
            continue
        check(sha(out / k) == v, "기록 후 변경 " + str(i) + "/" + k)
    return g


def run(i):
    out = OUT[i]
    g = {
        "stage": i,
        "plan": sha(PLAN),
        "criterion": P["gates"][i],
        "started": now(),
        "previous": sha(OUT[i - 1] / "gate.json") if i else None,
    }
    print(f"{i:02d}", g["criterion"], flush=True)
    try:
        g["code"] = code(i)
        info = importlib.import_module(f"r{i:02d}").run(out)
        check((out / "README.md").stat().st_size > 220, "단계 설명 누락")
        pin()
        files = {
            p.relative_to(out).as_posix(): sha(p)
            for p in sorted(out.rglob("*"))
            if p.is_file() and p.name != "gate.json" and "__pycache__" not in p.parts
        }
        check(len(files) > 1, "근거 파일 누락")
        g.update(status="PASS", metrics=info, files=files)
        print(f"{i:02d} PASS", info, flush=True)
    except Exception as exc:
        g.update(
            status="REVIEW",
            error=type(exc).__name__
            + " "
            + str(exc).replace(str(ROOT), ".").replace(str(SRC), "SOURCE")[:200],
        )
        raise
    finally:
        g["ended"] = now()
        dump(out / "gate.json", g)
        log = R / "checks/progress.jsonl"
        log.parent.mkdir(exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {k: v for k, v in g.items() if k not in ("files", "code")},
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )
    verify(i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", help="00, 01-05, 06, 07-09, verify, verify-shared")
    arg = ap.parse_args().stage
    shared = arg == "verify-shared"
    for i in range(10):
        verify_stage(i, shared)
    pin(shared)
    if arg in ["verify", "verify-shared"]:
        for i in range(10):
            print(f"{i:02d}", verify(i, shared)["status"])
        print("보완판 단계 연결 및 기존 고정 파일 확인")
        return
    nums = list(map(int, arg.split("-")))
    check(len(nums) <= 2 and 0 <= nums[0] <= nums[-1] < 10, "00~09")
    for i in range(nums[0]):
        verify(i)
    for i in range(nums[0], nums[-1] + 1):
        run(i)


if __name__ == "__main__":
    main()
