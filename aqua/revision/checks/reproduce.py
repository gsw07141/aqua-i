"""Re-run the revision's analytical stages with no prior revision outputs in the new tree."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REV = Path(__file__).resolve().parents[1]
BASE = REV.parent
sys.path.insert(0, str(BASE / "scripts"))
sys.dont_write_bytecode = True
from core import SRC, DIRS, check, load, sha


def reproduce():
    os.umask(0o077)
    (REV / ".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="repeat-", dir=REV / ".local") as td:
        parent = Path(td) / "copy" / "aqua"
        other = parent / "revision"
        for path in [*DIRS, BASE / "scripts"]:
            shutil.copytree(
                path, parent / path.name, ignore=shutil.ignore_patterns("__pycache__")
            )
        (parent / ".local").mkdir()
        shutil.copy2(BASE / ".local/1918190.hwpx", parent / ".local")
        review = "AQUA-I_단계별_최종검토_2026-12-29.md"
        if (BASE.parents[1] / review).is_file():
            shutil.copy2(BASE.parents[1] / review, Path(td))
        (other / ".local").mkdir(parents=True)
        shutil.copy2(REV / "run.py", other)
        shutil.copytree(
            REV / "src", other / "src", ignore=shutil.ignore_patterns("__pycache__")
        )
        shutil.copytree(
            REV / "shadow",
            other / "shadow",
            ignore=shutil.ignore_patterns("private", "__pycache__"),
        )
        stages = [next(REV.glob(f"{i:02d}_*")) for i in range(10)]
        for p in stages:
            (other / p.name).mkdir()
        inputs = ["00_design/plan.json", "01_sources/board_index.csv"]
        for name in inputs:
            shutil.copy2(REV / name, other / name)
        env = dict(
            os.environ,
            AQUA_SOURCE=str(SRC),
            PYTHONPATH=str(REV / ".local/vendor"),
            PYTHONDONTWRITEBYTECODE="1",
        )
        subprocess.run(
            [sys.executable, "run.py", "00-08"],
            cwd=other,
            env=env,
            stdout=sys.stderr,
            check=True,
        )
        groups = []
        all_outputs = {}
        for stage in stages[:9]:
            part = stage.name
            a = load(stage / "gate.json")
            b = load(other / part / "gate.json")
            for key in ["code", "criterion", "plan", "status", "metrics", "stage"]:
                check(a[key] == b[key], f"{part} {key} 불일치")
            check(
                a["status"] == "PASS" and set(a["files"]) == set(b["files"]),
                "파일 목록",
            )
            counts = {"shared": 0, "private": 0}
            for file, digest in a["files"].items():
                rel = f"{part}/{file}"
                check(
                    digest == sha(REV / rel) == sha(other / rel) == b["files"][file],
                    rel,
                )
                if rel not in inputs:
                    counts["private" if file.startswith("private/") else "shared"] += 1
                    all_outputs[rel] = digest
            groups.append(dict(stage=part, **counts))
        combined = hashlib.sha256(
            json.dumps(all_outputs, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return dict(
            status="PASS",
            scope="00~08 보완 분석만 재실행. 기준 프로젝트와 원본은 동일한 판본을 참조. 2026년 재학습·재선정 없음.",
            copied_inputs=inputs,
            exclusions="실행 시각과 연결 지문을 담은 gate.json, 진행 로그, 별도 시연 화면 및 예행 기록",
            exact_matches=len(all_outputs),
            manifest_sha256=combined,
            stages=groups,
            script_sha256=sha(Path(__file__)),
        )


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2, ensure_ascii=False))
