"""Paths are anchored in the revision, with read-only access to the baseline."""

from pathlib import Path
from core import load, check, sha, DIRS

R = Path(__file__).resolve().parents[1]
OUT = [next(R.glob(f"{i:02d}_*")) for i in range(10)]
PLAN = OUT[0] / "plan.json"
P = load(PLAN)
FROZEN = DIRS[7] / "private/predictions.csv"
SELECT = DIRS[6] / "selection.json"
SNAPSHOT = DIRS[7] / "private/test_snapshot.json"
SRC_FILES = [
    [],
    ["board_index.py", "documents.py"],
    [],
    [],
    [],
    ["documents.py", "reconstruct.py"],
    ["comparison.py"],
    ["comparison.py"],
    ["policy.py", "prospective.py"],
    ["website.py", "browser.py", "presentation.py"],
]


def local(i):
    p = OUT[i] / "private"
    p.mkdir(exist_ok=True)
    return p


def pin(shared=False):
    check(sha(SELECT) == P["selection_sha256"], "선정 파일 변경")
    check(
        load(DIRS[7] / "evaluation.json")["predictions"]
        == P["frozen_predictions_sha256"],
        "고정 평가 지문",
    )
    if not shared:
        check(
            sha(FROZEN) == P["frozen_predictions_sha256"]
            and sha(SNAPSHOT) == P["snapshot_sha256"],
            "고정 예측 변경",
        )


def code(i):
    files = [R / "run.py", R / "src/paths.py", R / "src" / f"r{i:02d}.py"]
    files.extend(R / "src" / s for s in SRC_FILES[i])
    if i == 8:
        files.extend(
            R / "shadow" / name
            for name in ("record.py", "inputs.csv", "outcomes.csv", "README.md")
        )
    return {str(p.relative_to(R)): sha(p) for p in files}
