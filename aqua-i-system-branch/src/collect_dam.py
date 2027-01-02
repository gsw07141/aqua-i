#!/usr/bin/env python3
r"""한국수자원공사 수문 운영 정보 API에서 대청댐의 일별 수문 자료를 받는다 (FR-03).

받는 곳: https://apis.data.go.kr/B500001/dam/sluicePresentCondition/delist
댐:     대청댐 3008110. 바꾸려면 --damcode
항목:   obsryymtde(일자), lowlevel(댐수위 EL.m), prcptqy(강우량 mm), inflowqy(유입량 ㎥/s),
        totdcwtrqy(총방류량 ㎥/s), rsvwtqy(저수량 백만㎥), rsvwtrt(저수율 %)

인증키는 코드나 명령줄에 적지 않는다. 글자만 한 줄 들어 있는 파일로 넘기거나 환경변수 DATA_GO_KR_KEY 로 준다.
키는 화면에 찍지 않고 파일에도 남기지 않는다.

쓰는 파일 (data/raw/dam/)
  xml/<댐코드>_YYYYMM.xml            받은 원문 (다시 돌리면 지난 달은 건너뛰고 이번 달만 새로 받는다)
  daecheong_dam_YYYY_YYYY.csv        한 표로 합친 것
  download_log.csv                   달마다 받은 시각, 건수, 상태

실행:  python collect_dam.py --key-file "자료\datago_key.txt" --base .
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
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = "apis.data.go.kr"
BASE = f"https://{HOST}/B500001/dam/sluicePresentCondition/delist"
DAMCODE = "3008110"
OK_CODES = {"0", "00", "0000", "NORMAL_SERVICE", "INFO-000"}
NO_DATA = {"03", "NODATA_ERROR"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(dam: str, start: str, end: str, key_source: dict, rows: int = 40, page: int = 1):
    """한 댐의 start~end(YYYY-MM-DD) 일자료를 받아 (상태, 원문 bytes 또는 None)을 돌려준다. 키는 이 함수 안에서만 읽는다."""
    kf = key_source.get("file")
    key = (Path(kf).read_text(encoding="utf-8-sig").strip() if kf else os.environ.get("DATA_GO_KR_KEY", "")).strip()
    if not key:
        return "키 없음", None
    q = urllib.parse.urlencode({"serviceKey": urllib.parse.unquote(key), "pageNo": page, "numOfRows": rows,
                                "_type": "xml", "damcode": dam, "stdt": start, "eddt": end})
    url = f"{BASE}?{q}"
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
    """(결과 코드, 전체 건수, 행 목록). 행은 응답의 item 태그를 그대로 옮긴 것이다."""
    root = ET.fromstring(body)
    code = (root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or "").strip()
    total = int((root.findtext(".//totalCount") or "0").strip() or 0)
    items = [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]
    return code, total, items


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key-file", default=None, help="인증키만 한 줄 들어 있는 텍스트 파일 (없으면 환경변수 DATA_GO_KR_KEY)")
    ap.add_argument("--start", type=int, default=2016, help="2017년 1월의 직전 며칠 평균을 내려고 2016년부터 받는다")
    ap.add_argument("--end", type=int, default=2026)
    ap.add_argument("--damcode", default=DAMCODE, help="댐코드 (대청댐 3008110)")
    ap.add_argument("--base", default=str(HERE.parent), help="data/ 를 쓸 폴더")
    a = ap.parse_args()
    out = Path(a.base) / "data" / "raw" / "dam"; xml_dir = out / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    src = {"file": a.key_file}
    today = date.today()
    log, rows, stop, got = [], [], False, 0
    for y in range(a.start, min(a.end, today.year) + 1):
        for mth in range(1, 13):
            if date(y, mth, 1) > today:
                break
            last = min(date(y, mth, calendar.monthrange(y, mth)[1]), today)
            f = xml_dir / f"{a.damcode}_{y}{mth:02d}.xml"
            if f.exists() and (y, mth) < (today.year, today.month):
                status, body = "저장본 사용", f.read_bytes()
            else:
                status, body = fetch(a.damcode, f"{y}-{mth:02d}-01", last.isoformat(), src)
                time.sleep(0.2)
            n, total, rc, items = 0, 0, "", []
            if body is not None:
                try:
                    rc, total, items = parse(body)
                except ET.ParseError:
                    status = "XML 아님"
                if rc in OK_CODES or items:
                    f.write_bytes(body)
                    rows.extend({"damcode": a.damcode, **it} for it in items)
                    n = len(items); got += n
                elif rc in NO_DATA:
                    status = "자료 없음"
                elif status in ("OK", "저장본 사용"):
                    status = f"결과 코드 {rc or '없음'}"
            log.append({"댐코드": a.damcode, "연월": f"{y}{mth:02d}", "상태": status, "받은_행": n, "전체_건수": total,
                        "받은_시각": datetime.now().isoformat(timespec="seconds")})
            if total > n:
                print(f"{y}-{mth:02d}: 전체 {total}건 중 {n}건만 받음 (numOfRows 를 늘려야 함)")
            if status in ("키 없음", "HTTP 401", "HTTP 403") or status.startswith("결과 코드"):
                print(f"{y}-{mth:02d}: {status}. 인증키와 활용 승인을 확인한다. 승인 직후에는 1~2시간 뒤부터 되는 경우가 있다.")
                stop = True; break
        if stop: break
        print(f"{y}년: 누적 {got}행")
    with open(out / "download_log.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0])); w.writeheader(); w.writerows(log)
    if rows:
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with open(out / f"daecheong_dam_{a.start}_{a.end}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
        print(f"\n합친 표: {len(rows)}행, {len(cols)}열 → {out}")
    else:
        print("\n받은 행이 없다. download_log.csv 의 상태를 본다.")


if __name__ == "__main__":
    main()
