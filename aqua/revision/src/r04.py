import numpy as np
import pandas as pd
from scipy.stats import rankdata
from core import KEY, DIRS, readpanel, write, md, table, check
from panel import weekly
from s04 import design, corr, VARS, blocks
from paths import local, P


def run(out):
    w = weekly(context=True).merge(
        readpanel(local(2) / "eligibility.csv")[KEY + ["count_hold", "day7_ok"]],
        on=KEY,
        validate="1:1",
    )
    a = w[w.freshpair].dropna(subset=VARS)
    check(
        len(a) == 567 and a.issue_at.nunique() == 192 and a.year.max() == 2025,
        "통계 표본",
    )
    rows = []
    for label, d in [
        ("전체", a),
        ("보류값 제외", a[~a.count_hold]),
        ("2017~2021", a[a.year.lt(2022)]),
        ("2022~2025", a[a.year.ge(2022)]),
        ("7일 일치", a[a.day7_ok]),
        ("7일 및 보류값 제외", a[a.day7_ok & ~a.count_hold]),
    ]:
        x = design(d)
        y = d[VARS].to_numpy()
        f = corr(y, x)
        extra = rankdata(d[["cells_last", "cells_age_days"]].to_numpy(), axis=0)
        temp = corr(y[:, [0, 2]], np.c_[x, extra])[0]
        rows.append([label, len(d), d.issue_at.nunique(), *f, temp])
    result = pd.DataFrame(
        rows, columns=["slice", "n", "mondays", *VARS[1:], "temp_plus_cells_age"]
    )
    table(result, out / "sensitivity.csv")
    check(
        np.allclose(
            result.iloc[0, 3:-1].astype(float),
            pd.read_csv(DIRS[4] / "rank_associations.csv").adjusted,
        ),
        "기존 표 재계산",
    )
    check(
        result.n.iloc[1] == 559
        and np.isclose(result.cells_last.iloc[1], 0.452, atol=0.001),
        "연차 표식 제외",
    )
    v = []
    for b in (4, 8):
        sampled = np.array(list(blocks(a, b, P["resamples"])))
        diff = sampled[:, -1] - sampled[:, -2]
        check(np.isfinite(diff).all(), "유입량 짝 비교")
        v.append(
            [
                b,
                len(diff),
                result.inflow_7d_prev.iloc[0] - result.inflow_7d.iloc[0],
                *np.quantile(diff, [0.025, 0.975]),
            ]
        )
    df = pd.DataFrame(
        v, columns=["block_weeks", "valid", "prior_minus_recent", "low", "high"]
    )
    table(df, out / "paired_inflow.csv")
    q = df.iloc[-1]
    show = result[
        [
            "slice",
            "n",
            "mondays",
            "cells_last",
            "water_temp_last",
            "temp_plus_cells_age",
        ]
    ].round(3)
    show.columns = [
        "범위",
        "지점·주",
        "발행일",
        "세포수",
        "수온",
        "최근 세포수·경과일 추가 보정 수온",
    ]
    write(
        out / "README.md",
        f"""# 04 · 최근 세포수와 약 7일 뒤 농도의 관계

[기존 분석](../../04_statistics/README.md)과 같은 567건에서 변수별 순위를 지점·연도·월에 각각 회귀하고 잔차 상관을 구했다. 마지막 열에는 최근 세포수와 채수 경과일의 순위도 넣었다. 외부 자료나 시험 연도의 정답은 변수 선택에 쓰지 않았다.

{md(show)}

[표본별 결과](sensitivity.csv)에서 연차 보류 표식을 뺀 뒤에도 최근 세포수의 관계가 남는다. 수온은 최근 자료에서 세포수와 경과일까지 고려하면 상관이 {result.temp_plus_cells_age.iloc[3]:.3f}이다. 수온 자체의 생태학적 역할은 이 비교로 판단할 수 없다.

유입량은 발행 15~9일 전과 8~2일 전의 보정 상관 차이가 {q.prior_minus_recent:.3f}였다. [같은 표본에서 두 시차를 함께 재계산한 결과](paired_inflow.csv)는 8주 블록 1,500회에서 2.5~97.5백분위 {q.low:.3f}~{q.high:.3f}다. 같은 날의 지점들을 묶어 달력상 빈 주를 포함해 이동블록을 뽑았다. 지점에 반복된 댐 수치, 여러 시차 탐색, 공표 시점 미확인의 한계가 있어 탐색에만 사용했다. 예측 기여는 06에서 공지에 기재된 수온을 같은 학습·평가 행에 넣고 빼서 따로 확인한다.""",
    )
    return dict(
        n=len(a),
        retained=len(a) - int(a.count_hold.sum()),
        paired_repetitions=P["resamples"],
        adjusted_temp=round(float(result.temp_plus_cells_age.iloc[3]), 4),
    )
