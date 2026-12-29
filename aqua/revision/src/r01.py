"""Reconcile frozen K02, K03 and K07 inventories and a dated title search."""

from core import (
    DIRS,
    DATA,
    META,
    AN,
    SRC,
    KEY,
    readpanel,
    table,
    sha,
    check,
    write,
    md,
)
from paths import local
from documents import press, known_states
import pandas as pd


def run(out):
    raw = pd.read_csv(DIRS[1] / "verified_sources.csv")
    for r in raw.itertuples():
        f = (SRC if r.group == "base" else AN / "raw") / r.path
        check(f.stat().st_size == r.bytes and sha(f) == r.sha256, "원본 " + r.path)
    refs = pd.read_csv(DIRS[1] / "processed_snapshot.csv")
    for r in refs.itertuples():
        check(sha(DATA / r.file) == r.sha256, "전처리 판본 " + r.file)
    check(
        sha(AN / "annual_samples.csv")
        == "5c2e73aa1f400223a0f7c8a9e6325b49a41859f5445bf4c773ef94dbca7f0844",
        "연차 행",
    )
    check(len(raw) == 445 and len(refs) == 12, "자료 수")
    index = pd.read_csv(out / "board_index.csv", parse_dates=["registered"])
    check(
        sha(out / "board_index.csv")
        == "61c0575ec44c41acaca8f9b3b46bbf0a9b6d1fbf751e32b14d8bdee64a51160d",
        "게시일 목록 판본",
    )
    s = index[index.board.eq(715)]
    o = pd.read_csv(META / "bulletins.csv", parse_dates=["published"])
    merged = o.merge(s, left_on="board_id", right_on="id", validate="1:1")
    check(
        len(merged) == len(o) == 230 and merged.published.eq(merged.registered).all(),
        "현황표 게시일",
    )
    check(set(s.id) - set(o.board_id) == {1918190}, "추가 현황표")
    e, q = press(index)
    tags = index[
        index.board.eq(237)
        & index.registered.ge("2025-01-01")
        & index.title_flags.str.contains("경보|해제|발령")
    ]
    check(
        set(tags.id) == set(e.board_id) and e.board_id.nunique() == 22 and len(e) == 25,
        "검색 및 발령문 대조",
    )
    table(e, local(1) / "notices.csv")
    table(q, local(1) / "press_quotes.csv")
    by = (
        q.groupby([q.date.dt.year.rename("year"), "status"])
        .size()
        .reset_index(name="quotes")
    )
    table(by, out / "source_comparison.csv")
    n = q[q.date.dt.year.eq(2026)]
    check(
        q.shape[0] == 88
        and n.status.eq("press_only").sum() == 2
        and n.status.eq("press_conflict").sum() == 2,
        "보도문 인용",
    )
    original = pd.concat(
        [
            readpanel(DIRS[2] / "private" / (x + "_inputs.csv"))
            for x in ["development", "test"]
        ]
    )
    a = known_states(original, e)
    b = known_states(original, e, "distributed")
    z = a.merge(
        b[KEY + ["board_stage", "different"]].rename(
            columns={"board_stage": "distribution_stage", "different": "dist_different"}
        ),
        on=KEY,
        validate="1:1",
    )
    table(z, local(1) / "known_stages.csv")
    g = (
        z.groupby(["year", "site_id"])
        .agg(
            n=("year", "size"),
            board_difference=("different", "sum"),
            distribution_difference=("dist_different", "sum"),
            unconfirmed_start=("assumed_start", "sum"),
        )
        .reset_index()
    )
    table(g, out / "stage_sensitivity.csv")
    check(
        z.groupby("year").different.sum().to_dict() == {2025: 19, 2026: 0},
        "공개일별 가정 대조",
    )
    daily = pd.read_csv(AN / "alert_days_check.csv")
    check(len(daily) == 27, "매뉴얼 대조 기간")
    c = (
        daily.groupby("year")
        .agg(
            total_sites=("site", "size"),
            annual_compared=("diff_annual", "count"),
            annual_difference=("diff_annual", lambda x: x.dropna().ne(0).sum()),
            kwater_difference=("diff_kwater", lambda x: x.dropna().ne(0).sum()),
        )
        .reset_index()
    )
    table(c, out / "duration_checks.csv")
    check(
        c.annual_difference.sum() == 8 and c.kwater_difference.sum() == 2, "발령 일수"
    )
    labels = readpanel(DIRS[2] / "private/test_labels.csv")
    coverage = (
        original[original.year.eq(2026)]
        .merge(labels, on=KEY, validate="1:1")
        .groupby("state_asof")
        .agg(n=("site_id", "size"), observed=("target_cells", "count"))
        .reset_index()
    )
    coverage["coverage"] = coverage.observed / coverage.n
    table(coverage, out / "label_coverage.csv")
    check(coverage.observed.tolist() == [29, 23, 20], "상태별 채수 정답")
    write(
        out / "README.md",
        f"""# 01 · 확인 가능한 게시 기록과 판본 충돌

[기존 원본](../../01_inventory/verified_sources.csv) 445개, [가공표](../../01_inventory/processed_snapshot.csv) 12개와 추가 연차 관측표의 지문을 확인했다. 2026년 12월 29일 [금강청 현황표](https://www.mcee.go.kr/gg/web/board/list.do?boardMasterId=715&menuId=10141) 목록 231건 중 보관한 230건은 등록 날짜가 모두 같았다. 마지막 12월 24일 공지는 평가에서 분리했다. [보도자료](https://www.mcee.go.kr/gg/web/board/list.do?boardMasterId=237&menuId=2290)의 제목에서 ‘대청호’와 ‘조류경보’를 검색해 합쳤다. [수집 당시 목록](board_index.csv)은 게시물 번호·날짜·검색어·제목 표지만 담는다. [목록 수집기](../src/board_index.py)는 별도 경로에만 쓴다.

2025~2026년 제목에서 해당 수역의 경보·발령·해제를 확인한 공지 22건은 모두 보관 원문과 연결됐다. 발효일·지점·단계 25건이 일치했다. [회남 9월 30일](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1825360&boardMasterId=237&menuId=2290)과 [문의 10월 2일](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1825370&boardMasterId=237&menuId=2290) 하향은 두 건 모두 2025년 12월 3일 등록됐다. 후자는 요일 표기와 달력도 달라 숫자 날짜를 보존했다. 2025년 1월 시작은 전년도 말 이력에 따라 미발령으로 가정했다. 매주 알려진 공지 중 발효일이 가장 늦은 것을 적용했다.

{md(g)}

[공식 단계 차이](stage_sensitivity.csv)의 두 열은 발효 상태를 이미 안다고 본 기존 입력과 각각 게시판 등록일 말, 문서상 배포일 말까지 아는 상태의 차이다. 첫 공지 전의 미발령 가정은 마지막 열에 따로 셌다. 2017~2024년에는 동등한 등록 목록을 확보하지 못했다. 특히 2024년 제목 검색은 결과가 없었다. [연차 일수 대조](duration_checks.csv)에서 매뉴얼과 연차 24개 중 8개, 수자원공사 27개 중 2개 지점·연도가 달랐다. 제목·일수 일치는 누락된 전환이 없다는 보장이 아니다.

## 같은 내용이 다르게 적힌 경우

{md(by)}

[인용 횟수](source_comparison.csv)는 같은 채수의 재인용을 포함한다. 2026년 [7월 13일 회남](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1878650&boardMasterId=237&menuId=2290)은 현황표와 발령문이 달랐다. 11월 16일 회남은 [첫 발령문](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1909630&boardMasterId=237&menuId=2290)과 [후속 발령문](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1911920&boardMasterId=237&menuId=2290)의 숫자가 서로 달랐다. 둘 다 농도 등급은 같다. 2025년에 표기가 모호한 1건도 보완 정답에서 제외했다. [10월 문의](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1899320&boardMasterId=237&menuId=2290) 두 건은 발령문에만 있어 민감도 분석용으로 격리했다.

[2026년 현황표 정답 확보율](label_coverage.csv)은 미발령 29/95, 관심 23/26, 경계 20/26이다. 관측된 비율을 연중 발생률로 쓰지 않는다. [MyWater 자료실](https://www.water.or.kr/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=list)에서 현재 확인한 최신 연차 채수보고서는 2024년판이다. 2025~2026년 채수대장 전체, 최초 공개와 정정 시각, 게시 전 열람 이력은 미확보다. 보관본은 현재 확보한 판본이며 과거 각 시각의 원본 보존을 보장하지 않는다.""",
    )
    return dict(
        raw=len(raw),
        processed=len(refs),
        board_matches=len(merged),
        press=22,
        quotes=len(q),
        stage_changes_2025=19,
        stage_changes_2026=0,
    )
