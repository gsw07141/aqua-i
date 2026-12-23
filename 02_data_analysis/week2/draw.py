"""공유용 그림은 모형별·연도별 집계표에서 생성한다."""

import os
import warnings

import pandas as pd
from panel import LOCAL, OUT, ROOT

os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/mpl"))
import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

INK = "#112F46"
MUTED = "#425E70"
TEAL = "#006D65"
CLAY = "#A8451D"
SOFT = "#DAE6EA"
BORDER = "#D3E1E5"
FONT = next(
    f
    for f in ["NanumGothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK KR"]
    if f in font_manager.get_font_names()
)
mpl.rcParams.update(
    {
        "font.family": FONT,
        "font.size": 12,
        "axes.unicode_minus": False,
        "svg.fonttype": "path",
        "svg.hashsalt": "aqua-i-week2",
    }
)
warnings.filterwarnings("error", message="Glyph .* missing from font.*")
NAMES = {
    "hold": "현재 단계 유지",
    "recent": "로지스틱 회귀",
    "XGB_water": "XGBoost",
    "LGB_water": "LightGBM",
    "XGB_weighted": "가중 XGBoost",
    "LGB_weighted": "가중 LightGBM",
}
VARS = {
    "state_asof": "현재 공식 단계",
    "log_cells": "최근 세포수 (로그)",
    "cells_age_days": "채수 후 경과일",
    "water_temp_age_days": "수온 관측 경과일",
    "water_temp_last": "최근 수온",
    "water_temp_mean2": "최근 두 번의 평균 수온",
    "season_sin": "연중 주기 (사인)",
    "season_cos": "연중 주기 (코사인)",
    "site_m": "문의",
    "site_c": "추동",
    "site_h": "회남",
}


def text(ax, x, y, s, size=12, color=INK, weight="normal", align="left"):
    return ax.text(x, y, s, ha=align, va="center", color=color, weight=weight, fontsize=size)


def rect(ax, x, y, w, h, color):
    ax.add_patch(Rectangle((x, y - h / 2), w, h, color=color, lw=0))


def start(section, title, detail):
    f = plt.figure(figsize=(13.2, 7.35), facecolor="white")
    ax = f.add_axes([0, 0, 1, 1], xlim=(0, 1), ylim=(0, 1))
    ax.set_axis_off()
    text(ax, 0.055, 0.935, "AQUA-I     /     2주차     /     " + section, 11, TEAL, "bold")
    text(ax, 0.945, 0.935, "2022–2025    ·    연도별 순차 검증", 11, MUTED, align="right")
    text(ax, 0.053, 0.85, title, 21, INK, "bold")
    text(ax, 0.055, 0.78, detail, 12.5, MUTED)
    rect(ax, 0.055, 0.732, 0.89, 0.002, BORDER)
    return f, ax


def finish(f, ax, name, note, caption):
    rect(ax, 0.055, 0.151, 0.89, 0.002, BORDER)
    text(ax, 0.055, 0.104, note, 11, MUTED)
    text(ax, 0.055, 0.054, caption, 10, MUTED)
    f.canvas.draw()
    for t in ax.texts:
        box = t.get_window_extent(f.canvas.get_renderer())
        assert box.x0 >= 0 and box.x1 <= f.bbox.width and box.y0 > 0 and box.y1 < f.bbox.height, (
            t.get_text()
        )
    svg = OUT / (name + ".svg")
    f.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(s.rstrip() for s in svg.read_text().splitlines()) + "\n")
    for ext, dpi in [(".png", 300), ("_preview.png", 100)]:
        f.savefig(LOCAL / (name + ext), dpi=dpi)
    plt.close(f)


def compare(frame, task):
    stage = task == "stage"
    focus = frame[(frame.task == task) & frame.event.eq("up" if stage else "high")].set_index(
        "model"
    )
    first = focus.loc["hold"]
    if stage:
        section = "공식 경보 3단계"
        title = f"현재 단계 유지 예측의 정확도는 {first.accuracy:.1%}였지만 상향 {int(first.positive)}건을 모두 놓쳤습니다"
        detail = "문의·추동·회남의 624개 지점·주에서 일주일 뒤 단계를 예측했습니다. 예상 단계가 현재보다 높으면 상향 예측입니다."
        note = "지점 평균 macro-F1은 세 단계의 F1을 지점별로 평균한 뒤 문의·추동·회남에 같은 비중을 준 값입니다."
        cap = "기존 발령 이력을 복원한 사후 비교입니다. 가중 모형은 훈련에서 드물었던 단계에 큰 가중치를 적용했습니다."
    else:
        section = "실측 세포수 3구간"
        title = "가중 XGBoost는 고농도 신규 진입 13건 중 4건을 찾았습니다"
        detail = "현황표 기준 296개 지점·주에서 세포수를 예측했습니다. 연속 두 주에 1만 세포/mL 미만에서 이상으로 바뀐 경우를 셌습니다."
        note = "오탐은 실측이 1만 세포/mL 미만인 248건 중 고농도로 예측한 횟수입니다. 실제 고농도 48건에는 이전 주부터 지속된 경우도 포함됩니다."
        cap = "가중 XGBoost의 진입 적중은 2022년 0/1건, 2023년 0/3건, 2024년 1/5건, 2025년 3/4건입니다. 2025년의 관측 범위는 지점별 17주입니다."
    f, ax = start(section, title, detail)
    text(ax, 0.055, 0.672, "예측 방법", 11, MUTED, "bold")
    text(ax, 0.299, 0.672, "macro-F1", 11, MUTED, "bold", "center")
    text(ax, 0.390, 0.672, ("상향" if stage else "신규 진입") + " 적중", 11, TEAL, "bold")
    text(ax, 0.742, 0.672, ("상향" if stage else "고농도") + " 오탐", 11, CLAY, "bold")
    maxfp = 25
    for i, (model, name) in enumerate(NAMES.items()):
        r = focus.loc[model]
        y = 0.60 - i * 0.078
        if model == "hold" and not stage:
            name = "직전 구간 유지"
        if model == "hold" or (not stage and model == "XGB_weighted"):
            rect(ax, 0.044, y, 0.912, 0.069, "#F1F6F7")
        text(ax, 0.055, y, name, 12.5, INK, "bold")
        text(ax, 0.299, y, f"{r.site_macro:.3f}", 12.5, INK, "normal", "center")
        rect(ax, 0.390, y, 0.212, 0.026, SOFT)
        rect(ax, 0.390, y, 0.212 * r.entry_hit / r.entry, 0.026, TEAL)
        text(ax, 0.680, y, f"{r.entry_hit:.0f} / {r.entry:.0f}", 12.3, TEAL, "bold", "right")
        rect(ax, 0.742, y, 0.152, 0.026, "#F6E9DF")
        rect(ax, 0.742, y, 0.152 * r.FP / maxfp, 0.026, CLAY)
        text(ax, 0.945, y, f"{r.FP:.0f}건", 12, CLAY, "bold", "right")
    finish(f, ax, task, note, cap)


def transitions(byyear):
    data = byyear[byyear.task.eq("up")].set_index(["model", "year"])
    f, ax = start(
        "경보 상향 이진 분류",
        "가중치를 적용한 두 트리 모형은 상향 적중과 오탐이 함께 늘었습니다",
        "미발령에서 관심, 관심에서 경계 이상으로 바뀌는지를 따로 학습했습니다. 각 칸은 맞힌 상향 건수와 실제 상향 건수입니다.",
    )
    cm = LinearSegmentedColormap.from_list("hit", ["#F0F5F6", TEAL])
    xs = [0.295, 0.411, 0.527, 0.643, 0.765, 0.895]
    for x, tag in zip(xs, ["2022", "2023", "2024", "2025", "전체 적중", "전체 오탐"], strict=True):
        text(ax, x, 0.67, tag, 11, CLAY if tag == "전체 오탐" else MUTED, "bold", "center")
    text(ax, 0.055, 0.67, "예측 방법", 11, MUTED, "bold")
    for i, (model, name) in enumerate(list(NAMES.items())[1:]):
        y = 0.585 - 0.091 * i
        text(ax, 0.055, y, name, 12.5, INK, "bold")
        g = data.loc[model].loc[["2022", "2023", "2024", "2025"]]
        for j, r in enumerate(g.itertuples()):
            ratio = r.TP / r.positive
            rect(ax, xs[j] - 0.055, y, 0.11, 0.081, cm(float(ratio)))
            text(
                ax,
                xs[j],
                y,
                f"{r.TP} / {r.positive}",
                12.5,
                "white" if ratio >= 0.6 else INK,
                "bold",
                "center",
            )
        text(ax, xs[4], y, f"{g.TP.sum()} / {g.positive.sum()}", 13, TEAL, "bold", "center")
        text(ax, xs[5], y, f"{g.FP.sum()}건", 13, CLAY, "bold", "center")
    finish(
        f,
        ax,
        "up",
        "분류 문턱은 0.5로 고정했습니다. 실제 상향은 624개 지점·주 중 21건이고, 오탐은 실제 상향이 없었던 603건에서 세었습니다.",
        "상향이 발생한 발행일은 17개입니다. 평가 기간에 오탐이 0건이어도 새로운 기간에 같은 결과를 보장할 수 없습니다.",
    )


def explanation(df):
    s = df[(df.task == "up") & df.model.eq("XGB_water")]
    total = s[s.span.eq("all")].sort_values("rank").head(6)
    pivot = s.pivot(index="feature", columns="span", values="mean_abs_shap")
    f, ax = start(
        "변수별 기여도  /  SHAP",
        "경보 상향 점수에 가장 크게 기여한 변수는 최근 세포수였습니다",
        "상향 전용 XGBoost에서 변수별 SHAP 절댓값을 평균했습니다. 왼쪽은 전체 평균이며 오른쪽은 평가 연도별 평균입니다.",
    )
    text(ax, 0.055, 0.67, "입력 변수", 11, MUTED, "bold")
    text(ax, 0.276, 0.67, "전체 평균 |SHAP|", 11, TEAL, "bold")
    for j in range(4):
        text(ax, 0.642 + j * 0.092, 0.67, str(2022 + j), 11, MUTED, "bold", "center")
    cmap = LinearSegmentedColormap.from_list("shap", ["#F1F6F8", "#1D526C"])
    maxval = pivot.to_numpy().max()
    for i, r in enumerate(total.itertuples()):
        y = 0.598 - 0.078 * i
        text(ax, 0.055, y, VARS[r.feature], 12, INK, "bold" if i < 2 else "normal")
        rect(
            ax,
            0.276,
            y,
            0.225 * r.mean_abs_shap / total.mean_abs_shap.max(),
            0.031,
            TEAL if i < 2 else "#588E91",
        )
        text(ax, 0.568, y, f"{r.mean_abs_shap:.3f}", 12, TEAL, "bold", "right")
        for j in range(4):
            x = 0.642 + j * 0.092
            val = pivot.at[r.feature, str(2022 + j)]
            rect(ax, x - 0.043, y, 0.086, 0.069, cmap(float(val / maxval)))
            text(
                ax,
                x,
                y,
                f"{val:.2f}",
                11.7,
                "white" if val / maxval > 0.62 else INK,
                align="center",
            )
    finish(
        f,
        ax,
        "shap",
        "현재 단계가 미발령 또는 관심인 574건에서 상위 6개 변수를 표시했습니다. 수치는 확률 변환 전 모형 점수에 대한 기여 크기입니다.",
        "계절 사인과 코사인은 한 해의 시기를 나타냅니다. 절댓값 평균으로 영향의 방향이나 인과관계를 판단할 수 없습니다.",
    )


def run():
    data = pd.read_csv(OUT / "scores.csv")
    compare(data, "stage")
    compare(data, "cells")
    transitions(pd.read_csv(OUT / "by_year.csv"))
    explanation(pd.read_csv(OUT / "shap_summary.csv"))


if __name__ == "__main__":
    run()
