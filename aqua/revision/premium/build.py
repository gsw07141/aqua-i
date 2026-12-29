"""Build the standalone UI from the verified stage 09 snapshot. Never rebuild the research data."""

import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
REV = ROOT.parent
BASE = REV / "09_dashboard"
DIST = ROOT / "dist"
CACHE = ROOT / ".local"
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(REV / "src"),
    str(REV.parent / "scripts"),
    str(REV / ".local/vendor"),
]


def single(doc, old, new):
    if doc.count(old) != 1:
        raise ValueError("09_dashboard 버전 확인 필요 " + old[:48])
    return doc.replace(old, new)


def read_checked(name, expected):
    raw = (BASE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("기준 파일의 지문이 일치하지 않습니다 " + name)
    return raw.decode()


def build():
    for folder in (DIST, CACHE):
        folder.mkdir(exist_ok=True)
    meta = json.loads((BASE / "build.json").read_text())
    doc = read_checked("index.html", meta["html"])
    trial = read_checked("trial.html", meta["trial"])
    snapshot = re.search(r'<script id="snapshot"[^>]+>(.*?)</script>', doc, re.S)[1]
    css = (ROOT / "theme.css").read_text()
    js = "\n".join(
        (ROOT / f"{name}.js").read_text()
        for name in ("viewport", "overview", "navigation")
    )
    if "</style" in css.lower() or "</script" in js.lower():
        raise ValueError("잘못된 종료 태그")
    doc = single(doc, "</style>", css + "\n</style>")
    # Leave the existing geo projection, clipping, keyboard and label logic intact.
    begin = doc.index(
        "  el.addEventListener('pointerdown'", doc.index("function initMap(el)")
    )
    end = doc.index("  el.addEventListener('keydown'", begin)
    doc = (
        doc[:begin]
        + """  mountViewport(el, () => ({ zoom, x, y }), (next) => {
    ;({ zoom, x, y } = next)
    update()
  })
"""
        + doc[end:]
    )
    doc = single(doc, "    y = 0,\n    drag\n  const pan", "    y = 0\n  const pan")
    doc = single(
        doc,
        "window.addEventListener('hashchange',",
        "window.addEventListener('popstate',",
    )
    doc = single(
        doc,
        "\nroute()\npaint()\n",
        "\nconst mountViewport = (() => {\n"
        + js
        + "\nreturn mountViewport\n})()\nroute()\npaint()\n",
    )
    if doc.count(snapshot) != 1:
        raise ValueError("발행 자료 불일치")
    serve = single((BASE / "serve.py").read_text(), "default=8195", "default=8196")
    for name, body in (("index.html", doc), ("trial.html", trial), ("serve.py", serve)):
        (CACHE / name).write_text(body)
        (CACHE / name).replace(DIST / name)
    bundle = "AQUA-I-premium.zip"
    with zipfile.ZipFile(CACHE / bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in ("index.html", "trial.html", "serve.py"):
            archive.write(DIST / name, name)
    (CACHE / bundle).replace(DIST / bundle)
    print(DIST / "index.html")


if __name__ == "__main__":
    build()
