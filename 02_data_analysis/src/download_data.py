"""공식 파일을 검증한 뒤 최초 1회 보존한다. 이미 있는 원본은 덮어쓰지 않는다."""

import json
import re
import time
import zipfile

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils import (
    LOCAL_MAN,
    LOG,
    MAN,
    META,
    RAW,
    ROOT,
    append,
    digest,
    log,
    manifest,
    now,
    reference,
)

http = requests.Session()
http.mount(
    "https://",
    HTTPAdapter(
        max_retries=Retry(
            total=2,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=["GET"],
        )
    ),
)


def get(url, **kw):
    r = http.get(url, timeout=(10, 65), **kw)
    r.raise_for_status()
    return r


def check(p, kind):
    with p.open("rb") as f:
        start = f.read(2048)
    if kind == "html":
        body = p.read_text(encoding="utf-8")
        assert (
            "<table" in body
            and "12월" in body
            and "31일" in body
            and body.count('selected="selected"') >= 3
        )
        return
    if not start or re.search(b"<!doctype html|<html", start, re.IGNORECASE):
        raise ValueError("빈 파일 또는 HTML 응답")
    if kind in ("hwpx", "zip", "xlsx"):
        with zipfile.ZipFile(p) as z:
            if not z.namelist() or z.testzip():
                raise ValueError("압축파일 오류")
            if kind == "hwpx" and "Contents/section0.xml" not in z.namelist():
                raise ValueError("HWPX 본문 없음")
    elif kind == "pdf":
        assert start.startswith(b"%PDF")
    elif kind == "hwp":
        assert start.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))
    elif kind == "json":
        d = json.loads(p.read_bytes())
        assert d and not d.get("error")
    elif kind == "csv":
        assert b"," in start and b"\n" in start and len(start.splitlines()) > 1
    else:
        raise ValueError(kind)


def existing(name):
    p = RAW / name
    if not p.exists():
        return False
    record = manifest().get(p.relative_to(ROOT).as_posix())
    if not record or digest(p) != record["sha256"]:
        raise ValueError(f"미등록 파일 또는 해시 변경 {name}")
    return True


def fetch(code, name, url, detail, scope, post=None):
    """원본별 재개. 원본 및 출처는 성공 검증 후에만 기록한다."""
    if existing(name):
        return
    p = RAW / name
    p.parent.mkdir(exist_ok=True, parents=True)
    tmp = p.with_suffix(p.suffix + ".part")
    r = http.post(url, data=post, stream=True, timeout=(10, 65)) if post else get(url, stream=True)
    r.raise_for_status()
    size = 0
    with tmp.open("wb") as f:
        for chunk in r.iter_content(262144):
            size += len(chunk)
            if size > 600_000_000:
                raise ValueError("개별 파일 수집 한도 600 MB 초과")
            f.write(chunk)
    check(tmp, p.suffix[1:])
    sha = digest(tmp)
    if any(
        x["sha256"] == sha and x["path"] != p.relative_to(ROOT).as_posix()
        for x in manifest().values()
    ):
        raise ValueError("기존 파일과 내용 중복")
    tmp.rename(p)
    append(
        LOCAL_MAN if p.relative_to(ROOT).as_posix() in reference() else MAN,
        {
            "id": code,
            "path": p.relative_to(ROOT).as_posix(),
            "detail": detail,
            "url": url,
            "post": json.dumps(post or {}),
            "retrieved_kst": now(),
            "bytes": size,
            "sha256": sha,
            "scope": scope,
        },
    )
    log("수집 %s %s bytes", name, size)


def portal(code, num, name):
    if existing(name):
        return
    base = "https://www.data.go.kr"
    detail = f"{base}/data/{num}/fileData.do"
    html = get(detail).content.decode()
    vals = (
        re.search(r"fn_fileDataDown\((.*?)\)", html)[1].replace("'", "").replace(" ", "").split(",")
    )
    d = dict(zip(["publicDataPk", "publicDataDetailPk", "atchFileId", "fileDetailSn"], vals))
    d["publicDataTyCode"] = "PR0051"
    info = get(base + "/tcs/dss/selectFileDataDownload.do", params=d).json()
    assert info["status"]
    args = {k: info[k] for k in ("atchFileId", "fileDetailSn")}
    res = http.post(base + "/cmm/cmm/check-limit.json", data=args, timeout=20)
    res.raise_for_status()
    if res.json().get("needCaptcha") is not False:
        raise PermissionError("포털 직접 확인 필요")
    args["dataNm"] = info["dataSetFileDetailInfo"]["dataNm"]
    url = requests.Request("GET", base + "/cmm/cmm/fileDownload.do", params=args).prepare().url
    fetch(code, name, url, detail, args["dataNm"])


def attempt(label, fn, *args):
    try:
        fn(*args)
    except (
        requests.RequestException,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        AssertionError,
        zipfile.BadZipFile,
    ) as e:
        log("실패 %s %s", label, type(e).__name__)
        append(
            LOG / "failed.csv",
            {"time": now(), "job": label, "error": type(e).__name__, "reason": str(e)[:160]},
        )


def board():
    """금강청 게시판 1쪽 10건. 재현을 위해 최초 확인한 게시물 목록을 고정."""
    import csv

    base = "https://mcee.go.kr/gg"
    idx = META / "bulletins.csv"
    if not idx.exists():
        items = {}
        for off in range(0, 500, 10):
            s = get(
                f"{base}/web/board/list.do?boardMasterId=715&menuId=10141&pagerOffset={off}"
            ).content.decode()
            matches = re.findall(
                r'<a title="([^"]*)" href="[^"]*?boardId=(\d+)&amp;boardMasterId=715[^"]*">.*?(\d{4}-\d\d-\d\d)',
                s,
                re.DOTALL,
            )
            if not matches or all(x[1] in items for x in matches):
                break
            for title, uid, date in matches:
                items[uid] = {"board_id": uid, "published": date, "title": title.strip()}
            time.sleep(0.35)
        assert len(items) >= 220, len(items)
        for row in items.values():
            append(idx, row)
    with idx.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            uid = row["board_id"]
            if any((RAW / "bulletins").glob(uid + "_*")):
                continue

            def download(uid=uid, row=row):
                url = f"{base}/web/board/read.do?boardId={uid}&boardMasterId=715&menuId=10141"
                s = get(url).content.decode()
                files = re.findall(r"""ajaxFileDownLoad\('(\d+)','(\d+)'\)[^>]*>([^<]*)""", s)
                if not files:
                    raise ValueError("첨부 경로 없음")
                for fid, seq, title in files:
                    m = re.search(r"\.(hwpx|hwp|xlsx|zip|pdf)\b", title, re.IGNORECASE)
                    if not m:
                        raise ValueError(title[:75])
                    name = f"bulletins/{uid}_{fid}_{seq}." + m[1].lower()
                    time.sleep(0.35)
                    fetch(
                        "K02",
                        name,
                        f"{base}/file/readDownloadFile.do?fileId={fid}&fileSeq={seq}",
                        url,
                        row["published"],
                    )

            attempt(uid, download)
            time.sleep(0.45)


def kma():
    source = "https://www.weather.go.kr/w/weather/land/past-obs/obs-by-element.do"
    for year in range(2015, 2027):
        for st in (131, 133, 226):
            for obs in ("07", "21", "06", "35"):
                name = f"kma/{st}_{year}_{obs}.html"
                if not existing(name):
                    attempt(
                        name,
                        fetch,
                        "K04",
                        name,
                        f"{source}?stn={st}&yy={year}&obs={obs}",
                        source,
                        f"{st} {year} 요소 {obs}",
                    )
                    time.sleep(0.55)


def supplementary():
    url = "https://www.water.or.kr/upload/board/2026/04/20260416110044_1.pdf"
    fetch("K03", "manual.pdf", url, url, "2025.8 운영 매뉴얼 PDF 17·20·25면")
    url = "https://zenodo.org/api/records/23750573/files/oof_predictions.csv/content"
    fetch(
        "I01",
        "oof.csv",
        url,
        "https://zenodo.org/records/23750573",
        "전국 검증 관측·추정, 대청댐 현장값만 사용",
    )
    detail = "https://data.4tu.nl/datasets/e343331b-496f-40ab-83eb-f546df6dffa6/1"
    url = "https://data.4tu.nl/file/e343331b-496f-40ab-83eb-f546df6dffa6/ab475b99-7919-408b-b1e6-cbbdd8828cef"
    fetch("I02", "dam.xlsx", url, detail, "연구 원본")
    fetch(
        "I03",
        "haw.csv",
        "https://zenodo.org/api/records/21995825/files/HAW_all_data.csv/content",
        "https://zenodo.org/records/21995825",
        "타 수계 설계 비교용",
    )
    portal("K01", 15169680, "nier.zip")
    portal("K05", 15117560, "odor.csv")


def water():
    import datetime as dt

    detail = "https://www.water.or.kr/kor/menu/sub.do?menuId=13_91"
    url = "https://www.water.or.kr/kor/realtime/excel/excelDown.do?mode=getExcelDataDDetailExcel&title=Daechung&damCd=3008110"
    for year in range(2015, 2027):
        for first, last in (("01-01", "06-30"), ("07-01", "12-31")):
            end = min(dt.date.fromisoformat(f"{year}-{last}"), dt.date(2026, 12, 16))
            name = f"dam/{year}_{first}.xlsx"
            if not existing(name):
                attempt(
                    name,
                    fetch,
                    "K06",
                    name,
                    f"{url}&startDate={year}-{first}&endDate={end}",
                    detail,
                    f"3008110 {year}-{first}~{end}",
                )
                time.sleep(0.7)


PRESS = [
    1757320,
    1758100,
    1759060,
    1759930,
    1765750,
    1767000,
    1768500,
    1825360,
    1825370,
    1825410,
    1825430,
    1827300,
    1829890,
    1878650,
    1881560,
    1893050,
    1899320,
    1905440,
    1905450,
    1907700,
    1909630,
    1911920,
]


def releases():
    for uid in PRESS:
        if any((RAW / "press").glob(str(uid) + ".*")):
            continue
        url = f"https://mcee.go.kr/gg/web/board/read.do?boardId={uid}&boardMasterId=237&menuId=2291"
        html = get(url).content.decode()
        files = re.findall(r"""ajaxFileDownLoad\('(\d+)','(\d+)'\)[^>]*>([^<]*)""", html)
        fid, seq, t = min(files, key=lambda x: ".hwpx" not in x[2])
        ext = "hwpx" if ".hwpx" in t else "hwp"
        link = f"https://mcee.go.kr/gg/file/readDownloadFile.do?fileId={fid}&fileSeq={seq}"
        attempt(str(uid), fetch, "K07", f"press/{uid}.{ext}", link, url, "경보 발령·하향·해제")
        time.sleep(0.65)


def more():
    for code, num, name in [
        ("K10", 15117553, "raw_toxins.csv"),
        ("K11", 15117559, "treated_toxins.csv"),
        ("K12", 15117555, "raw_odor.csv"),
        ("K13", 15049844, "plants.csv"),
        ("K14", 15083336, "dams.csv"),
    ]:
        attempt(code, portal, code, num, name)
    url = (
        "https://archive-api.open-meteo.com/v1/archive?latitude=36.41&longitude=127.53"
        "&start_date=2015-01-01&end_date=2026-12-16&daily=temperature_2m_mean,precipitation_sum,"
        "shortwave_radiation_sum,wind_speed_10m_max&wind_speed_unit=ms&timezone=Asia%2FSeoul&models=era5"
    )
    attempt(
        "I04",
        fetch,
        "I04",
        "era5.json",
        url,
        "https://open-meteo.com/en/docs/historical-weather-api",
        "대청호 부근 단일 격자 KST",
    )
    attempt("K09", portal, "K09", 15131378, "intake.csv")
    attempt("K08", portal, "K08", 15122594, "wamis.csv")


def replay():
    """고정한 공개 URL을 파일 단위로 재수집한다. 포털 파일은 매회 제한 확인을 거친다."""
    from urllib.parse import parse_qs, urlsplit

    ref = reference()
    if not ref:
        raise FileNotFoundError("배포된 download_manifest.csv가 필요합니다.")
    for path, row in ref.items():
        name = path.removeprefix("data/raw/")
        if (
            not path.startswith("data/raw/")
            or ".." in name
            or (ROOT / path).resolve().is_relative_to(RAW.resolve()) is False
        ):
            raise ValueError("원본 상대경로 오류")
        if existing(name):
            continue
        u = urlsplit(row["url"])
        if u.scheme != "https" or u.hostname not in (
            "www.data.go.kr",
            "www.water.or.kr",
            "mcee.go.kr",
            "www.weather.go.kr",
            "data.4tu.nl",
            "zenodo.org",
            "archive-api.open-meteo.com",
        ):
            raise ValueError("공식 주소 확인 필요")
        if u.hostname == "www.data.go.kr":
            q = parse_qs(u.query)
            res = http.post(
                "https://www.data.go.kr/cmm/cmm/check-limit.json",
                data={k: q[k][0] for k in ["atchFileId", "fileDetailSn"]},
                timeout=20,
            )
            res.raise_for_status()
            if res.json().get("needCaptcha") is not False:
                raise PermissionError("포털 직접 확인 필요")
        fetch(row["id"], name, row["url"], row["detail"], row["scope"])
        if digest(RAW / name) != row["sha256"]:
            log("최초 수집본과 바이트가 달라짐 %s. 동적 표와 최신 수정 여부 확인", name)
        time.sleep(0.65)
    log("목록 대조 완료 %d건", len(ref))


if __name__ == "__main__":
    replay()
