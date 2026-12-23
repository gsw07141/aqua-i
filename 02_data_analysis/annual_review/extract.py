"""원문 채수표와 발령일수 추출. 원문에서 읽은 기호·행 번호도 보존한다."""

import re
from zipfile import ZipFile

import pandas as pd
import pdfplumber
from collect import BASE, OUT, RAW, pdf_text
from lxml import etree

SITES = ["문의", "추동", "회남"]
ORDER = ["추동", "문의", "회남"]
PAGES = {
    2017: (212, 31, 26),
    2018: (210, 28, 26),
    2019: (208, 28, 24),
    2020: (170, 27, 28),
    2021: (174, 28, 24),
    2022: (174, 27, 25),
    2023: (184, 28, 29),
    2024: (194, 33, 28),
}
MISSING = {"-", "결빙", "채수불가", "미채수"}
KEY = ["site", "date"]


def save(df, name):
    df.to_csv(OUT / (name + ".csv"), index=False, encoding="utf-8-sig", float_format="%.11g")


def parse_date(value):
    y, m, d = map(int, re.split(r"[/.-]", value))
    return pd.Timestamp(2000 + y if y < 100 else y, m, d)


def number(token, integer=False):
    if token in MISSING or token is None:
        return None
    assert re.fullmatch(
        r"(?:\d+|\d{1,3}(?:,\d{3})+)" + ("" if integer else r"(?:\.\d+)?"), token
    ), token
    return (int if integer else float)(token.replace(",", ""))


def lines(text):
    return [
        s.split() for s in text.splitlines() if re.match(r"^\s*\d{2,4}[/.]\d{1,2}[/.]\d{1,2}\s", s)
    ]


def annual():
    obs, checks = [], []
    for year, (start, n1, n2) in PAGES.items():
        path = RAW / f"{year}.pdf"
        with pdfplumber.open(path, pages=[start, start + 1]) as pdf:
            for page, expected in zip(pdf.pages, (n1, n2), strict=True):
                n = page.page_number
                read1 = pdf_text(path, n, n)
                read2 = page.extract_text()
                for text in (read1, read2):
                    assert re.findall(r"대청댐\((..)\)", re.sub(r"\s", "", text)) == ORDER, (
                        year,
                        n,
                    )
                    assert "남조류" in text and "수온" in text
                block = lines(read1)
                alt = lines(read2)
                assert len(block) == expected, (year, n, len(block))
                assert block == alt, (
                    year,
                    n,
                    len(alt),
                    [(a, b) for a, b in zip(block, alt) if a != b][:2],
                )
                width = 3 if year <= 2021 else 2
                checks.append(
                    {
                        "year": year,
                        "pdf_page": n,
                        "dates": len(block),
                        "site_rows": len(block) * 3,
                        "matched_tokens": sum(map(len, block)),
                        "columns": 1 + 3 * width,
                    }
                )
                for i, row in enumerate(block, 1):
                    assert len(row) == 1 + width * 3, (year, row)
                    date = parse_date(row[0])
                    assert date.year == year or (
                        year == 2020 and date == pd.Timestamp("2019-12-30")
                    )
                    for j, site in enumerate(ORDER):
                        fields = row[1 + width * j : 1 + width * (j + 1)]
                        wt, cell = fields[0], fields[-1]
                        chl = fields[1] if width == 3 else None
                        obs.append(
                            {
                                "site": site,
                                "date": date,
                                "report_year": year,
                                "pdf_page": n,
                                "date_row": i,
                                "raw_date": row[0],
                                "raw_temp": wt,
                                "raw_chla": chl,
                                "raw_cells": cell,
                                "ann_temp": number(wt),
                                "ann_chla": number(chl),
                                "ann_cells": number(cell, True),
                                "missing_reason": cell if cell in MISSING else None,
                                "header": "남조류" if width == 3 else "유해남조류 세포수",
                            }
                        )
    a = pd.DataFrame(obs)
    assert not a.duplicated(KEY).any() and a.date.is_monotonic_increasing
    assert a.ann_temp.dropna().between(0, 40).all() and a.ann_chla.dropna().ge(0).all()
    save(a, "annual_samples")
    save(pd.DataFrame(checks), "pdf_checks")
    return a


def document(path):
    with ZipFile(path) as z:
        body = etree.fromstring(
            z.read("Contents/section0.xml"),
            parser=etree.XMLParser(resolve_entities=False, no_network=True),
        )

    def clean(x):
        return re.sub(r"\s+", "", "".join(x.itertext()))

    tables = [
        [[clean(cell) for cell in row.findall("{*}tc")] for row in t.findall("{*}tr")]
        for t in body.findall(".//{*}tbl")
    ]
    return clean(body), tables


def press_notes():
    # 2025 발령·해제 보도문에 명시된 수치. 채수 원장이 아니므로 별도 후보 파일에만 둔다.
    events = pd.read_csv(BASE / "data/interim/alert_events.csv", parse_dates=["effective"])
    rows = []
    for bid, ev in events[events.effective.dt.year == 2025].groupby("board_id"):
        text, tables = document(BASE / "data/raw/press" / f"{bid}.hwpx")

        def add(site, when, value, method, bid=bid, ev=ev):
            m, d = map(int, re.findall(r"\d+", when))
            date = pd.Timestamp(2025, m, d)
            assert site in SITES and date <= ev.effective.min()
            rows.append(
                {
                    "site": site,
                    "date": date,
                    "board_id": bid,
                    "effective": ev.effective.min(),
                    "method": method,
                    "raw_cells": value,
                    "press_cells": number(value, True) if "." not in value else None,
                }
            )

        before = len(rows)
        for tab in tables:
            if len(tab) < 3:
                continue
            if tab[1][0] == "채수일자":
                for row in tab[2:]:
                    if row[0] == "대청호":
                        row = row[1:]
                    for date, cell in zip(tab[1][1:3], row[1:3], strict=True):
                        add(row[0][:2], date, cell, "site_rows")
            elif tab[2][0] == "시료채취일자":
                assert "유해남조류세포수" == tab[3][0]
                for i, (date, cell) in enumerate(zip(tab[2][1:], tab[3][1:], strict=True)):
                    add(tab[1][1 + i // 2][:2], date, cell, "site_columns")
        if len(rows) == before:
            assert len(ev) == 1
            group = text.split("남조류세포수cell/mL)")[-1].split("□")[0]
            for value, date in re.findall(r"([\d,.]+)\((\d+\.\d+\.)\)", group):
                add(ev.site.iloc[0], date, value, "text")
            assert len(rows) - before == 3, (bid, len(rows) - before)
    a = pd.DataFrame(rows)
    assert a.groupby(KEY).press_cells.nunique().max() == 1
    s = pd.read_csv(BASE / "data/processed/samples.csv", parse_dates=["date"])
    a = a.merge(s[KEY + ["file", "cells"]], how="left", on=KEY, validate="m:1")
    a["status"] = "candidate"
    a.loc[a.cells.notna(), "status"] = "mismatch"
    a.loc[a.cells.eq(a.press_cells), "status"] = "confirmed"
    a.loc[a.press_cells.isna(), "status"] = "ambiguous_format"
    save(a, "press_quotes_2025")
    return a


if __name__ == "__main__":
    a = annual()
    print(a.groupby(a.date.dt.year).ann_cells.agg(["size", "count", "max"]))
    print(press_notes().drop_duplicates(KEY).status.value_counts())
