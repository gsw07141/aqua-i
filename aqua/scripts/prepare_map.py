"""Optional rebuild of the simplified local basemap from dated OpenFreeMap MVTs.

The dashboard needs only the finished paths. Geometries are credited in the map,
in the data file and in the offline notices. Projection coordinates use 1000 CSS
units for the visible height with the same scale on both axes.
"""

import gzip
import math
import subprocess
from collections import defaultdict

import mapbox_vector_tile
from shapely import make_valid, union_all
from shapely.affinity import affine_transform
from shapely.geometry import box, shape

from core import *

VINTAGE = "20261227_080001_pt"
ZOOM = 12
ATTRIBUTION = "OpenFreeMap · © OpenMapTiles · Data from © OpenStreetMap contributors, ODbL 1.0"
BASE = "https://tiles.openfreemap.org/planet/" + VINTAGE + "/12/"
VIEW = box(-1245, -500, 1245, 500)
CACHE_MAP = CACHE / "maps"
ASSETS = DIRS[9] / "assets"


def xy(lon, lat):
    return (
        (180 + lon) / 360 * 2**ZOOM,
        (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * 2 ** (ZOOM - 1),
    )


CENTER = xy(127.525, 36.441)
SCALE = 1000 / (xy(0, 36.337)[1] - xy(0, 36.545)[1])


def svg_path(geom):
    if geom.is_empty:
        return ""

    def path(coords):
        a = []
        for x, y in coords:
            r = f"{round(x)},{round(y)}"
            if not a or a[-1] != r:
                a.append(r)
        return ("M" + " ".join(a)) if len(a) > 1 else ""

    if geom.geom_type == "Polygon":
        outer = path(geom.exterior.coords)
        return (
            (outer + "Z" + "".join(p + "Z" for ring in geom.interiors if (p := path(ring.coords))))
            if outer
            else ""
        )
    if geom.geom_type in ("LineString", "LinearRing"):
        return path(geom.coords)
    if hasattr(geom, "geoms"):
        return "".join(map(svg_path, geom.geoms))
    return ""


def extract():
    layers = defaultdict(list)
    places, sources = {}, {}
    chosen = [
        "대전광역시",
        "세종특별자치시",
        "금남면",
        "대덕구",
        "옥천읍",
        "군북면",
        "남이면",
        "현도면",
        "회남면",
        "회인면",
        "문의면",
        "가덕면",
        "안내면",
        "안남면",
        "추부면",
        "군서면",
        "부강면",
        "수한면",
        "남일면",
        "연동면",
        "동구",
        "유성구",
        "대청호",
        "금강",
        "용담리",
        "신탄진동",
        "대청동",
    ]
    CACHE_MAP.mkdir(exist_ok=True, parents=True)
    for x in range(3495, 3503):
        for y in range(1600, 1604):
            tile = CACHE_MAP / f"12-{x}-{y}.pbf"
            if not tile.exists():
                subprocess.run(
                    [
                        "curl",
                        "-fsSL",
                        "--compressed",
                        "--retry",
                        "2",
                        "--max-time",
                        "30",
                        "-o",
                        str(tile),
                        f"{BASE}{x}/{y}.pbf",
                    ],
                    check=True,
                )
            sources[tile.name] = sha(tile)
            raw = tile.read_bytes()
            obj = mapbox_vector_tile.decode(
                gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw,
                default_options={"y_coord_down": True},
            )
            ox = (x - CENTER[0]) * SCALE
            oy = (y - CENTER[1]) * SCALE
            clip = box(ox, oy, ox + SCALE, oy + SCALE).intersection(VIEW)
            for layer in [
                "water",
                "waterway",
                "landcover",
                "landuse",
                "transportation",
                "boundary",
                "place",
                "water_name",
            ]:
                if layer not in obj:
                    continue
                scale = SCALE / obj[layer]["extent"]
                for f in obj[layer]["features"]:
                    prop = f["properties"]
                    kind = prop.get("class")
                    if layer == "landcover" and kind not in ["wood", "farmland", "grass"]:
                        continue
                    if layer == "landuse" and kind != "residential":
                        continue
                    if layer == "waterway" and kind not in ["river", "canal"]:
                        continue
                    if layer == "transportation" and kind not in [
                        "motorway",
                        "trunk",
                        "primary",
                        "secondary",
                        "tertiary",
                        "minor",
                        "rail",
                    ]:
                        continue
                    if layer in ["place", "water_name"] and prop.get("name") not in chosen:
                        continue
                    if layer == "boundary" and int(prop.get("admin_level", 99)) > 6:
                        continue
                    g = affine_transform(shape(f["geometry"]), [scale, 0, 0, scale, ox, oy])
                    if not g.is_valid:
                        g = make_valid(g)
                    g = g.intersection(clip)
                    if g.is_empty:
                        continue
                    if layer in ["place", "water_name"]:
                        if g.geom_type == "Point":
                            places[prop["name"]] = [round(g.x), round(g.y)]
                        continue
                    if layer == "transportation":
                        key = {
                            "rail": "rail",
                            "motorway": "major",
                            "trunk": "major",
                            "primary": "road",
                            "secondary": "road",
                        }.get(kind, "minor")
                    elif layer == "landcover":
                        key = "wood" if kind == "wood" else "field"
                    else:
                        key = layer
                    layers[key].append(g)
    print("map labels", places, flush=True)
    paths = {}
    for name, features in sorted(layers.items()):
        poly = name in ["water", "landuse", "wood", "field"]
        merged = union_all(features, grid_size=0.1) if poly else None
        if poly:
            keep = [
                v for v in getattr(merged, "geoms", [merged]) if v.area > (3 if name == "water" else 65)
            ]
            paths[name] = "".join(svg_path(p.simplify(0.85 if name == "water" else 2.4)) for p in keep)
        else:
            paths[name] = "".join(svg_path(p.simplify(1.75)) for p in features if p.length > 2)
    check(len(paths["water"]) > 4000, "수면 경계 확인")
    print({key: len(val) for key, val in paths.items()})
    content = dict(
        attribution=ATTRIBUTION,
        vintage=VINTAGE,
        origin=CENTER,
        zoom=ZOOM,
        scale=SCALE,
        paths=paths,
        spots=places,
    )
    dump(ASSETS / "basemap.json", content)
    dump(ASSETS / "tile_sources.json", dict(url=BASE, files=sources))


if __name__ == "__main__":
    extract()
