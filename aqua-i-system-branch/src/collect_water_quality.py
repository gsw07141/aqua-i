#!/usr/bin/env python3
r"""국립환경과학원 수질 DB(물환경 수질측정망)에서 대청호 세 지점의 수질 자료를 받는다 (FR-01, FR-04, FR-06).

받는 곳: https://apis.data.go.kr/1480523/WaterQualityService/getWaterMeasuringList
지점:   회남 3008B30, 추동 3008B40, 문의 3008B50 (호소수 측정망 코드)

인증키는 코드나 명령줄에 적지 않는다. 글자만 한 줄 들어 있는 파일로 넘기거나 환경변수 DATA_GO_KR_KEY 로 준다.
키는 화면에 찍지 않고 파일에도 남기지 않는다.

쓰는 파일 (data/raw/water_quality/)
  xml/daecheong_YYYYMM.xml              받은 원문 (다시 돌리면 있는 달은 건너뛴다)
  daecheong_water_quality_YYYY_YYYY.csv 한 표로 합친 것
  download_log.csv                      달마다 받은 시각, 건수, 상태

실행:  python src/collect_water_quality.py --key-file "C:\Users\이름\aqua_key\datago_key.txt"
       python src/collect_water_quality.py --key-file ... --start 2017 --end 2026
"""
from __future__ import annotations

import argparse
import csv
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = "apis.data.go.kr"
BASE = f"https://{HOST}/1480523/WaterQualityService/getWaterMeasuringList"
SITES = {"회남": "3008B30", "추동": "3008B40", "문의": "3008B50"}
OK_CODES = {"0", "00", "0000", "NORMAL_SERVICE", "INFO-000"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(year: int, month: int, key_source: dict, rows: int = 500, page: int = 1):
    """한 달치를 받아 (상태, 원문 bytes 또는 None)을 돌려준다. 키는 이 함수 안에서만 읽는다."""
    kf = key_source.get("file")
    key = (Path(kf).read_text(encoding="utf-8-sig").strip() if kf else os.environ.get("DATA_GO_KR_KEY", "")).strip()
    if not key:
        return "키 없음", None
    q = urllib.parse.urlencode({"ServiceKey": urllib.parse.unquote(key), "ptNoList": ",".join(SITES.values()), "wmyrList": str(year),
                                "wmodList": f"{month:02d}", "pageNo": page, "numOfRows": rows, "resultType": "XML"})
    url = f"{BASE}?{q}"
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname != HOST or parts.username:
        return "주소 오류", None
    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=30) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}", None
    except Exception as e:                                   # 주소에 키가 들어 있으므로 오류 내용은 찍지 않는다
        return type(e).__name__, None
    if key.encode() in body or urllib.parse.unquote(key).encode() in body:
        return "응답에 키가 섞여 있어 버림", None
    return "OK", body


def parse(body: bytes):
    """(결과 코드, 전체 건수, 행 목록). 행은 응답의 item 태그를 그대로 옮긴 것이다."""
    root = ET.fromstring(body)
    code = (root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or "").strip()
    total = int((root.findtext(".//totalCount") or "0").strip() or 0)
    items = [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]
    return code, total, items


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key-file", default=None, help="인증키만 한 줄 들어 있는 텍스트 파일 (없으면 환경변수 DATA_GO_KR_KEY)")
    ap.add_argument("--start", type=int, default=2017); ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--base", default=str(HERE.parent), help="data/ 를 쓸 폴더")
    a = ap.parse_args()
    out = Path(a.base) / "data" / "raw" / "water_quality"; xml_dir = out / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    src = {"file": a.key_file}
    log, rows = [], []
    for y in range(a.start, a.end + 1):
        for m in range(1, 13):
            f = xml_dir / f"daecheong_{y}{m:02d}.xml"
            if f.exists():
                status, body = "저장본 사용", f.read_bytes()
            else:
                status, body = fetch(y, m, src)
                time.sleep(0.3)
            n, total, code = 0, 0, ""
            if body is not None:
                try:
                    code, total, items = parse(body)
                except ET.ParseError:
                    status, items = "XML 아님", []
                if code in OK_CODES or items:
                    if not f.exists():
                        f.write_bytes(body)
                    rows += items; n = len(items)
                elif status in ("OK", "저장본 사용"):
                    status = f"결과 코드 {code or '없음'}"
            log.append({"연월": f"{y}{m:02d}", "상태": status, "받은_행": n, "전체_건수": total, "받은_시각": datetime.now().isoformat(timespec="seconds")})
            print(f"{y}-{m:02d}: {status}, {n}행" + (" (전체 건수가 더 많음: numOfRows 를 늘려야 함)" if total > n else ""))
            if status in ("키 없음", "HTTP 401", "HTTP 403"):
                print("인증키를 확인한다. 승인 직후에는 1~2시간 뒤부터 되는 경우가 있다."); break
        else:
            continue
        break
    with open(out / "download_log.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0])); w.writeheader(); w.writerows(log)
    if rows:
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with open(out / f"daecheong_water_quality_{a.start}_{a.end}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
        print(f"\n합친 표: {len(rows)}행, {len(cols)}열 → {out}")
    else:
        print("\n받은 행이 없다. download_log.csv 의 상태를 본다.")


if __name__ == "__main__":
    main()
