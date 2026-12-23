"""스크립트 전체 재실행. 분리 환경에서 상대경로로 실행한다."""

import os
import subprocess
import sys

from utils import ROOT, log


def run():
    for step in [
        "download_data",
        "validate_data",
        "preprocess",
        "merge_data",
        "eda",
        "visualize",
        "catalog",
    ]:
        log("시작 %s", step)
        subprocess.run(
            [sys.executable, str(ROOT / "src" / (step + ".py"))],
            cwd=ROOT,
            check=True,
            env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
        )
    log("분석 완료")


if __name__ == "__main__":
    run()
