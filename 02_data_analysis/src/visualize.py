"""발표용 한글 그래프. 좌표도는 지점 위치만 표현하며 호안 경계를 추정하지 않는다."""

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
from matplotlib import colors, font_manager
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter

from utils import FIG, MAP, META, OUT, ROOT, SITES, TABLE, log

FONT = next(
    (
        n
        for n in ["NanumGothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK KR"]
        if n in font_manager.get_font_names()
    ),
    None,
)
if not FONT:
    raise RuntimeError("나눔고딕 등 한국어 글꼴이 필요합니다.")
INK = "#102F49"
BLUE = "#246A9D"
TEAL = "#008078"
AMBER = "#C65422"
PALETTE = [BLUE, TEAL, AMBER]
plt.rcParams.update(
    {
        "font.family": FONT,
        "axes.unicode_minus": False,
        "font.size": 12,
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.edgecolor": "#9BAEBB",
        "axes.axisbelow": True,
        "axes.grid": True,
        "grid.color": "#E5ECEF",
        "legend.frameon": False,
        "savefig.facecolor": "white",
    }
)


def page(title, note):
    f = plt.figure(figsize=(11, 6.4))
    f.text(0.065, 0.907, title, fontsize=22, weight="bold")
    f.text(0.065, 0.849, note, fontsize=12, color="#486477")
    return f


def finish(f, name, source, folder=FIG):
    f.text(0.065, 0.034, source, fontsize=10, color="#486477")
    f.savefig(folder / (name + ".png"), dpi=300)
    f.savefig(ROOT / ".cache" / (name + ".png"), dpi=80)
    plt.close(f)


def main():
    s = pd.read_csv(OUT / "samples.csv", parse_dates=["date"])
    x = pd.read_csv(OUT / "weekly_integrated.csv", parse_dates=["issue_at"])
    d = pd.read_csv(OUT / "alerts_daily.csv", parse_dates=["date"])
    f = page(
        "세 지점의 고농도 관측 비율은 해마다 달랐다",
        "점은 각 연도의 유효 채수 중 1만 세포/mL 이상인 비율이다. 숫자는 유효 채수 건수다.",
    )
    ax = f.add_axes([0.12, 0.215, 0.81, 0.50])
    by = pd.read_csv(TABLE / "by_year.csv")
    for i, (site, c) in enumerate(zip(SITES, PALETTE)):
        b = by[by.site == site]
        xx = b.year + (i - 1) * 0.17
        ax.plot(xx, 100 * b.high_share, marker=["o", "s", "^"][i], ms=6, lw=2, color=c, label=site)
    ax.set(xticks=range(2017, 2027), ylabel="고농도 채수 비율 (%)", ylim=(-3, 75))
    ax.legend(ncols=3, loc="lower left", bbox_to_anchor=(0, 1))
    for i, (site, c) in enumerate(zip(SITES, PALETTE)):
        ax.text(
            -0.04,
            -0.155 - i * 0.061,
            site,
            transform=ax.transAxes,
            ha="right",
            color=c,
            fontsize=10,
        )
        for r in by[by.site == site].itertuples():
            ax.text(
                r.year,
                -0.155 - i * 0.061,
                str(r.n),
                transform=ax.get_xaxis_transform(),
                ha="center",
                color=c,
                fontsize=10,
            )
    finish(
        f,
        "01_year",
        "금강유역환경청 조류현황  |  2017.05–2026.12  |  최초 게시 판본 기준 · 조사 시기와 빈도는 해마다 다름",
    )
    f = page(
        "채수 공백은 겨울과 봄에 집중된다",
        "월요일별로 5~9일 뒤의 유효 채수값을 찾았다. 각 칸은 해당 월에 정답이 있는 지점·주의 비율이다.",
    )
    a = x[x.issue_at.dt.year >= 2017]
    m = (
        a.target_cells.notna().groupby([a.issue_at.dt.year, a.issue_at.dt.month]).mean().unstack()
        * 100
    )
    ax = f.add_axes([0.12, 0.17, 0.78, 0.60])
    ax.grid(False)
    ax.imshow(
        m,
        cmap=colors.LinearSegmentedColormap.from_list("sea", ["#eff4f7", "#7BC5BE", "#005F69"]),
        vmin=0,
        vmax=100,
        aspect="auto",
    )
    ax.set_xticks(range(12), [f"{k}월" for k in m.columns])
    ax.set_yticks(range(len(m)), m.index)
    for (i, j), v in np.ndenumerate(m.to_numpy()):
        ax.text(
            j,
            i,
            f"{v:.0f}",
            ha="center",
            va="center",
            color="white" if v >= 68 else INK,
            fontsize=10,
        )
    finish(
        f,
        "02_coverage",
        "금강유역환경청 조류현황  |  기준일 2017.01–2026.12.14  |  단위 % · 0은 정답을 찾지 못했다는 뜻",
    )
    f = page(
        "1만 세포/mL 이상 관측은 회남에서 가장 잦았다",
        "점선은 단일 시료 분류 기준이다. 발령 단계는 별도 이력에서 확인한다.",
    )
    ax = f.add_axes([0.135, 0.22, 0.8, 0.54])
    rng = np.random.default_rng(13)
    for i, (name, c) in enumerate(zip(SITES, PALETTE)):
        a = s.loc[s.site == name, "cells"].dropna()
        ax.scatter(
            i + rng.uniform(-0.20, 0.20, len(a)),
            np.log10(a + 1),
            color=c,
            s=16,
            alpha=0.46,
            linewidth=0,
        )
        y = np.log10(a.median() + 1)
        ax.plot([i - 0.24, i + 0.24], [y, y], lw=3, color=INK)
        ax.text(i, 5.75, f"{(a >= 10000).sum()} / {len(a)}건", ha="center", weight="bold", color=c)
    for v in [1000, 10000]:
        ax.axhline(np.log10(v + 1), ls="--", lw=1.5, color=INK)
    ticks = [0, 10, 100, 1000, 10000, 100000]
    ax.set_yticks(np.log10(np.array(ticks) + 1), [f"{n:,}" for n in ticks])
    ax.set(
        xticks=[0, 1, 2],
        xticklabels=SITES,
        ylabel="세포수 (세포/mL · 로그 눈금)",
        ylim=(-0.2, 6.1),
        xlim=(-0.55, 2.55),
    )
    finish(
        f,
        "03_distribution",
        "금강유역환경청  |  2017.05–2026.12  |  점 1개당 채수 1건 · 가로 실선은 중앙값 · 세로 위치는 log10(1+세포수)",
    )
    f = page(
        "발령 단계는 한 번의 채수값과 다를 수 있다",
        "같은 채수일의 종료 시점에 복원한 공식 단계와 유효 세포수 852건을 대조했다.",
    )
    ax = f.add_axes([0.245, 0.235, 0.635, 0.5])
    a = pd.read_csv(TABLE / "sample_vs_stage.csv", index_col=0).to_numpy()
    ax.grid(False)
    ax.imshow(np.log1p(a), cmap="Blues", aspect="auto")
    ax.set_xticks(range(3), ["미발령", "관심", "경계 이상"])
    ax.set_yticks(range(3), ["1천 미만", "1천 이상~1만 미만", "1만 이상"])
    ax.set(xlabel="해당일 종료 시점의 단계", ylabel="단일 채수 (세포/mL)")
    for (i, j), v in np.ndenumerate(a):
        ax.text(
            j,
            i,
            f"{v:,}건",
            fontsize=17,
            ha="center",
            va="center",
            weight="bold",
            color="white" if v >= 50 else INK,
        )
    finish(
        f,
        "04_state",
        "금강유역환경청 조류현황·보도자료 및 조류경보제 운영 매뉴얼  |  2017.05–2026.12  |  색은 건수의 로그값",
    )
    f = page(
        "다음 주 세포수와 가장 밀접한 변수는 최근 세포수였다",
        "직전 공개 채수의 경과일이 14일 이내인 621개 지점·주에서 계산했다. 주별 공통 수문값은 반복된다.",
    )
    ax = f.add_axes([0.179, 0.17, 0.695, 0.61])
    names = [
        "target_log",
        "last_log",
        "water_temp_last",
        "air_temp_7d",
        "dam_rain_7d",
        "inflow_7d",
        "outflow_7d",
        "level_last",
    ]
    labs = ["목표 농도", "최근 농도", "수온", "기온", "댐 강우", "유입", "방류", "수위"]
    a = pd.read_csv(TABLE / "spearman.csv", index_col=0).loc[names, names].values
    ax.grid(False)
    im = ax.imshow(a, cmap="RdBu", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(8), labs, fontsize=10)
    ax.set_yticks(range(8), labs, fontsize=11)
    for (i, j), v in np.ndenumerate(a):
        ax.text(
            j,
            i,
            f"{v:.2f}",
            ha="center",
            va="center",
            color="white" if abs(v) > 0.58 else INK,
            fontsize=10,
        )
    f.colorbar(im, cax=f.add_axes([0.894, 0.17, 0.014, 0.61]), ticks=[-1, -0.5, 0, 0.5, 1])
    finish(
        f,
        "05_correlation",
        "금강유역환경청 · 기상청 · K-water  |  2017–2026  |  Spearman 순위상관 · 항목별 618~621쌍 · 단위 없음",
    )
    f = page(
        "최근 구간을 유지한 기준선이 개발 구간에서 가장 앞섰다",
        "같은 170개 지점·주를 비교했다. 학습은 2017~2022년, 개발 평가는 2023~2024년이다.",
    )
    ax = f.add_axes([0.245, 0.21, 0.655, 0.50])
    a = (
        pd.read_csv(TABLE / "baseline_summary.csv")
        .query('subset=="all"')
        .set_index("model")
        .loc[["B0", "B1", "B2", "separate"]]
    )
    for i, (key, label, c) in enumerate(
        [("macro_f1", "지점 평균 macro-F1", TEAL), ("high_recall", "지점 평균 고농도 재현율", BLUE)]
    ):
        bars = ax.barh(np.arange(4) + i * 0.33, a[key], height=0.28, color=c, label=label)
        ax.bar_label(bars, fmt="%.3f", padding=6, fontsize=11)
    ax.set_yticks(
        np.arange(4) + 0.165,
        ["최근 구간 유지", "계절·지점", "계절·지점 + 최근값", "최근값 포함 지점별 모형"],
    )
    ax.set(xlim=(0, 0.76), xlabel="점수 (0~1, 높을수록 우수)")
    ax.invert_yaxis()
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.03), ncols=2, fontsize=11)
    finish(
        f,
        "06_baselines",
        "금강유역환경청 조류현황  |  1만 세포/mL 이상 31건 · 지점별 점수의 단순평균 · 최종 시험 전 탐색",
    )
    f = page(
        "경보가 길었던 해에도 세 수역의 단계가 달랐다",
        "색은 각 지점의 일별 상태다. 매뉴얼의 구간과 2025~2026년 금강청 발령문을 연결했다.",
    )
    for i, name in enumerate(SITES):
        ax = f.add_axes([0.09 + i * 0.30, 0.195, 0.265, 0.54])
        sub = d[d.site == name]
        a = np.full((11, 366), np.nan)
        for row in sub.itertuples():
            a[
                row.date.year - 2016, pd.Timestamp(2024, row.date.month, row.date.day).dayofyear - 1
            ] = row.stage
        ax.grid(False)
        ax.imshow(
            a[:, 182:366],
            aspect="auto",
            cmap=colors.ListedColormap(["#EDF2F5", "#50B7A7", AMBER]),
            vmin=0,
            vmax=2,
            interpolation="nearest",
        )
        ax.set_title(name, fontsize=14)
        ax.set_yticks(range(11), range(2016, 2027) if i == 0 else [])
        ax.set_xticks(
            [0, 31, 62, 92, 123, 153], ["7월", "8월", "9월", "10월", "11월", "12월"], fontsize=9
        )
    for i, (lab, c) in enumerate(
        zip(["미발령", "관심", "경계 이상"], ["#6B8190", "#299D90", AMBER])
    ):
        f.text(0.34 + 0.135 * i, 0.107, "■ " + lab, color=c, fontsize=11, weight="bold")
    finish(
        f,
        "07_calendar",
        "운영 매뉴얼 표 1 · 금강유역환경청 보도자료  |  각 연도 7~12월 · 2026.12.16 이후는 흰색",
    )
    f = page(
        "세 경보 지점의 위치와 고농도 관측 비율",
        "원 크기는 동일하다. 오른쪽 값은 해당 지점 채수 중 1만 세포/mL 이상인 비율이다.",
    )
    ax = f.add_axes([0.12, 0.22, 0.48, 0.53])
    a = pd.read_csv(META / "site_mapping.csv").merge(
        pd.read_csv(TABLE / "by_site.csv"), left_on="site_id", right_on="site"
    )
    for i, r in enumerate(a.itertuples()):
        ax.scatter(r.lon, r.lat, s=145, color=PALETTE[i], edgecolor="white", zorder=3)
        ax.annotate(r.site, (r.lon, r.lat), xytext=(10, 5), textcoords="offset points")
        f.text(
            0.65,
            0.655 - i * 0.155,
            f"{r.site}   {r.high_share:.1%}",
            color=PALETTE[i],
            fontsize=17,
            weight="bold",
        )
        f.text(0.65, 0.605 - i * 0.155, f"{r.g_code}  ·  {r.high_n} / {r.n}건", fontsize=11)
    ax.set(
        xlim=(127.423, 127.626),
        ylim=(36.35, 36.54),
        xlabel="동경 (°)",
        ylabel="북위 (°)",
        aspect=1 / np.cos(np.deg2rad(36.44)),
    )
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:.2f}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:.2f}"))
    finish(
        f,
        "sites",
        "운영 매뉴얼 25면 · 금강청 2017.05–2026.12  |  경위도 상대 위치 · 측지계 미확인 · 호안·취수 경계 생략",
        MAP,
    )
    log("그래프 7종과 위치도 1종 저장, %s", FONT)


if __name__ == "__main__":
    main()
