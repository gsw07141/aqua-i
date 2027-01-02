#!/usr/bin/env python3
r"""대청호 상류 하천 지점의 수질·유량(수질측정망)과 수질자동측정망 자료를 받는다.

둘 다 이미 승인받은 "국립환경과학원 수질 DB" API 안의 기능이다.
  river  getWaterMeasuringList          수질측정망. 지점 코드(ptNoList), 연도, 월
  auto   getRealTimeWaterQualityList    수질자동측정망. 측정소 코드(siteId), 시작·종료 시각
API 설명서에 적힌 공개 주기: 수질측정망은 약 2개월 전 자료까지, 수질자동측정망은 3개월 전 자료까지 (월 1회 갱신).
그래서 최근 2~3개월은 비어 있는 것이 정상이다. 예측 입력으로 쓸 때는 같은 지연을 적용해야 한다.

지점 (--what river)
  금강 본류   옥천 3006A10, 이원 3006A05
  보청천      보청천3 3007A40, 보청천4 3007A50
  유입 지류   추풍천 3008A05, 옥천천 3008A10, 회인천 3008A20, 주원천 3008A30, 품곡천 3008A50
측정소 (--what auto)
  대청호 S03003, 장계 S03007, 옥천천 S03010, 이원 S03011, 현도 S03009

인증키는 코드나 명령줄에 적지 않는다. 글자만 한 줄 들어 있는 파일로 넘기거나 환경변수 DATA_GO_KR_KEY 로 준다.

쓰는 파일  data/raw/upstream/river/  xml/, upstream_river_YYYY_YYYY.csv, download_log.csv
           data/raw/upstream/auto/   xml/, upstream_auto_YYYY_YYYY.csv, download_log.csv
실행:  python collect_upstream.py --what river --key-file "C:\Users\gsw07\datago_key.txt" --base .
       python collect_upstream.py --what auto  --key-file "C:\Users\gsw07\datago_key.txt" --base .
"""
from __future__ import annotations

import argparse
import calendar
import csv
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = "apis.data.go.kr"
ROOT = f"https://{HOST}/1480523/WaterQualityService/"
RIVER = {"옥천": "3006A10", "이원": "3006A05", "보청천3": "3007A40", "보청천4": "3007A50", "추풍천": "3008A05",
         "옥천천": "3008A10", "회인천": "3008A20", "주원천": "3008A30", "품곡천": "3008A50"}
AUTO = {"대청호": "S03003", "장계": "S03007", "옥천천": "S03010", "이원": "S03011", "현도": "S03009"}
OK_CODES = {"0", "00", "0000", "NORMAL_SERVICE", "INFO-000"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(op: str, params: dict, key_source: dict):
    """(상태, 원문 bytes 또는 None). 키는 이 함수 안에서만 읽는다."""
    kf = key_source.get("file")
    key = (Path(kf).read_text(encoding="utf-8-sig").strip() if kf else os.environ.get("DATA_GO_KR_KEY", "")).strip()
    if not key:
        return "키 없음", None
    url = f"{ROOT}{op}?" + urllib.parse.urlencode({"ServiceKey": urllib.parse.unquote(key), **params, "resultType": "XML"})
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname != HOST or parts.username:
        return "주소 오류", None
    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=60) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}", None
    except Exception as e:                                   # 주소에 키가 들어 있으므로 오류 내용은 찍지 않는다
        return type(e).__name__, None
    if key.encode() in body or urllib.parse.unquote(key).encode() in body:
        return "응답에 키가 섞여 있어 버림", None
    return "OK", body


def parse(body: bytes):
    root = ET.fromstring(body)
    code = (root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or "").strip()
    total = int((root.findtext(".//totalCount") or "0").strip() or 0)
    return code, total, [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]


def month_pages(what, codes, y, m, src, xml_dir):
    """한 달치를 쪽마다 받아 (상태, 행 목록, 전체 건수). 받은 원문은 저장하고, 있으면 다시 받지 않는다."""
    rows, page, total, status = [], 1, 0, "OK"
    while True:
        f = xml_dir / f"{what}_{y}{m:02d}_p{page}.xml"
        if f.exists():
            body = f.read_bytes()
        else:
            if what == "river":
                status, body = fetch("getWaterMeasuringList", {"ptNoList": ",".join(codes), "wmyrList": str(y), "wmodList": f"{m:02d}", "pageNo": page, "numOfRows": 500}, src)
            else:
                last = calendar.monthrange(y, m)[1]
                status, body = fetch("getRealTimeWaterQualityList", {"siteId": ",".join(codes), "startDate": f"{y}{m:02d}01000000",
                                                                     "endDate": f"{y}{m:02d}{last:02d}235959", "pageNo": page, "numOfRows": 1000}, src)
            time.sleep(0.3)
        if body is None:
            return status, rows, total
        try:
            code, total, items = parse(body)
        except ET.ParseError:
            return "XML 아님", rows, total
        if not (code in OK_CODES or items):
            return f"결과 코드 {code or '없음'}", rows, total
        if not f.exists() and items:
            f.write_bytes(body)
        rows += items
        if not items or len(rows) >= total or page >= 40:
            return status, rows, total
        page += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--what", choices=["river", "auto"], default="river")
    ap.add_argument("--key-file", default=None, help="인증키만 한 줄 들어 있는 텍스트 파일 (없으면 환경변수 DATA_GO_KR_KEY)")
    ap.add_argument("--start", type=int, default=2017); ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--codes", default=None, help='지점을 바꿀 때: "옥천=3006A10,이원=3006A05"')
    ap.add_argument("--base", default=str(HERE.parent), help="data/ 를 쓸 폴더")
    a = ap.parse_args()
    codes = dict(x.split("=") for x in a.codes.split(",")) if a.codes else (RIVER if a.what == "river" else AUTO)
    out = Path(a.base) / "data" / "raw" / "upstream" / a.what; xml_dir = out / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    src = {"file": a.key_file}; today = date.today()
    log, rows, stop = [], [], False
    for y in range(a.start, min(a.end, today.year) + 1):
        got = 0
        for m in range(1, 13):
            if date(y, m, 1) > today:
                break
            status, items, total = month_pages(a.what, list(codes.values()), y, m, src, xml_dir)
            rows += items; got += len(items)
            log.append({"연월": f"{y}{m:02d}", "상태": status, "받은_행": len(items), "전체_건수": total, "받은_시각": datetime.now().isoformat(timespec="seconds")})
            if total > len(items):
                print(f"{y}-{m:02d}: 전체 {total}건 중 {len(items)}건만 받음")
            if status in ("키 없음", "HTTP 401", "HTTP 403") or status.startswith("결과 코드"):
                print(f"{y}-{m:02d}: {status}. 인증키와 활용 승인을 확인한다."); stop = True; break
        print(f"{y}년: {got}행")
        if stop: break
    with open(out / "download_log.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0])); w.writeheader(); w.writerows(log)
    if rows:
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with open(out / f"upstream_{a.what}_{a.start}_{a.end}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
        print(f"\n합친 표: {len(rows)}행, {len(cols)}열 → {out}")
    else:
        print("\n받은 행이 없다. download_log.csv 의 상태를 본다.")


if __name__ == "__main__":
    main()
