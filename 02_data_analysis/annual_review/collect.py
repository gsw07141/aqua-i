"""MyWater 공개 첨부파일을 내려받아 검증한다. 이미 받은 원본은 변경하지 않는다."""

import hashlib
import re
import subprocess
import time
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OUT = BASE / "data/external/annual"
RAW = OUT / "raw"
HOST = "https://www.water.or.kr"
BOARD = HOST + "/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=view&wid="
# 게시판에서 실제로 확인한 게시일. 보고서의 최초 배포일로 간주하지 않는다.
LIB = "https://library.mcee.go.kr"
KBOARD = "https://www.kwater.or.kr/gov3/sub03/annoView.do?s_mid=1903&seq=5262"
KFILE = "https://www.kwater.or.kr/gov3/sub03/annoDownload.do?downloadSeq=5743"
SOURCES = {
    2019: (5700551, "", "/pyxis-api/2/digital-files/a5814002-c5a0-47b0-ac51-02ee1422e11b"),
    2020: (5717143, "", "/pyxis-api/2/digital-files/cbfc316e-c388-4cce-ac1f-645c7312dd27"),
    2025: (5262, "2026-02-03", KFILE),
    2017: (857, "2022-10-27", "/cmm/fileUpload/download.do?fid=1201"),
    2018: (857, "2022-10-27", "/cmm/fileUpload/download.do?fid=1202"),
    2021: (110945, "2024-03-20", "/upload/board/2024/03/20240320180349_1.pdf"),
    2022: (110946, "2024-03-20", "/upload/board/2024/03/20240320180411_1.pdf"),
    2023: (116416, "2024-09-09", "/upload/board/2024/09/20240909131102_1.pdf"),
    2024: (117989, "2026-04-14", "/upload/board/2026/04/20260414110508_1.pdf"),
}


def pdf_text(path, start=1, end=None):
    args = ["pdftotext", "-layout", "-f", str(start)]
    if end is not None:
        args += ["-l", str(end)]
    return subprocess.check_output(args + [str(path), "-"], stderr=subprocess.PIPE).decode()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(path, year):
    if year == 2025:
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            body = z.read("Contents/section0.xml").decode()
            assert all(key in body for key in ("대청댐", "2025", "발령현황"))
        return None
    with path.open("rb") as f:
        assert f.read(5) == b"%PDF-", path
    info = subprocess.check_output(
        ["pdfinfo", str(path)], env={"LC_ALL": "C"}, stderr=subprocess.PIPE
    ).decode(errors="replace")
    pages = int(re.search(r"Pages:\s+(\d+)", info)[1])
    assert pages > 80, pages
    cover = re.sub(r"\s", "", pdf_text(path, 1, 10))
    assert str(year) in cover and "조류" in cover, (year, cover[:70])
    return pages


def collect():
    reference = pd.read_csv(HERE / "sources.csv").set_index("year")
    assert set(SOURCES) == set(reference.index)
    RAW.mkdir(exist_ok=True, parents=True)
    rows = []
    for year, (wid, posted, path) in SOURCES.items():
        dest = RAW / f"{year}.pdf"
        url, board = HOST + path, BOARD + str(wid)
        if year in (2019, 2020):
            url, board = LIB + path, LIB + "/#/search/detail/" + str(wid)
        if year == 2025:
            url, board, dest = KFILE, KBOARD, RAW / "2025_alert_days.hwpx"
        if not dest.is_file():
            part = dest.with_suffix(".part")
            for attempt in range(3):
                try:
                    with requests.get(url, stream=True, timeout=(10, 90)) as r:
                        r.raise_for_status()
                        with part.open("wb") as f:
                            for chunk in r.iter_content(1024 * 512):
                                f.write(chunk)
                    break
                except requests.RequestException:
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt)
            check(part, year)
            assert digest(part) == reference.loc[year, "sha256"], (year, "원문 판본이 다름")
            part.rename(dest)
            time.sleep(0.4)
        ref = reference.loc[year]
        assert ref.url == url and ref.board == board and dest.name == ref.file
        assert digest(dest) == ref.sha256 and dest.stat().st_size == ref.size_bytes, (
            year,
            "파일 검증 실패",
        )
        pages = check(dest, year)
        stamp = datetime.fromtimestamp(dest.stat().st_mtime, ZoneInfo("Asia/Seoul")).isoformat(
            timespec="seconds"
        )
        rows.append(
            {
                "year": year,
                "board": board,
                "board_date": posted,
                "url": url,
                "file": dest.name,
                "stored_kst": stamp,
                "size_bytes": dest.stat().st_size,
                "pdf_pages": pages,
                "sha256": digest(dest),
            }
        )
        print(year, pages, dest.stat().st_size, flush=True)
    df = pd.DataFrame(rows).sort_values("year")
    df["pdf_pages"] = df.pdf_pages.astype("Int64")
    assert df.sha256.is_unique
    df.to_csv(OUT / "manifest.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    collect()
