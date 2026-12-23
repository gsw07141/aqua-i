"""Run the Beomdo AQUA-I pipeline end-to-end (Analysis -> Modeling/SHAP -> DL/Regression -> Figures/Video -> Slides)."""

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
BEOMDO = SRC.parent
PRES = BEOMDO / "presentation"


def main():
    steps = [
        "01_spatial_physics_analysis.py",
        "02_onset_modeling_shap.py",
        "03_make_figures_and_video.py",
        "05_expanded_feature_selection.py",
        "06_dl_and_regression_benchmark.py",
        "07_make_dl_regression_figure.py",
    ]
    for s in steps:
        print(f"\n========== RUNNING {s} ==========", flush=True)
        subprocess.run([sys.executable, str(SRC / s)], check=True)
    print("\n========== RENDERING ENGLISH SLIDES ==========", flush=True)
    subprocess.run(["quarto", "render", str(PRES / "finals_en.qmd")], check=True)
    print("\nALL BEOMDO PIPELINE STEPS COMPLETED SUCCESSFULLY!", flush=True)


if __name__ == "__main__":
    main()
