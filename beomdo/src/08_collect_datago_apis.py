"""08 | Automated data.go.kr 5-API Collector (K16 Water Quality, K15 Algae, ASOS, K17 Effluent, K18 Sludge).

Reads API key strictly from env DATA_GO_KR_KEY or ~/.datago_key (NEVER prints or logs the key).
Saves raw XML + parsed tidy CSVs directly onto the 8TB HDD (/mnt/archive/home/beomdo/raw/aqua-i/datago_apis/).

Usage:
    python beomdo/src/08_collect_datago_apis.py --probe
    python beomdo/src/08_collect_datago_apis.py --fetch K16 K15 ASOS K17 --start-year 2016 --end-year 2026
"""

from __future__ import annotations

import argparse
import os
import time
import xml.etree.ElementTree as ET
from calendar import monthrange
from pathlib import Path

import pandas as pd
import requests

API_BASE = "https://apis.data.go.kr/"
OUT_8TB = Path("/mnt/archive/home/beomdo/raw/aqua-i/datago_apis")

# Official Daecheong Reservoir station codes (from K03 manual p.25 & WAMIS)
G_CODES = {"회남": "3008G30", "추동": "3008G40", "문의": "3008G50"}
B_CODES = {
    "회남인근(대청댐5)": "3008B30",
    "추동인근(대청댐1)": "3008B40",
    "문의인근(대청댐3)": "3008B50",
    "대청댐4": "3008B10",
    "대청댐6": "3008B20",
    "대청댐2": "3008B60",
}
ASOS_STATIONS = {"청주": "131", "대전": "133", "보은": "226"}
DAM_CODE = "3008110"

ENDPOINTS = {
    "K16": ("1480523/WaterQualityService/getWaterMeasuringList", "ServiceKey"),
    "K15": ("1480523/nieragainstalgae/algaePreMeasure", "serviceKey"),
    "ASOS": ("1360000/AsosDalyInfoService/getWthrDataList", "ServiceKey"),
    "K17": ("B500001/dam/effluent/effluentlist", "serviceKey"),
    "K18": ("B500001/waterways/sludge/waterwayssludgelist", "serviceKey"),
}


def load_api_key() -> str:
    k = os.getenv("DATA_GO_KR_KEY")
    if k:
        return k.strip()
    p = Path.home() / ".datago_key"
    if p.exists():
        return p.read_text(encoding="utf-8").strip()
    raise SystemExit("API 키를 찾을 수 없습니다. DATA_GO_KR_KEY 환경변수 또는 ~/.datago_key를 확인하세요.")


def parse_xml_items(content: bytes) -> tuple[str, str, int, list[dict]]:
    root = ET.fromstring(content)
    for node in root.iter():
        if "}" in node.tag:
            node.tag = node.tag.split("}", 1)[1]
    rc = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or "UNKNOWN"
    rm = root.findtext(".//resultMsg") or root.findtext(".//returnAuthMsg") or ""
    tc_txt = root.findtext(".//totalCount")
    total = int(tc_txt) if tc_txt and tc_txt.isdigit() else 0
    items = []
    for it in root.findall(".//item"):
        items.append({child.tag: (child.text.strip() if child.text else "") for child in it})
    return rc, rm, total, items


def probe_all(key: str):
    """Safely probe all 5 endpoints with a single lightweight request each."""
    tests = [
        ("K16", {"ptNoList": "3008B40", "wmyrList": "2025", "wmodList": "08", "pageNo": 1, "numOfRows": 5, "resultType": "XML"}),
        ("K15", {"ptNoList": "3008G40", "wmyrList": "2025", "wmodList": "08", "pageNo": 1, "numOfRows": 5, "resultType": "XML"}),
        ("ASOS", {"dataType": "XML", "dataCd": "ASOS", "dateCd": "DAY", "stnIds": "133", "startDt": "20250801", "endDt": "20250805", "pageNo": 1, "numOfRows": 5}),
        ("K17", {"damcd": DAM_CODE, "stdt": "2025", "pageNo": 1, "numOfRows": 5, "_type": "xml"}),
        ("K18", {"fcode": "114", "stdt": "202508", "eddt": "202508", "pageNo": 1, "numOfRows": 5, "_type": "xml"}),
    ]
    print("=== data.go.kr 5-API PROBE ===")
    ok_list = []
    for code, params in tests:
        route, key_field = ENDPOINTS[code]
        try:
            r = requests.get(API_BASE + route, params={**params, key_field: key}, timeout=15)
            rc, rm, total, items = parse_xml_items(r.content)
            status = "OK" if r.status_code == 200 and rc in ("0", "00", "0000", "NORMAL_SERVICE") else "WAIT/ERR"
            if status == "OK":
                ok_list.append(code)
            print(f"  [{status:8s}] {code:4s} | HTTP {r.status_code} | code={rc} | total={total} | items={len(items)} | msg={rm}")
        except Exception as e:
            print(f"  [ERROR   ] {code:4s} | {type(e).__name__}: {str(e)[:80]}")
    return ok_list


def fetch_k16_water_quality(key: str, start_year: int, end_year: int):
    """Fetch NIER B-network water quality (T-N, T-P, DO, pH, Turbidity, Chl-a) for all 6 Daecheong B-stations."""
    route, key_field = ENDPOINTS["K16"]
    raw_dir = OUT_8TB / "K16_xml"
    raw_dir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    pt_list = ",".join(B_CODES.values())
    for y in range(start_year, end_year + 1):
        for m in range(1, 13):
            ym = f"{y}{m:02d}"
            cache_xml = raw_dir / f"daecheong_{ym}_p1.xml"
            if cache_xml.exists():
                content = cache_xml.read_bytes()
            else:
                params = {
                    "ptNoList": pt_list,
                    "wmyrList": str(y),
                    "wmodList": f"{m:02d}",
                    "pageNo": 1,
                    "numOfRows": 500,
                    "resultType": "XML",
                    key_field: key,
                }
                r = requests.get(API_BASE + route, params=params, timeout=25)
                if r.status_code != 200 or key.encode() in r.content:
                    print(f"  K16 {ym}: HTTP {r.status_code} skipped")
                    continue
                content = r.content
                cache_xml.write_bytes(content)
                time.sleep(0.25)
            rc, _, _, items = parse_xml_items(content)
            if rc in ("0", "00", "0000", "NORMAL_SERVICE"):
                all_rows.extend(items)
    if all_rows:
        df = pd.DataFrame(all_rows).drop_duplicates()
        out_csv = OUT_8TB / f"K16_daecheong_water_quality_{start_year}_{end_year}.csv"
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
        print(f"Saved K16 tidy CSV: {out_csv} shape={df.shape}")


def safe_get(url: str, params: dict, timeout: int = 25, retries: int = 3):
    for attempt in range(retries):
        try:
            return requests.get(url, params=params, timeout=timeout)
        except requests.RequestException:
            if attempt == retries - 1:
                return None
            time.sleep(1.5 * (attempt + 1))
    return None


def fetch_k15_algae(key: str, start_year: int, end_year: int):
    """Fetch NIER official algal alert observations for Hoenam, Chudong, Munui."""
    route, key_field = ENDPOINTS["K15"]
    raw_dir = OUT_8TB / "K15_xml"
    raw_dir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for site, gcode in G_CODES.items():
        for y in range(start_year, end_year + 1):
            for m in range(1, 13):
                ym = f"{y}{m:02d}"
                cache_xml = raw_dir / f"{gcode}_{ym}.xml"
                if cache_xml.exists():
                    content = cache_xml.read_bytes()
                else:
                    params = {
                        "ptNoList": gcode,
                        "wmyrList": str(y),
                        "wmodList": f"{m:02d}",
                        "pageNo": 1,
                        "numOfRows": 100,
                        "resultType": "XML",
                        key_field: key,
                    }
                    r = safe_get(API_BASE + route, params=params, timeout=25)
                    if r is None or r.status_code != 200 or key.encode() in r.content:
                        continue
                    content = r.content
                    cache_xml.write_bytes(content)
                    time.sleep(0.20)
                rc, _, _, items = parse_xml_items(content)
                if rc in ("0", "00", "0000", "NORMAL_SERVICE"):
                    for it in items:
                        it["_site_id"] = site
                    all_rows.extend(items)
    if all_rows:
        df = pd.DataFrame(all_rows).drop_duplicates()
        out_csv = OUT_8TB / f"K15_daecheong_algae_{start_year}_{end_year}.csv"
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
        print(f"Saved K15 tidy CSV: {out_csv} shape={df.shape}")


def fetch_asos(key: str, start_year: int, end_year: int):
    """Fetch KMA official ASOS daily meteorology (incl. solar radiation & exact rain flags) for 3 stations."""
    route, key_field = ENDPOINTS["ASOS"]
    raw_dir = OUT_8TB / "ASOS_xml"
    raw_dir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for city, stn in ASOS_STATIONS.items():
        for y in range(start_year, end_year + 1):
            end_dt = f"{y}1231" if y < 2026 else "20261216"
            cache_xml = raw_dir / f"asos_{stn}_{y}.xml"
            if cache_xml.exists():
                content = cache_xml.read_bytes()
            else:
                params = {
                    "dataType": "XML",
                    "dataCd": "ASOS",
                    "dateCd": "DAY",
                    "stnIds": stn,
                    "startDt": f"{y}0101",
                    "endDt": end_dt,
                    "pageNo": 1,
                    "numOfRows": 400,
                    key_field: key,
                }
                r = requests.get(API_BASE + route, params=params, timeout=25)
                if r.status_code != 200 or key.encode() in r.content:
                    continue
                content = r.content
                cache_xml.write_bytes(content)
                time.sleep(0.25)
            rc, _, _, items = parse_xml_items(content)
            if rc in ("0", "00", "0000", "NORMAL_SERVICE"):
                for it in items:
                    it["_city"] = city
                all_rows.extend(items)
    if all_rows:
        df = pd.DataFrame(all_rows).drop_duplicates()
        out_csv = OUT_8TB / f"ASOS_3stations_daily_{start_year}_{end_year}.csv"
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
        print(f"Saved ASOS tidy CSV: {out_csv} shape={df.shape}")


def fetch_k17_effluent(key: str, start_year: int, end_year: int):
    """Fetch K-water Daecheong Dam monthly effluent water quality."""
    route, key_field = ENDPOINTS["K17"]
    raw_dir = OUT_8TB / "K17_xml"
    raw_dir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for y in range(start_year, end_year + 1):
        cache_xml = raw_dir / f"dam_{DAM_CODE}_{y}.xml"
        if cache_xml.exists():
            content = cache_xml.read_bytes()
        else:
            params = {"damcd": DAM_CODE, "stdt": str(y), "pageNo": 1, "numOfRows": 100, "_type": "xml", key_field: key}
            r = requests.get(API_BASE + route, params=params, timeout=25)
            if r.status_code != 200 or key.encode() in r.content:
                continue
            content = r.content
            cache_xml.write_bytes(content)
            time.sleep(0.25)
        rc, _, _, items = parse_xml_items(content)
        if rc in ("0", "00", "0000", "NORMAL_SERVICE"):
            all_rows.extend(items)
    if all_rows:
        df = pd.DataFrame(all_rows).drop_duplicates()
        out_csv = OUT_8TB / f"K17_daecheong_effluent_{start_year}_{end_year}.csv"
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
        print(f"Saved K17 tidy CSV: {out_csv} shape={df.shape}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="Probe all 5 endpoints safely")
    ap.add_argument("--fetch", nargs="*", choices=["K16", "K15", "ASOS", "K17"], default=[])
    ap.add_argument("--start-year", type=int, default=2016)
    ap.add_argument("--end-year", type=int, default=2026)
    args = ap.parse_args()

    OUT_8TB.mkdir(parents=True, exist_ok=True)
    key = load_api_key()
    if args.probe or not args.fetch:
        probe_all(key)
    for code in args.fetch:
        print(f"\n=== FETCHING {code} ({args.start_year}~{args.end_year}) ===")
        if code == "K16":
            fetch_k16_water_quality(key, args.start_year, args.end_year)
        elif code == "K15":
            fetch_k15_algae(key, args.start_year, args.end_year)
        elif code == "ASOS":
            fetch_asos(key, args.start_year, args.end_year)
        elif code == "K17":
            fetch_k17_effluent(key, args.start_year, args.end_year)


if __name__ == "__main__":
    main()
