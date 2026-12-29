"""Render a three-page, offline, Korean A4 demo brief. Check physical page fit."""

from playwright.sync_api import sync_playwright
import subprocess, re, shutil
from bundle import *

PDF = WEB / "AQUA-I-brief.pdf"


def make_brief():
    d = load(private(8) / "demo.json")
    names = {
        "stage": "공식 단계",
        "up": "공식 상향",
        "cells": "실측 구간",
        "count": "로그 세포수",
        "chla": "클로로필-a",
    }
    labels = ["현재 단계 유지", "랜덤 포레스트", "LightGBM", "릿지 회귀", "ExtraTrees"]
    rows = []
    for (t, name), model in zip(names.items(), labels):
        by_model = {v["model"]: v for v in d["scores"] if v["task"] == t}
        v = by_model[d["models"][t]["name"]]
        metric = "F1" if t in ["stage", "cells"] else "F2" if t == "up" else "MAE"
        key = {"F1": "site_macro", "F2": "F2", "MAE": "mae"}[metric]
        fields = [name, model, metric, f"{v[key]:.3f}", f"{by_model['hold'][key]:.3f}", v["n"]]
        rows.append("<tr>" + "".join(f"<td>{x}</td>" for x in fields) + "</tr>")
    logo = """<span class="logo"><svg viewBox="0 0 40 42" width="22" height="26"><path d="M20 1Q-12 32 20 41Q52 32 20 1" fill="#3463ed"/><path d="M6 23Q12 20 20 24T34 22" stroke="white" stroke-width="4" fill="none"/></svg><em>AQUA-I</em></span>"""
    doc = (UI / "brief.html").read_text().replace("@@LOGO@@", logo).replace("@@SCORES@@", "".join(rows))
    for field, file in [("FONT", ASSETS / "aqua-kr.woff2"), ("IMAGE", WEB / "previews/first-screen.png")]:
        doc = doc.replace("@@" + field + "@@", base64.b64encode(file.read_bytes()).decode())
    check("@@" not in doc, "PDF 치환 확인")
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        a = b.new_page(locale="ko-KR", offline=True, viewport={"width": 794, "height": 1123})
        a.emulate_media(media="print")
        a.set_content(doc, wait_until="load")
        a.evaluate("document.fonts.ready")
        slack = a.evaluate("""() => Array.from(document.querySelectorAll('article')).map(v=>
            v.querySelector('footer').getBoundingClientRect().top -
            v.querySelector('main').getBoundingClientRect().bottom)""")
        print("brief clearance (CSS px)", slack)
        check(len(slack) == 3 and min(slack) > 4, "PDF 바닥글 겹침")
        a.pdf(path=PDF, format="A4", print_background=True, prefer_css_page_size=True, tagged=True)
        b.close()
    check(PDF.stat().st_size > 80000, "PDF 점검")
    if shutil.which("pdfinfo"):
        info = subprocess.check_output(["pdfinfo", str(PDF)]).decode()
        check(re.search(r"Pages:\s+3\b", info), "PDF 페이지 수")
    if shutil.which("pdftotext"):
        words = subprocess.check_output(["pdftotext", str(PDF), "-"]).decode()
        check(
            all(t in re.sub(r"\s+", "", words) for t in ["대청호", "상향", "9.9%", "예측", "3분", "0.937"]),
            "PDF 글꼴 및 검색 가능한 텍스트 확인",
        )
    return {"pages": len(slack), "min_gap_px": round(min(slack), 1), "bytes": PDF.stat().st_size}


if __name__ == "__main__":
    print(make_brief())
