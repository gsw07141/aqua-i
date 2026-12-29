"""Optional rebuild for bundled type and glyphs. Both original licenses ship in HTML."""

import re
from fontTools import subset
from fontTools.ttLib import TTFont
from core import *

ART = DIRS[9] / "assets"
SRC_UI = DIRS[9] / "src"
LIB = CACHE / "assets"
ICONS = """waves droplets droplet water glass-water map-pin calendar-days chart-column chart-line
chart-no-axes-combined chart-pie history file-pen-line file-check-2 clipboard-list clipboard-check
bell bell-ring siren search circle-help panel-left-close panel-left-open moon sun x chevron-down
chevron-up chevron-left chevron-right arrow-left arrow-right arrow-up-right arrow-down-up arrow-up-down
circle-check circle-alert triangle-alert download info plus minus maximize minimize locate-fixed crosshair
sliders-horizontal rotate-ccw refresh-cw calendar-clock timer compass clock-3 cloud-sun map logs
menu ellipsis vertical-line activity chevrons-right chevrons-left circle-dot-dot external-link list-filter
layout-dashboard list-checks radio-tower align-left telescope flask-conical pencil thermometer thermometer-sun
layers-3 filter arrow-up arrow-down save check copy printer file-text pencil-line list-restart arrow-right-left
chevrons-up-down pause play calendar-search calendar-range scan-line book-open square-arrow-out-up-right
shield-check chart-spline database database-zap check-check scaling presentation antenna badge-info
circle-dashed mouse-pointer-click filter-x landmark alarm-clock clock-alert radar eye eye-off table-2
trending-up trending-down minus-circle sticky-note clipboard-copy square-pen archive monitor file-down
scan-search list-ordered test-tube-diagonal notebook-pen app-window link-2 landmark mail cloud-off pin
circle-x radio battery-charging waypoints goal sprout line-chart layers notebook-text badge-check
unfold-vertical hand shield-alert flag arrow-down-right scan chart-column-increasing""".split()


def main():
    icons = {}
    for name in ICONS:
        svg = LIB / "lucide/icons" / f"{name}.svg"
        if not svg.exists():
            print("unused", name)
            continue
        text = svg.read_text()
        lines = re.search(r"<svg\b[^>]*>(.*?)</svg>", text, re.S).group(1)
        icons[name] = "".join(v.strip() for v in lines.strip().splitlines())
    dump(ART / "icons.json", icons)
    font = TTFont(LIB / "font/dist/web/variable/woff2/PretendardGOVVariable.woff2", recalcTimestamp=False)
    opts = subset.Options()
    opts.layout_features = ["kern", "liga", "locl", "tnum"]
    opts.name_IDs = ["*"]
    ss = subset.Subsetter(options=opts)
    txt = "".join(p.read_text() for p in SRC_UI.glob("*") if p.suffix in (".js", ".html", ".css"))
    txt += (private(8) / "demo.json").read_text() + (ART / "basemap.json").read_text()
    ss.populate(unicodes=set(range(32, 255)) | set(ord(c) for c in txt))
    ss.subset(font)
    # The upstream OFL reserves its name. Use a distinct family for the derivative.
    for item in font["name"].names:
        if item.nameID in [1, 3, 4, 6, 16, 21, 25]:
            item.string = ("AquaReviewKR" if item.nameID in [6, 25] else "Aqua Review KR").encode(
                item.getEncoding()
            )
    font.flavor = "woff2"
    font.save(ART / "aqua-kr.woff2")
    print(len(icons), "icons,", (ART / "aqua-kr.woff2").stat().st_size, "font bytes")


if __name__ == "__main__":
    main()
