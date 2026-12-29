"""Refresh the public board index into a NEW path. Store dates and flags only."""

import argparse
import csv
import re
import time
from html import unescape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = "https://www.mcee.go.kr/gg/web/board/"
PATTERN = re.compile(
    r'<a title="([^"]*)" href="[^"]*?boardId=(\d+)&amp;boardMasterId=\d+[^"]*">.*?(\d{4}[-.]\d\d[-.]\d\d)',
    re.S,
)


def fetch(path, **params):
    for n in range(3):
        try:
            time.sleep(0.3)
            with urlopen(BASE + path + ".do?" + urlencode(params), timeout=15) as r:
                return r.read().decode()
        except OSError:
            if n == 2:
                raise
            time.sleep(2**n)


def scan(master, menu, keyword, cutoff):
    found = set()
    for offset in range(0, 600, 10):
        page = fetch(
            "list",
            boardMasterId=master,
            menuId=menu,
            searchKey="title",
            searchValue=keyword,
            pagerOffset=offset,
        )
        results = PATTERN.findall(page)
        if not results:
            if (
                "검색결과가 없습니다" not in page
                and "게시물이 없습니다" not in page
                and offset == 0
            ):
                raise ValueError("List structure changed")
            break
        if all(bid in found for _, bid, _ in results):
            raise ValueError("Repeated page")
        for title, bid, day in results:
            if bid in found:
                continue
            found.add(bid)
            day = day.replace(".", "-")
            if day < cutoff:
                continue
            s = re.sub(r"\s+", "", unescape(title))
            if master == 237 and not (
                "대청" in s or any(word in s for word in ["회남", "문의수역", "추동"])
            ):
                continue
            tags = ",".join(
                word
                for word in [
                    "대청",
                    "문의",
                    "추동",
                    "회남",
                    "조류",
                    "경보",
                    "관심",
                    "경계",
                    "발령",
                    "해제",
                    "하향",
                ]
                if word in s
            )
            yield (master, bid, day, tags, keyword)
        if len(results) < 10 or results[-1][-1].replace(".", "-") < cutoff:
            break
    print(
        master, keyword, len(found), results[-1][-1] if results else "end", flush=True
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    dst = ap.parse_args().output
    if dst.exists():
        raise FileExistsError(dst)
    records = {}
    for master, menu, keyword in [
        (237, 2290, "대청호"),
        (237, 2290, "조류경보"),
        (715, 10141, ""),
    ]:
        for row in scan(master, menu, keyword, "2017-01-01"):
            records[row[1]] = row
    with dst.open("x", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["board", "id", "registered", "title_flags", "search"])
        w.writerows(sorted(records.values(), key=lambda row: (row[0], row[2], row[1])))


if __name__ == "__main__":
    main()
