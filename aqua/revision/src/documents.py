"""K07 attachment reader. Extract only dates, stage and numeric samples.
Extends the project's annual_review/extract.py parser with contradictory quote checks.
"""

import re
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import numpy as np
import pandas as pd
from core import SITES, DATA, PRO, check


def read_document(p):
    with ZipFile(p) as z:
        preview = re.sub(r"\s+", "", z.read("Preview/PrvText.txt").decode("utf-8-sig"))
        doc = ET.fromstring(z.read("Contents/section0.xml"))

    def clean(x):
        return re.sub(r"\s+", "", "".join(x.itertext()))

    tabs = [
        [[clean(c) for c in row.findall("{*}tc")] for row in t.findall("{*}tr")]
        for t in doc.findall(".//{*}tbl")
    ]
    return preview, clean(doc), tabs


def press(index):
    notices, quotes = [], []
    posted = index[index.board.eq(237)].set_index("id").registered
    for p in sorted((DATA / "raw/press").glob("*.hwpx")):
        bid = int(p.stem)
        preview, doc, tabs = read_document(p)
        head, body = preview.split("□", 1)
        distribution = re.search(r"배포><(20\d{2})\.(\d+)\.(\d+)", head)
        dist = pd.Timestamp(*map(int, distribution.groups()))
        first = body.split("밝혔다")[0].split("발령했다")[0]
        m = re.search(r"(\d+)월(\d+)일\((.)\)(\d+)시", first)
        check(m[0] in doc, "발효일 본문 " + str(bid))
        effective = pd.Timestamp(dist.year, int(m[1]), int(m[2]))
        stage = (
            0
            if "해제" in head
            else 2
            if "경계" in head
            else 1
            if "관심" in head
            else None
        )
        affected = [s for s in SITES if s in first]
        check(len(affected) > 0 and stage is not None, "단계 본문")
        for site in affected:
            notices.append(
                dict(
                    site=site,
                    effective=effective,
                    hour_kst=int(m[4]),
                    stage=stage,
                    board_id=bid,
                    distributed=dist,
                    registered=posted[bid],
                    weekday_matches="월화수목금토일"[effective.weekday()] == m[3],
                    board_delay_days=(posted[bid] - effective).days,
                )
            )

        def add(site, day, raw, bid=bid, dist=dist, eff=effective):
            month, date = map(int, re.findall(r"\d+", day))
            d = pd.Timestamp(dist.year, month, date)
            check(site in SITES and d <= eff, "채수일 대조")
            val = (
                int(raw.replace(",", ""))
                if re.fullmatch(r"\d+|\d{1,3}(?:,\d{3})+", raw)
                else np.nan
            )
            quotes.append(
                dict(
                    site=site,
                    date=d,
                    board_id=bid,
                    registered=posted[bid],
                    press_cells=val,
                )
            )

        before = len(quotes)
        for t in tabs:
            if len(t) < 3:
                continue
            if t[1][0] == "채수일자":
                for row in t[2:]:
                    if row[0] == "대청호":
                        row = row[1:]
                    for day, raw in zip(t[1][1:3], row[1:3], strict=True):
                        add(row[0][:2], day, raw)
            elif t[2][0] == "시료채취일자":
                check(t[3][0] == "유해남조류세포수", "열 구조")
                for j, (day, raw) in enumerate(zip(t[2][1:], t[3][1:], strict=True)):
                    add(t[1][1 + j // 2][:2], day, raw)
        if len(quotes) == before:
            check(len(affected) == 1, "보도자료 지점")
            text = doc.split("남조류세포수cell/mL)")[-1].split("□")[0]
            for v, d in re.findall(r"([\d,.]+)\((\d+\.\d+\.)\)", text):
                add(affected[0], d, v)
        check(len(quotes) > before, "보도문에서 관측 확인 " + str(bid))
    e = pd.DataFrame(notices).sort_values(["site", "effective"]).reset_index(drop=True)
    ref = pd.read_csv(DATA / "interim/alert_events.csv", parse_dates=["effective"])
    pd.testing.assert_frame_equal(e[ref.columns], ref, check_dtype=False)
    s = pd.read_csv(PRO / "samples.csv", parse_dates=["date", "published"])
    key = ["site", "date"]
    q = pd.DataFrame(quotes).merge(
        s[key + ["cells", "published", "file"]], on=key, how="left", validate="m:1"
    )
    q["status"] = np.select(
        [
            q.press_cells.isna(),
            q.groupby(key).press_cells.transform("nunique").gt(1),
            q.cells.isna(),
            q.press_cells.ne(q.cells),
        ],
        ["ambiguous_format", "press_conflict", "press_only", "source_conflict"],
        default="match",
    )
    return e, q


def known_states(w, e, day="registered"):
    """Last publicly visible effective event at each Monday. Other years stay unknown."""
    v = w[w.year.ge(2025)][["site_id", "issue_at", "year", "state_asof"]].copy()
    result = []
    for site, g in v.groupby("site_id"):
        n = e[e.site.eq(site)].sort_values("effective")
        for r in g.itertuples():
            known = n[(n[day] < r.issue_at) & (n.effective < r.issue_at)]
            last = known.iloc[-1] if len(known) else None
            result.append(
                dict(
                    site_id=site,
                    issue_at=r.issue_at,
                    year=r.year,
                    original=r.state_asof,
                    board_stage=int(last.stage) if last is not None else 0,
                    latest_board=last.board_id if last is not None else None,
                    assumed_start=last is None,
                )
            )
    v = pd.DataFrame(result)
    v["different"] = v.original.ne(v.board_stage)
    return v
