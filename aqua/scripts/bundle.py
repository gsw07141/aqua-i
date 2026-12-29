"""Build a single offline document. Source records are intentionally local-only."""

import base64
import csv
import html
import math
from core import *

WEB = DIRS[9]
UI = WEB / "src"
ASSETS = WEB / "assets"


def vectors(m):
    icons = load(ASSETS / "icons.json")
    pieces = [f'<symbol id="i-{name}" viewBox="0 0 24 24">{v}</symbol>' for name, v in icons.items()]
    for name, p in m["paths"].items():
        pieces.append(f'<path id="g-{name}" d="{p}"/>')
    order = [
        "wood",
        "field",
        "landuse",
        "waterway",
        "water",
        "boundary",
        "minor",
        "rail",
        "road-border",
        "road",
        "major-border",
        "major",
    ]
    pieces.append('<g id="map-layer">')
    for layer in order:
        pieces.append(f'<use class="geo-{layer}" href="#g-{layer.split("-")[0]}"/>')
    return "\n".join(pieces + ["</g>"])


def project(m, p):
    k = 2 ** m["zoom"]
    x0, y0 = m["origin"]
    x = (180 + p["lon"]) / 360 * k
    y = (1 - math.asinh(math.tan(math.radians(p["lat"]))) / math.pi) * k / 2
    return dict(x=round((x - x0) * m["scale"], 2), y=round((y - y0) * m["scale"], 2))


def numeric_records(file, fields):
    with file.open(encoding="utf-8-sig", newline="") as f:
        return [
            {
                key: (
                    None
                    if not row[key]
                    else row[key]
                    if key in ["task", "model", "label"]
                    else row[key] == "True"
                    if key == "within_limit"
                    else float(row[key])
                )
                for key in fields
            }
            for row in csv.DictReader(f)
        ]


def render_web(strict=True):
    src = private(8) / "demo.json"
    check(sha(src) == load(DIRS[8] / "controls.json")["data_digest"], "시연 자료 변경")
    data = load(src)
    data["leaders"] = numeric_records(
        DIRS[6] / "leaderboard.csv",
        ["task", "model", "n", "site_macro", "F2", "mae", "fpr", "within_limit", "threshold", "fp", "tp"],
    )
    data["rank"] = numeric_records(
        DIRS[4] / "rank_associations.csv", ["label", "n", "spearman", "adjusted", "low8", "high8"]
    )
    data["coverage"] = numeric_records(
        DIRS[3] / "validation_month.csv", ["month", "calendar", "measured", "up", "high", "coverage"]
    )
    m = load(ASSETS / "basemap.json")
    data["attribution"] = m["attribution"]
    data["heightKm"] = round(
        40075.02 * math.cos(math.radians(36.441)) / 2 ** m["zoom"] * 1000 / m["scale"], 3
    )
    for site in data["sites"]:
        site.update(project(m, site))
        check(abs(site["x"]) < 300 and abs(site["y"]) < 400, "지점 위치 범위")
    data["places"] = [
        [k, x, y, "city" if len(k) >= 5 else "town"]
        for k, (x, y) in m["spots"].items()
        if k not in ["문의면", "회남면", "대전광역시", "용담리"]
    ]
    data["places"] += [
        ["대전광역시", -505, 327, "city"],
        ["대청호", -80, 100, "lake"],
        ["금강", -510, -149, "river"],
    ]
    scripts = ["app", "overview", "details", "analysis", "journal", "research", "navigation", "events"]
    if not strict:
        scripts = [s for s in scripts if (UI / (s + ".js")).exists()]
    js = "\n".join((UI / f"{s}.js").read_text() for s in scripts)
    if not strict:
        for name in ["trend", "validation", "writePage", "historyPage", "scenarioChips"]:
            if f"function {name}(" not in js:
                js += f'\nfunction {name}(){{return ""}}'
        if "events" not in scripts:
            js += "\npaint()"
    check("</script" not in js.lower(), "스크립트 태그 충돌")
    styles = "\n".join(p.read_text() for p in sorted(UI.glob("*.css")))
    fonts = base64.b64encode((ASSETS / "aqua-kr.woff2").read_bytes()).decode()
    license_text = "\n\n".join(
        [m["attribution"], *(p.read_text() for p in sorted(ASSETS.glob("*LICENSE*")))]
    )
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    doc = (UI / "index.html").read_text()
    for name, val in dict(
        FONT=fonts,
        CSS=styles,
        VECTORS=vectors(m),
        SNAPSHOT=payload,
        LICENSE=html.escape(license_text, quote=False),
        JS=js,
    ).items():
        tag = "@@" + name + "@@"
        check(doc.count(tag) == 1, "웹 템플릿 슬롯 누락 " + name)
        doc = doc.replace(tag, val)
    check("@@" not in doc and "/home/" not in doc, "치환 누락 또는 로컬 경로 포함")
    write(WEB / "index.html", doc)
    return len(doc.encode())


if __name__ == "__main__":
    import sys

    print(render_web("--preview" not in sys.argv))
