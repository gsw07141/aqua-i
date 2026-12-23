"""Shared paths, design system, and evaluation helpers for Beomdo's AQUA-I analysis."""

from pathlib import Path
import matplotlib as mpl
import matplotlib.font_manager as fm
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
BEOMDO_ROOT = REPO_ROOT / "beomdo"
OUT_TABLES = BEOMDO_ROOT / "outputs" / "tables"
OUT_FIGS = BEOMDO_ROOT / "outputs" / "figures"
OUT_MEDIA = BEOMDO_ROOT / "outputs" / "media"
REPORT_DIR = BEOMDO_ROOT / "report"

CACHE_8TB = Path("/mnt/archive/home/beomdo/raw/aqua-i/beomdo_cache")

for p in (OUT_TABLES, OUT_FIGS, OUT_MEDIA, REPORT_DIR, CACHE_8TB):
    p.mkdir(parents=True, exist_ok=True)

SITES = ["회남", "문의", "추동"]  # Upstream -> Midstream -> Downstream (Daejeon intake)
SITE_EN = {"회남": "Hoenam (Upstream)", "문의": "Munui (Midstream)", "추동": "Chudong (Intake)"}
SITE_SHORT_EN = {"회남": "Hoenam", "문의": "Munui", "추동": "Chudong"}

# Google Research / Distill-inspired colorblind-safe palette
PALETTE = {
    "navy": "#0F2942",
    "blue": "#1D4ED8",
    "teal": "#0D9488",
    "cyan": "#0891B2",
    "amber": "#D97706",
    "crimson": "#DC2626",
    "slate": "#475569",
    "muted": "#94A3B8",
    "grid": "#E2E8F0",
    "bg": "#F8FAFC",
    "white": "#FFFFFF",
}

SITE_COLORS = {
    "회남": "#DC2626",  # Upstream hotspot (Crimson)
    "문의": "#D97706",  # Midstream (Amber)
    "추동": "#0891B2",  # Downstream Daejeon intake (Cyan)
}

BAND_LABELS = {0: "미발생 (<1천)", 1: "관심 (1천~1만)", 2: "경계 (≥1만)"}
BAND_COLORS = {0: "#0D9488", 1: "#D97706", 2: "#DC2626"}


def find_data_root() -> Path:
    """Locate processed data either in 8TB data lake or merged repo 02_data_analysis/data."""
    candidates = [
        Path("/mnt/archive/home/beomdo/raw/aqua-i/pipeline/02_data_analysis/data"),
        REPO_ROOT / "02_data_analysis" / "data",
    ]
    for c in candidates:
        if (c / "processed" / "weekly_integrated.csv").exists():
            return c
    raise FileNotFoundError(
        "weekly_integrated.csv not found. Run 02_data_analysis/src/run.py first."
    )


def setup_mpl_style():
    """Configure clean publication-grade matplotlib styling with Korean font support."""
    preferred = [
        "NanumSquare_ac",
        "NanumSquareRound",
        "Noto Sans CJK KR",
        "NanumGothic",
        "DejaVu Sans",
    ]
    available = {f.name for f in fm.fontManager.ttflist}
    chosen = next((f for f in preferred if f in available), "DejaVu Sans")
    mpl.rcParams.update(
        {
            "font.family": chosen,
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": "#E2E8F0",
            "grid.linewidth": 0.6,
            "grid.alpha": 0.85,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "text.color": "#0F172A",
            "axes.labelcolor": "#1E293B",
            "axes.titlesize": 12.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#E2E8F0",
            "legend.fontsize": 9.2,
            "savefig.dpi": 220,
            "savefig.bbox": "tight",
        }
    )
    return chosen


def macro_f1_3class(y_true, y_pred):
    y_t = np.asarray(y_true, dtype=int)
    y_p = np.asarray(y_pred, dtype=int)
    cm = np.bincount(3 * y_t + y_p, minlength=9).reshape(3, 3)
    denom = cm.sum(axis=0) + cm.sum(axis=1)
    f1s = np.divide(2 * np.diag(cm), denom, out=np.zeros(3), where=denom > 0)
    return float(f1s.mean()), f1s
