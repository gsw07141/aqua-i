"""Decision burdens, event timing and a separate frozen, non-deploying pilot."""

import tempfile
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import numpy as np
from core import check, KEY, SITES, DIRS, CACHE, sha, load, table, dump, write, md
from paths import R, local
from policy import queue, repeats, workload, ranks, lead
from panel import weekly
from prospective import (
    KST,
    REQUIRED,
    TRUTH,
    make_record,
    reopen,
    store_record,
    validate_observation,
    outputs,
)
from reconstruct import hwp_fields


def current_sample():
    # Extract only the latest dated sample from the held-out post-cutoff bulletin.
    supp = load(DIRS[1] / "supplement.json")
    path = CACHE / "1918190.hwpx"
    check(sha(path) == supp["sha256"], "12월 별도 공지")
    items = ["".join(s.split()) for s in hwp_fields(path) if s.strip()]
    info = pd.read_csv(local(1) / "notices.csv").sort_values("effective")
    rows = []
    for site in SITES:
        state = info[info.site.eq(site)].iloc[-1]
        ix = items.index("2026.12.21.", items.index(site))
        check(
            not any(item in SITES for item in items[items.index(site) + 1 : ix]),
            "공지만의 지점 대응",
        )
        cell = int(items[ix + 3].split("(")[0].replace(",", ""))
        rows.append(
            [
                site,
                state.stage,
                state.registered,
                state.board_id,
                "2026-12-21",
                supp["published"],
                cell,
                supp["board"],
            ]
        )
    return pd.DataFrame(rows, columns=REQUIRED)


def pilot_checks(d, out):
    for date, g in d.groupby("issue_at"):
        keep = outputs(
            g[KEY + ["state_asof", "cells_last", "cells_age_days"]].assign(
                fresh=~g.defer
            )
        )
        for p in keep:
            x = g[g.site_id.eq(p["site"])].iloc[0]
            check(p["deferred"] == x.defer, "가용성")
            if x.defer:
                check(
                    p["rf_signal"] is None
                    and p["lgb_band"] is None
                    and p["rule_up"] is None,
                    "보류 주 신호 차단",
                )
            else:
                check(
                    p["rule_up"] == x.simple
                    and p["rf_signal"] == x.rise
                    and p["lgb_band"] == x.cells,
                    "과거 재생 일치",
                )
                check(
                    np.isclose(p["rf_score"], x.rise_score)
                    and np.isclose(p["lgb_high_score"], x.band_high),
                    "고정 점수",
                )
    sample = current_sample()
    table(sample, local(8) / "first_pilot_input.csv")
    blob = (local(8) / "first_pilot_input.csv").read_bytes()
    when = "2027-01-04"
    dt = datetime(2027, 1, 4, tzinfo=KST)
    at = dt - timedelta(minutes=10)
    simulated = make_record(when, blob, at)
    check(simulated["group"] == "monday", "모의 발행 시간")
    trial = make_record(when, blob, dt - timedelta(days=2))
    check(trial["group"] == "early", "사전 확인 표시")
    synthetic = (
        pd.DataFrame(
            [
                [s, 0, "2027-01-11", "simulation", "", "", "", "", "미확인"]
                for s in SITES
            ],
            columns=TRUTH,
        )
        .to_csv(index=False)
        .encode()
    )
    observed = validate_observation(simulated, synthetic, dt + timedelta(days=12))
    check(
        all(z["actual_high"] is None for z in observed["comparisons"]),
        "미확인 관측 유지",
    )
    rejected = []

    def reject(tag, func):
        try:
            func()
        except (ValueError, FileExistsError):
            rejected.append(tag)
        else:
            raise ValueError("유효성 검사 누락 " + tag)

    reject("기준일 경과", lambda: make_record(when, blob, dt))
    reject(
        "정답 열 포함",
        lambda: make_record(
            when, sample.assign(actual_up=0).to_csv(index=False).encode(), at
        ),
    )
    reject(
        "미래 게시",
        lambda: make_record(
            when, sample.assign(published=when).to_csv(index=False).encode(), at
        ),
    )
    reject(
        "중복 지점",
        lambda: make_record(
            when, sample.assign(site_id="문의").to_csv(index=False).encode(), at
        ),
    )
    reject(
        "미종료 창",
        lambda: validate_observation(simulated, synthetic, dt + timedelta(days=9)),
    )
    reject(
        "예행 기록 채점",
        lambda: validate_observation(trial, synthetic, dt + timedelta(days=12)),
    )
    with tempfile.TemporaryDirectory(dir=R / ".local") as tmp:
        file = Path(tmp) / "simulated.json"
        store_record(file, simulated)
        check(reopen(file) == simulated, "파일 대조")
        reject("주차 덮어쓰기", lambda: store_record(file, simulated))
        file.write_text(file.read_text().replace("2027-01-04", "2027-02-01"))
        reject("저장 후 변경", lambda: reopen(file))
    dump(
        out / "pilot_checks.json",
        dict(
            weeks=49,
            original_rows=len(d),
            guard_checks=rejected,
            simulation_only=True,
            implementation=sha(R / "shadow/record.py"),
        ),
    )
    return rejected


def run(out):
    first = queue()
    # Keep outcome columns out of queue() and the shadow predictors.
    d = first.merge(
        weekly("test")[
            KEY + ["up", "warn", "target_cells", "above", "notice_hours"]
        ].rename(columns={"up": "up_actual"}),
        on=KEY,
        validate="1:1",
    )
    work = workload(d, out)
    rank = ranks(d, out)
    rep = repeats(d, out)
    lead(d, out)
    tests = pilot_checks(first, out)
    check(rep.query("method=='rise'").longest.tolist() == [8, 6], "연속 오탐")
    summary = rank[rank.method.isin(["display", "latest", "rule", "model_high"])][
        [
            "task",
            "method",
            "k",
            "weeks",
            "positive",
            "hits_min",
            "hits_max",
            "week_hits_min",
            "week_hits_max",
        ]
    ].copy()
    check(
        summary[summary.method.eq("display")].hits_min.tolist() == [3, 4, 6, 6]
        and summary[summary.method.eq("display")].hits_max.tolist() == [4, 5, 8, 8],
        "고정 순위",
    )
    summary.columns = [
        "목표",
        "점검 순서",
        "한도",
        "평가 주",
        "실제 건",
        "적중 최소",
        "최대",
        "적중 주 최소",
        "최대",
    ]
    # Unit-free workload scenarios, never presented as measured costs.
    burdens = []
    summary_table = pd.read_csv(out.parent / "07_evaluation/classification.csv")
    for task in ["up", "cells"]:
        shown = summary_table[
            (summary_table.task == task) & (summary_table.scope == "shown")
        ]
        first = shown[shown.method.eq("model")].iloc[0]
        baseline = shown[shown.method.ne("model")].iloc[0]
        fn0, fp0, fn1, fp1 = first.fn, first.fp, baseline.fn, baseline.fp
        for ratio in [0.5, 1, 1.5, 2, 5, 10]:
            burdens.append(
                dict(
                    task=task,
                    miss_to_fp=ratio,
                    model=fn0 * ratio + fp0,
                    reference=fn1 * ratio + fp1,
                    delta=(fn0 - fn1) * ratio + fp0 - fp1,
                )
            )
    table(pd.DataFrame(burdens), out / "burden_scenarios.csv")
    write(
        out / "README.md",
        f"""# 08 · 공식 공지를 먼저 확인하고, 점검 대상과 순서를 분리한다

**공식 공지는 전 지점에서 계속 확인한다.** 미발령 중 추가 검토의 기본 비교안은 14일 이내 공개 농도 구간이 현재 공식 단계를 넘는 규칙이다. 경계 미만에서 공식 상향을 확인하기 위한 연구용 신호다. 감독 기관의 실제 발령이나 시설 운전 지시로 사용하지 않는다.

## 업무 범위

{md(work)}

[2026년 지점·주 집계](workload.csv). 기존 발령 52건, 모델 신호 28건, 중복 25건으로 합계 55건이다. 발령 또는 단순 규칙도 55건이며 두 집합을 지점·발행일로 대조한 차이는 0건이다. 추가된 미발령 3건은 모두 실제 상향이다. 보류 사유 87건 중 9건이 발령 중이다. 사유까지 모두 확인하는 가정에서는 총 133건이다. 이 숫자는 근무 시간이나 실제 부서 업무 건수가 아니다.

[반복 오탐](repeated_false_positives.csv)은 결측·보류·정상 판정에서 끊었다. 상향 모델 오탐은 문의에서 8월 10일~9월 28일 8주, 추동에서 8월 10일~9월 14일 6주 연속이었다. 추동의 9월 21일 실제 상향까지 이어진 예측 중 앞 주의 신호들은 당시 목표에서 오탐이었다. 같은 사건을 먼저 맞힌 것으로 바꾸지 않는다.

[준비 시간 가정](lead_requirement.csv)에서 24시간 이상이 필요하면 두 방법 모두 상향 5건 중 필요한 여유를 준 건은 0건이다. 실제 첫 열람·처리 시간은 미측정이다. [가상 부담](burden_scenarios.csv)은 표시·평가 가능 표본에서 오탐 1건을 1단위로 두었다. 상향은 적중이 같아 RF 오탐 부담이 13단위 더 크다. 고농도는 미탐 2건을 줄이고 오탐 3건이 늘어, 미탐 부담이 오탐의 1.5배일 때 같은 값이다. 지역·기간별 차이와 반복 확인 비용을 포함하지 않은 가정이다.

## 주당 추가 확인 가능한 지점이 한두 곳인 경우

{md(summary)}

[전체 방법 비교](priority.csv). display는 기존 화면의 상향·고농도·발령 순서와 상향 점수, latest는 최근 세포수, rule은 단순 상향 규칙, model_high는 모델의 고농도 점수다. 점수순은 내림차순이다. 순위는 결과를 쓰지 않고 먼저 정했다. 모든 지점이 표시된 20주 중 7주가 공동 1위다. 동점 경계에서 가능한 선택을 열거한 최솟값과 최댓값이다. 세 지점 모두 채수 정답이 있는 17주만 고농도 비교에 썼다. 날짜 하나에서 둘 이상 적중할 수 있어 지점·주와 적중한 주를 분리했다.

**상향 탐지가 목적**이면 화면 순서와 단순 규칙의 범위가 같았다. **고농도 탐지가 목적**이면 한 곳을 볼 때 최근 세포수 순으로 16건 중 10건을 잡아 기존 순서 6~8건보다 많았다. 두 곳을 볼 때는 14건과 6~8건이다. 공식 공지를 건너뛰는 규칙으로 쓰지 않는다. 예측을 보류한 지점은 순위와 별도로 최근 관측을 요청하고 미채수·미확보·충돌을 구분한다.

## 다음 검증

[비공개 비교 절차](../shadow/README.md)는 수동 입력과 고정 모델의 사전 기록을 지원한다. [검사표](pilot_checks.json)는 49주 재생과 모의 데이터 검증이다. 아직 담당자가 실제로 내린 선택이나 새 기간 성능을 뜻하지 않는다. 발표에서는 [보완 대시보드](../09_dashboard/README.md)의 결과를 가린 시연으로 선택·시간·해석·보류 처리를 따로 기록한다.""",
    )
    return dict(
        model_jobs=55,
        rule_jobs=55,
        different_keys=0,
        all_followup=133,
        tied_weeks=7,
        guards=len(tests),
        field_validation=False,
    )
