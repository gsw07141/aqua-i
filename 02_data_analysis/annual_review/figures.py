"""주별 정답의 관측 범위와 경보 이력을 지점별로 분리해 제시한다."""

import os
import warnings

import pandas as pd
from collect import BASE, HERE, OUT
from extract import SITES, save

os.environ.setdefault("MPLCONFIGDIR", str(BASE / ".cache/mpl"))
import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

NAVY = "#112F46"
TEAL = "#00756C"
MID = "#477086"
MUTED = "#486779"
GRAY = "#CFDDE4"
ORANGE = "#B6531F"
FONT = next(
    f
    for f in ["NanumGothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK KR"]
    if f in font_manager.get_font_names()
)
mpl.rcParams.update(
    {
        "font.family": FONT,
        "font.size": 12,
        "text.color": NAVY,
        "axes.labelcolor": NAVY,
        "xtick.color": MUTED,
        "ytick.color": NAVY,
        "axes.unicode_minus": False,
        "svg.fonttype": "path",
        "svg.hashsalt": "AQUA-I",
        "figure.facecolor": "white",
    }
)
warnings.filterwarnings("error", message="Glyph .* missing from font.*")


def start(tag, title, subtitle):
    f = plt.figure(figsize=(13.2, 7.6))
    f.text(0.062, 0.927, tag, fontsize=11, color=TEAL, weight="bold")
    f.text(0.060, 0.852, title, fontsize=21, weight="bold")
    f.text(0.062, 0.795, subtitle, fontsize=12, color=MUTED)
    f.add_artist(Line2D([0.062, 0.94], [0.751, 0.751], lw=1, color=GRAY))
    return f


def end(f, name, notes):
    for i, n in enumerate(notes):
        f.text(0.062, 0.086 - i * 0.038, n, fontsize=10.1, color=MUTED)
    svg = HERE / f"{name}.svg"
    f.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    f.savefig(OUT / f"{name}.png", dpi=300)
    f.savefig(OUT / f"{name}_preview.png", dpi=100)
    plt.close(f)


def month_plot():
    m = pd.read_csv(OUT / "monthly_coverage.csv")
    n = m.calendar.sum()
    p = m.original.sum() / n
    q = m.review.sum() / n
    w = pd.read_csv(OUT / "weekly_review.csv")
    extra_recent = int((w.added & w.recent_input).sum())
    f = start(
        "AQUA-I    /    대청호  ·  관측 범위                                         2017–2024",
        f"주간 정답 확보율이 {p:.1%}에서 {q:.1%}로 늘었습니다",
        f"추가된 {m.added.sum():,}건 중 {extra_recent}건에서만 직전 14일 동안 채수해 예측 전에 공개한 세포수를 쓸 수 있었습니다.",
    )
    ax = f.add_axes([0.106, 0.207, 0.824, 0.429])
    z = m.month.to_numpy()
    for y in [0, 25, 50, 75, 100]:
        ax.axhline(y, color="#DEE7E9", lw=1, zorder=0)
    a = ax.bar(z, 100 * m.original / m.calendar, width=0.67, color=MID, label="기존 정답")
    b = ax.bar(
        z,
        100 * m.added / m.calendar,
        bottom=100 * m.original / m.calendar,
        width=0.67,
        color="#A8DFD2",
        label="추가 정답",
    )
    (c,) = ax.plot(
        z,
        100 * m.labeled_recent / m.calendar,
        lw=2.7,
        marker="o",
        ms=7,
        mec="white",
        color=ORANGE,
        label="보완 후 정답과 최근 관측값이 모두 있는 주",
    )
    ax.legend(
        handles=[a, b, c],
        ncols=3,
        loc="lower left",
        bbox_to_anchor=(-0.026, 1.02),
        frameon=False,
        fontsize=11,
    )
    ax.set_xticks(z, [f"{i}월" for i in z])
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set(xlim=(0.35, 12.65), ylim=(-3, 104))
    ax.tick_params(length=0, pad=9)
    ax.spines[:].set_visible(False)
    end(
        f,
        "coverage",
        [
            f"분모는 각 발행월의 월요일 수 × 3개 지점입니다. 합계 {n:,}개 지점·주 중 기존 {m.original.sum():,}건, 보완 후 {m.review.sum():,}건, 최근 관측값을 함께 갖춘 주는 {m.labeled_recent.sum():,}건입니다.",
            "금강유역환경청 조류현황과 연차보고서 대청호 부록을 대조했습니다. 정답은 발행일로부터 5~9일 뒤 채수 중 7일에 가장 가까운 관측입니다.",
        ],
    )


def site_plot():
    panel = pd.read_csv(OUT / "weekly_coverage.csv")
    w = panel[
        (panel.version == "review")
        & panel.site.isin(SITES)
        & panel.period.isin(map(str, range(2017, 2026)))
    ].copy()
    w["year"] = w.period.astype(int)
    d = pd.read_csv(OUT / "alert_days_check.csv")
    w = w.merge(d, on=["site", "year"], validate="1:1").sort_values(["year", "site"])
    save(
        w[
            [
                "year",
                "site",
                "calendar",
                "labeled",
                "high",
                "recent",
                "exact_recent",
                "stage1",
                "stage2",
                "total",
            ]
        ],
        "site_year",
    )
    f = start(
        "AQUA-I    /    대청호  ·  관측 구간과 공식 경보                        2017–2025",
        "지점별 고농도 관측과 조류경보 발령 이력",
        "왼쪽은 1만 세포/mL 이상인 주의 비율이며, 오른쪽은 관심 또는 경계 단계였던 날짜 수입니다.",
    )
    for i, (label, color) in enumerate(
        [("고농도 주 / 정답이 있는 주", TEAL), ("관심 + 경계 발령일 수", MID)]
    ):
        ax = f.add_axes([0.145 + i * 0.44, 0.163, 0.357, 0.48])
        ax.set_title(label, loc="center", weight="bold", color=color, fontsize=13, pad=12)
        cmap = LinearSegmentedColormap.from_list("days", ["#F3F7F8", color])
        t = w.pivot(index="year", columns="site", values="total")[SITES]
        den = w.pivot(index="year", columns="site", values="labeled")[SITES]
        high = w.pivot(index="year", columns="site", values="high")[SITES]
        z = (high / den if not i else t).values
        scale = z[:-1].max() if not i else z.max()
        ax.imshow(z, vmin=0, vmax=scale, cmap=cmap, aspect="auto", interpolation="none")
        if not i:
            ax.add_patch(Rectangle((-0.5, len(t) - 1.5), 3, 1, color="#FFF1DE", lw=0))
        for j, y in enumerate(t.index):
            for k, _ in enumerate(SITES):
                msg = f"{t.iloc[j, k]}일" if i else f"{high.iloc[j, k]} / {den.iloc[j, k]}"
                dark = z[j, k] / scale > (0.67 if not i else 0.74) and (i or y != 2025)
                ax.text(
                    k,
                    j,
                    msg,
                    ha="center",
                    va="center",
                    fontsize=11.7,
                    color="white" if dark else NAVY,
                    weight="bold" if dark else "normal",
                )
            ax.axhline(j + 0.5, color="white", lw=2)
            if i == 0:
                ax.text(
                    -0.67,
                    j,
                    str(y) + (" *" if y == 2025 else ""),
                    va="center",
                    ha="right",
                    fontsize=11.5,
                    color=ORANGE if y == 2025 else MUTED,
                )
        for k in [0.5, 1.5]:
            ax.axvline(k, color="white", lw=2)
        ax.set_xticks(range(3), SITES)
        ax.xaxis.tick_top()
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6)
    end(
        f,
        "site_year",
        [
            "* 2025년에는 현황표로 정답을 확인한 주가 지점별 17주입니다. 이 해의 주간 비율은 색상 비교에서 제외했습니다.",
            "왼쪽은 월요일 발행 연도 기준입니다. 오른쪽은 운영 매뉴얼과 금강청 공지에서 해제일을 제외해 계산했습니다. 두 표의 색 농도는 각각의 최댓값 기준입니다.",
        ],
    )


if __name__ == "__main__":
    month_plot()
    site_plot()
