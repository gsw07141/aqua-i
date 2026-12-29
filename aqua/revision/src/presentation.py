"""Rebuild the four-page Korean briefing from the reviewed tables and offline dashboard."""

import base64
from html import escape
import os
import re
import shutil
import subprocess
from playwright.sync_api import sync_playwright

from core import check
from paths import OUT
from website import UI, WEB, font_data, payload, clean_rows

PDF = WEB / "AQUA-I-review.pdf"


def html_row(items, css=""):
    first, *other = [escape(str(item)) for item in items]
    return (
        f'<tr class="{css}"><th scope="row">{first}</th>'
        + "".join(f"<td>{item}</td>" for item in other)
        + "</tr>"
    )


def tables():
    data = payload()[0]["recheck"]
    classification, selection, priority, coverage = [], [], [], []
    for r in clean_rows(OUT[1] / "label_coverage.csv"):
        label = ["미발령", "관심", "경계"][r["state_asof"]]
        pct = r["coverage"]
        coverage.append(
            f'<div class="barrow"><span>{label}　{r["observed"]}/{r["n"]}</span><i><u style="width:{pct:.2%}"></u></i><strong>{pct:.1%}</strong></div>'
        )
    for t, m, label, css in [
        ("up", "model", "상향 · 랜덤 포레스트", "hot"),
        ("up", "rule14", "상향 · 단순 규칙", "em"),
        ("cells", "model", "고농도 · LightGBM", "hot"),
        ("cells", "hold", "고농도 · 최근값 유지", ""),
    ]:
        result = [label]
        for s in ["all", "shown"]:
            (row,) = [
                r
                for r in data["classification"]
                if (r["task"], r["method"], r["scope"]) == (t, m, s)
            ]
            result.extend(
                [
                    f"{row['tp']}/{row['positive']}",
                    f"{row['fp']}/{row['negatives']} · {row['fpr']:.1%}",
                ]
            )
        classification.append(html_row(result, css))
    for name, r in zip(
        [
            "개발 기간 전체에서 고른 랜덤 포레스트",
            "기존 41개 후보 · 직전 연도까지 선정",
            "두 후보 · 직전 연도까지 선정",
            "14일 이내 단순 규칙 · 사후 비교",
        ],
        data["stability"],
        strict=True,
    ):
        selection.append(
            html_row(
                [
                    name,
                    f"{r['tp']}/{r['positive']}",
                    r["fn"],
                    r["fp"],
                    f"{r['F2']:.3f}",
                ],
                "em" if r["label"] == "단순 규칙" else "",
            )
        )
    for t in ["up", "cells"]:
        for k in [1, 2]:
            group = [("공식 상향" if t == "up" else "실측 고농도") + f" · 주 {k}곳"]
            for m in ["display", "rule", "latest"]:
                (r,) = [
                    r
                    for r in data["priority"]
                    if (r["task"], r["method"], r["k"]) == (t, m, k)
                ]
                lo, hi = r["hits_min"], r["hits_max"]
                group.append(
                    (str(lo) if lo == hi else f"{lo}~{hi}") + f" / {r['positive']}건"
                )
            priority.append(html_row(group))
    check(
        [len(p) for p in [classification, selection, priority, coverage]]
        == [4, 4, 4, 3],
        "발표 표 행",
    )
    return dict(
        COVERAGE="".join(coverage),
        CLASSIFICATION="".join(classification),
        SELECTION="".join(selection),
        PRIORITY="".join(priority),
    )


def brief():
    html = (UI / "brief.html").read_text()
    values = tables()
    values["FONT"] = font_data()
    values["IMAGE"] = base64.b64encode(
        (WEB / "previews/first-screen.png").read_bytes()
    ).decode()
    for field, text in values.items():
        token = "@@" + field + "@@"
        check(html.count(token) == 1, "발표 틀 " + field)
        html = html.replace(token, text)
    check("@@" not in html and "다음 채수" not in html, "발표 표기")
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        a = b.new_page(
            locale="ko-KR", offline=True, viewport=dict(width=794, height=1123)
        )
        a.emulate_media(media="print")
        a.set_content(html, wait_until="load")
        a.evaluate("document.fonts.ready")
        slack = a.evaluate(
            """()=>Array.from(document.querySelectorAll('article')).map(e=>Math.round(e.querySelector('footer').getBoundingClientRect().top-e.querySelector('main').getBoundingClientRect().bottom))"""
        )
        excess = a.evaluate(
            """()=>Array.from(document.querySelectorAll('article,header,footer,main,table,th,td,.box,.kpi')).filter(t=>t.scrollWidth>t.clientWidth+1).map(t=>t.nodeName)"""
        )
        check(a.evaluate("document.images[0].naturalWidth") >= 1200, "첫 화면 수록")
        print("PDF clearance px", slack, "overflow", excess, flush=True)
        a.pdf(
            path=PDF,
            format="A4",
            print_background=True,
            prefer_css_page_size=True,
            tagged=True,
        )
        b.close()
    check(len(slack) == 4 and min(slack) > 7 and not excess, "인쇄 범위")
    info = subprocess.check_output(["pdfinfo", str(PDF)]).decode()
    check(re.search(r"Pages:\s+4\b", info) and "A4" in info, "PDF 페이지 수·크기")
    raw = subprocess.check_output(["pdftotext", str(PDF), "-"]).decode().strip()
    pages = raw.split("\f")
    for page, required in zip(
        pages,
        [
            ["대청호", "4/5건", "14건", "1건", "18시간", "자동통보"],
            ["17,576", "41,395", "10월14일", "13/23", "29/95", "20/26"],
            ["14/55", "25.5%", "17.1%", "12/18", "13/18", "1.629"],
            ["55건", "133건", "6~8/16건", "14/16건", "3분", "가림시연"],
        ],
        strict=True,
    ):
        text = re.sub(r"\s+", "", page)
        check(
            all(word in text for word in required) and "\ufffd" not in text,
            "PDF 한글 및 표 수치 대조",
        )
    return dict(
        pages=len(slack),
        clearance_css_px=slack,
        bytes=PDF.stat().st_size,
        searchable=True,
    )


if __name__ == "__main__":
    print(brief())
