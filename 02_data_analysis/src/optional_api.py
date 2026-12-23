"""승인된 공공데이터포털 API를 한 달 단위로 내려받아 별도 보존한다."""

import argparse
import json
import os
import time
import xml.etree.ElementTree as ET
from calendar import monthrange

import requests

from download_data import http
from utils import EXT, append, digest, now

BASE = "https://apis.data.go.kr/"
ENDPOINTS = {
    "K15": ("1480523/nieragainstalgae/algaePreMeasure", "serviceKey", 15126738),
    "K16": ("1480523/WaterQualityService/getWaterMeasuringList", "ServiceKey", 15081073),
    "K17": ("B500001/dam/effluent/effluentlist", "serviceKey", 15099032),
    "K18": ("B500001/waterways/sludge/waterwayssludgelist", "serviceKey", 15064529),
    "asos": ("1360000/AsosDalyInfoService/getWthrDataList", "ServiceKey", 15059093),
    "dam": ("B500001/dam/sluicePresentCondition/delist", "serviceKey", 15099110),
}


def params(code, year, month, station):
    y, m = str(year), f"{month:02d}"
    end = monthrange(year, month)[1]
    if code in ("K15", "K16"):
        return {"ptNoList": station, "wmyrList": y, "wmodList": m, "resultType": "XML"}
    if code == "asos":
        return {
            "dataType": "XML",
            "dataCd": "ASOS",
            "dateCd": "DAY",
            "stnIds": station,
            "startDt": y + m + "01",
            "endDt": y + m + str(end),
        }
    if code == "dam":
        return {"damcode": station, "stdt": f"{y}-{m}-01", "eddt": f"{y}-{m}-{end}", "_type": "xml"}
    if code == "K17":
        return {"damcd": station, "stdt": y, "_type": "xml"}
    return {"fcode": station, "stdt": y + m, "eddt": y + m, "_type": "xml"}


def parse(payload):
    root = ET.fromstring(payload)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    result = root.findtext(".//resultCode")
    if result not in ("0", "00", "0000", "NORMAL_SERVICE"):
        raise ValueError("API 오류 또는 헤더 불명")
    total = int(root.findtext(".//totalCount"))
    return total, len(root.findall(".//item"))


def collect(code, year, month, station):
    key = os.getenv("DATA_GO_KR_KEY")
    if not key:
        raise SystemExit("공공데이터포털 활용 신청 후 DATA_GO_KR_KEY를 설정하세요.")
    if not station.isalnum() or not 1 <= month <= 12:
        raise SystemExit("지점 코드와 월을 확인하세요.")
    route, field, _ = ENDPOINTS[code]
    base = EXT / code / station / (str(year) if code == "K17" else f"{year}{month:02d}")
    base.mkdir(parents=True, exist_ok=True)
    done = 0
    for page in range(1, 101):
        file = base / f"{page:03d}.xml"
        if file.exists():
            total, n = parse(file.read_bytes())
        else:
            time.sleep(1)
            query = dict(params(code, year, month, station), pageNo=page, numOfRows=100)
            try:
                res = http.get(
                    BASE + route,
                    params={**query, field: key},
                    timeout=(10, 60),
                    allow_redirects=False,
                )
                if res.status_code != 200 or key.encode() in res.content:
                    raise ValueError
                total, n = parse(res.content)
            except (requests.RequestException, ValueError, TypeError, ET.ParseError):
                raise SystemExit("응답 검증 실패. 포털 승인·호출 한도·명세를 확인하세요.") from None
            if not n:
                raise SystemExit("빈 결과 또는 미확인 구조. 이 페이지는 저장하지 않았습니다.")
            with file.open("xb") as f:
                f.write(res.content)
            append(
                base / "manifest.csv",
                {
                    "file": file.name,
                    "route": BASE + route,
                    "params": json.dumps(query),
                    "retrieved_kst": now(),
                    "bytes": file.stat().st_size,
                    "sha256": digest(file),
                },
            )
        done += n
        if done >= total:
            print("검증한 항목", done)
            return
    raise SystemExit("100쪽 한도 도달. 조건을 줄이세요.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("code", choices=ENDPOINTS)
    cli.add_argument("year", type=int)
    cli.add_argument("month", type=int)
    cli.add_argument("station")
    collect(**vars(cli.parse_args()))
