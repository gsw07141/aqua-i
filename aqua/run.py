#!/usr/bin/env python3
"""Run an ordered subset, never pass a failed gate or silently re-open the evaluation."""

import sys, os, importlib, argparse
from pathlib import Path

sys.dont_write_bytecode = True
base = Path(__file__).resolve().parent
os.chdir(base)
for key in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"]:
    os.environ[key] = "1"
os.environ["MPLCONFIGDIR"] = str(base / ".local/cache/mpl")
sys.path.insert(0, str(base / "scripts"))
from core import *
from integrity import integrity, verify_stage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", help="00, 01-05, 06, 07, 08, 09, verify, verify-shared")
    args = parser.parse_args()
    if args.stage in {"verify", "verify-shared"}:
        integrity(shared=args.stage == "verify-shared")
        return
    nums = list(map(int, args.stage.split("-")))
    check(len(nums) <= 2 and 0 <= nums[0] <= nums[-1] < 10, "00~09만 가능")
    os.umask(0o077)
    CACHE.mkdir(mode=0o700, exist_ok=True)
    (ROOT / "checks").mkdir(mode=0o700, exist_ok=True)
    frozen = DIRS[7] / "private/test_snapshot.json"
    for i in range(nums[0], nums[-1] + 1):
        for prev in range(i):
            verify_stage(prev)
        # Never let an accidental re-run overwrite the development record after evaluation.
        if frozen.is_file() and i < 7:
            verify_stage(i)
            print(f"[{i:02d}] 고정 평가 전 기록과 일치해 재사용합니다.")
            continue
        path = DIRS[i]
        log = ROOT / "checks" / "progress.jsonl"
        event = {"stage": i, "started": now(), "criterion": CFG["gates"][i], "protocol": sha(RULES)}
        print(f"[{i:02d}]", event["criterion"], flush=True)
        try:
            mod = importlib.import_module("s" + str(i).zfill(2))
            info = mod.run(path)
            check((path / "README.md").stat().st_size > 180, "단계별 문서 누락")
            files = sorted(
                p
                for p in path.rglob("*")
                if p.is_file()
                and p.name != "gate.json"
                and "node_modules" not in p.parts
                and ".venv" not in p.parts
            )
            check(len(files) > 1 and all(p.stat().st_size for p in files), "산출물 누락 또는 빈 파일")
            event.update(
                status="PASS",
                ended=now(),
                metrics=info,
                code_sha256=sha(mod.__file__),
                artifacts={p.relative_to(path).as_posix(): sha(p) for p in files},
            )
            dump(path / "gate.json", event)
            print(f"[{i:02d}] PASS", info)
        except Exception as error:
            event.update(
                status="REVIEW",
                ended=now(),
                error=type(error).__name__
                + ": "
                + str(error).replace(str(ROOT), ".").replace(str(SRC), "SOURCE")[:250],
            )
            dump(path / "gate.json", event)
            raise
        finally:
            with log.open("a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {k: v for k, v in event.items() if k != "artifacts"},
                        ensure_ascii=False,
                        default=str,
                    )
                    + "\n"
                )


if __name__ == "__main__":
    main()
