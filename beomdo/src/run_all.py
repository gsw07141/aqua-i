"""Run the full Beomdo AQUA-I pipeline end-to-end (Analysis -> Modeling/SHAP -> Figures/Video -> Quarto)."""

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
REPORT = SRC.parent / "report"


def main():
    steps = [
        "01_spatial_physics_analysis.py",
        "02_onset_modeling_shap.py",
        "03_make_figures_and_video.py",
        "04_build_quarto_report.py",
    ]
    for s in steps:
        print(f"\n========== RUNNING {s} ==========", flush=True)
        subprocess.run([sys.executable, str(SRC / s)], check=True)
    print("\n========== RENDERING QUARTO REPORT ==========", flush=True)
    subprocess.run(["quarto", "render", str(REPORT / "index.qmd")], check=True)
    print("\nALL BEOMDO PIPELINE STEPS COMPLETED SUCCESSFULLY!", flush=True)


if __name__ == "__main__":
    main()
