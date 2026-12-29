"""Compose two self-contained, local-only pages with separate data boundaries."""

import base64
import html
import json
import math
import pandas as pd
from core import DIRS, CACHE, check, write, load, sha, dump
from paths import OUT, local
from bundle import vectors, project, numeric_records

WEB = OUT[9]
UI = WEB / "src"
ORIGINAL = DIRS[9]
ASSETS = ORIGINAL / "assets"
TRIAL_DATES = [
    "2026-08-03",
    "2026-08-10",
    "2026-07-06",
    "2026-01-05",
    "2026-09-21",
    "2026-10-12",
    "2026-10-19",
    "2026-07-20",
]
SCRIPTS = [
    "app",
    "overview",
    "details",
    "analysis",
    "journal",
    "research",
    "navigation",
    "insights",
    "events",
]


def key(row):
    return row["site_id"] + row["issue_at"]


def clean_rows(file):
    return json.loads(
        pd.read_csv(file).to_json(
            orient="records", force_ascii=False, double_precision=10
        )
    )


def trial_rows(d):
    # Keep the answer key and all hindsight annotations out of the participant document.
    rows = []
    for date in TRIAL_DATES:
        x = []
        for r in d["rows"]:
            if r["issue_at"] != date:
                continue
            x.append(
                {
                    k: r[k]
                    for k in [
                        "state_asof",
                        "cells_last",
                        "cells_age_days",
                        "defer",
                        "rise",
                        "simple",
                    ]
                }
            )
        check(len(x) == 3, "사례 지점")
        rows.append(x)
    return rows


def enrich(d):
    a = {key(r): r for r in clean_rows(local(8) / "decisions.csv")}
    b = {key(r): r for r in clean_rows(local(7) / "supplement.csv")}
    c = {key(r): r for r in clean_rows(local(2) / "eligibility.csv")}
    index = {r["board_id"]: r for r in clean_rows(local(1) / "notices.csv")}
    repeats = clean_rows(local(8) / "fp_runs.csv")
    quotes = clean_rows(local(1) / "press_quotes.csv")
    for r in d["rows"]:
        item = key(r)
        r.update({k: a[item][k] for k in ["simple", "rank", "tied", "display_score"]})
        r["disagree"] = b[item]["divergent"]
        check(
            r["simple"]
            == (
                not r["defer"]
                and r["state_asof"] < 2
                and r["cells_last"] >= [1000, 10000][r["state_asof"]]
            ),
            "단순 규칙",
        )
        check(
            r["disagree"] == (r["high"] and math.expm1(r["count"]) < 10000), "출력 차이"
        )
    for row in d["outcomes"]:
        item = key(row)
        meta = c[item]
        row.update(
            {
                k: meta[k]
                for k in [
                    "classification",
                    "published",
                    "earlier_day",
                    "earlier_value",
                    "earlier_diff_high",
                    "press_disagree",
                    "press_sample",
                    "press_registered",
                    "press_board",
                    "press_cells",
                ]
            }
        )
        row["target_source"] = (
            meta["target_file"].split("_")[0] if meta["target_file"] else None
        )
        row["kind"] = b[item]["kind"]
        if row["board_id"]:
            notice = index[row["board_id"]]
            row.update(
                {k: notice[k] for k in ["registered", "distributed", "hour_kst"]}
            )
        row["run"] = next(
            (
                q
                for q in repeats
                if q["method"] == "rise"
                and q["site_id"] == row["site_id"]
                and q["start"] <= row["issue_at"] <= q["end"]
            ),
            None,
        )
        row["other_editions"] = [
            {k: q[k] for k in ["registered", "board_id", "press_cells"]}
            for q in quotes
            if q["site"] == row["site_id"]
            and q["date"] == row["target_sample_date"]
            and row["press_disagree"]
        ]
    for action in d["actions"]:
        action[3] = action[3].replace("다음 채수 일정", "추가 채수 일정")
        action[4] = action[4].replace("다음 채수", "약 7일 뒤 채수")
    old = [
        z
        for z in clean_rows(OUT[6] / "choice_instability.csv")
        if z["period"] == "2023~2025"
    ]
    new = next(
        z
        for z in clean_rows(OUT[6] / "outer_detection.csv")
        if z["scope"] == "all"
        and z["task"] == "up"
        and z["year"] == "all"
        and z["method"] == "past_model"
    )
    records = [
        {k: z[k] for k in ["positive", "tp", "fn", "fp", "F2"]} | {"label": name}
        for name, z in zip(
            [
                "전체 결과로 고른 RF",
                "기존 연도별 선택",
                "두 후보 연도별 선택",
                "단순 규칙",
            ],
            [old[0], old[1], new, old[2]],
            strict=True,
        )
    ]
    d["recheck"] = dict(
        stability=records,
        classification=clean_rows(OUT[7] / "classification.csv"),
        regression=clean_rows(OUT[7] / "regression.csv"),
        priority=clean_rows(OUT[8] / "priority.csv"),
    )
    return d


def payload():
    file = DIRS[8] / "private/demo.json"
    check(
        sha(file) == load(DIRS[8] / "controls.json")["data_digest"],
        "기존 시연 입력 변경",
    )
    d = enrich(load(file))
    d["leaders"] = numeric_records(
        DIRS[6] / "leaderboard.csv",
        [
            "task",
            "model",
            "n",
            "site_macro",
            "F2",
            "mae",
            "fpr",
            "within_limit",
            "threshold",
            "fp",
            "tp",
        ],
    )
    d["rank"] = numeric_records(
        DIRS[4] / "rank_associations.csv",
        ["label", "n", "spearman", "adjusted", "low8", "high8"],
    )
    d["coverage"] = numeric_records(
        DIRS[3] / "validation_month.csv",
        ["month", "calendar", "measured", "up", "high", "coverage"],
    )
    m = load(ASSETS / "basemap.json")
    d["attribution"] = m["attribution"]
    d["heightKm"] = round(
        40075.02 * math.cos(math.radians(36.441)) / 2 ** m["zoom"] * 1000 / m["scale"],
        3,
    )
    for site in d["sites"]:
        site.update(project(m, site))
    d["places"] = [
        [k, x, y, "city" if len(k) >= 5 else "town"]
        for k, (x, y) in m["spots"].items()
        if k not in ["문의면", "회남면", "대전광역시", "용담리"]
    ]
    d["places"] += [
        ["대전광역시", -505, 327, "city"],
        ["대청호", -80, 100, "lake"],
        ["금강", -510, -149, "river"],
    ]
    return d, m


def font_rebuild(d):
    """Optional only. The resulting renamed font is checked into the revision."""
    from fontTools import subset
    from fontTools.ttLib import TTFont

    source = CACHE / "assets/font/dist/web/variable/woff2/PretendardGOVVariable.woff2"
    font = TTFont(source, recalcTimestamp=False)
    opts = subset.Options()
    opts.layout_features = ["kern", "liga", "locl", "tnum"]
    opts.name_IDs = ["*"]
    sub = subset.Subsetter(options=opts)
    chars = json.dumps(d, ensure_ascii=False) + "".join(
        p.read_text() for p in UI.iterdir() if p.suffix in [".css", ".html", ".js"]
    )
    sub.populate(unicodes=set(range(32, 255)) | set(map(ord, chars)))
    sub.subset(font)
    for n in font["name"].names:
        if n.nameID in (1, 3, 4, 6, 16, 21, 25):
            n.string = (
                "AquaReviewKR" if n.nameID in (6, 25) else "Aqua Review KR"
            ).encode(n.getEncoding())
    font.flavor = "woff2"
    font.save(WEB / "aqua-review.woff2")


def font_data():
    return base64.b64encode((WEB / "aqua-review.woff2").read_bytes()).decode()


def render(template, target, **kw):
    doc = template.read_text()
    for k, v in kw.items():
        token = "@@" + k + "@@"
        check(doc.count(token) == 1, "시연 틀 " + k)
        doc = doc.replace(token, v)
    check(
        "@@" not in doc and "/home/" not in doc and "다음 채수" not in doc,
        "누락된 표기 또는 경로",
    )
    write(target, doc)


def script_data(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")


def build(font=False, preview=False):
    d, m = payload()
    if font:
        font_rebuild(d)
    js = "\n".join((UI / (name + ".js")).read_text() for name in SCRIPTS)
    check("</script" not in js.lower(), "스크립트 태그")
    css = (
        "\n".join(p.read_text() for p in sorted((ORIGINAL / "src").glob("*.css")))
        + (UI / "revision.css").read_text()
    )
    licenses = "\n\n".join(
        [m["attribution"], *(p.read_text() for p in sorted(ASSETS.glob("*LICENSE*")))]
    )
    render(
        ORIGINAL / "src/index.html",
        WEB / "index.html",
        FONT=font_data(),
        CSS=css,
        VECTORS=vectors(m),
        SNAPSHOT=script_data(d),
        LICENSE=html.escape(licenses, quote=False),
        JS=js,
    )
    if not preview or (UI / "trial.html").is_file():
        rows = trial_rows(d)
        truth = {key(k): k for k in d["outcomes"]}
        keys = []
        for date in TRIAL_DATES:
            x = [r for r in d["rows"] if r["issue_at"] == date]
            check(len(set(r["defer"] for r in x)) == 1, "시연 보류 기준")
            keys.append(
                dict(
                    sites=[r["site_id"] for r in x],
                    defer=x[0]["defer"],
                    event=[
                        j
                        for j, r in enumerate(x)
                        if truth[key(r)]["state_t7"] > r["state_asof"]
                    ],
                )
            )
        check(sum(row["defer"] for row in keys) == 2, "시연 자료 공백 두 사례")
        for offset in (0, 1):
            subset = keys[offset::2]
            check(
                sum(bool(r["event"]) for r in subset) == 2
                and sum(r["defer"] for r in subset) == 1,
                "두 순서의 상향 주와 자료 공백 균형",
            )
            check(
                sum(
                    any(v["simple"] != v["rise"] for v in row)
                    for row in rows[offset::2]
                )
                == 1,
                "각 방법의 판단 차이 사례",
            )
        dump(local(9) / "trial_key.json", keys)
        render(
            UI / "trial.html",
            WEB / "trial.html",
            FONT=font_data(),
            CASES=script_data(rows),
            LICENSE=html.escape(
                (ASSETS / "Pretendard-LICENSE.txt").read_text(), quote=False
            ),
        )
    return d


if __name__ == "__main__":
    import sys

    build("--font" in sys.argv, "--preview" in sys.argv)
