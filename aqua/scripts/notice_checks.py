"""Read-only checks of the public reference numbers and effective times in the demo."""

import csv, re, zipfile
from xml.etree.ElementTree import fromstring
from core import *


def check_dates():
    d = load(private(8) / "demo.json")
    times = []
    with (DIRS[1] / "verified_sources.csv").open(encoding="utf-8-sig") as fp:
        catalog = {Path(v["path"]).name: v for v in csv.DictReader(fp)}
    links = {v["source_id"] for v in d["rows"]}
    check(all(any(name.startswith(key + "_") for name in catalog) for key in links), "링크 근거 누락")
    for r in d["outcomes"]:
        if not r["board_id"]:
            continue
        key = int(r["board_id"])
        stored = catalog[f"{key}.hwpx"]
        hwpx = SRC / stored["path"]
        check(stored["source"] == "K07" and sha(hwpx) == stored["sha256"], "발령문 판본")
        with zipfile.ZipFile(hwpx) as z:
            section = fromstring(z.read("Contents/section0.xml"))
            text = "".join(n.text for n in section.iter() if n.text and n.tag.endswith("}t"))
        text = re.sub(r"\s+", "", text)
        date = datetime.fromisoformat(r["change_date"])
        time = datetime.fromisoformat(r["issue_at"]) + timedelta(hours=r["notice_hours"])
        regex = (
            r["site_id"]
            + r".{0,12}"
            + f"{date.month}월{date.day}일"
            + r".{0,5}"
            + str(time.hour)
            + r"시를기해조류경보.{0,23}"
            + ("경계" if r["state_t7"] == 2 else "관심")
        )
        check(
            time.date() == date.date() and re.search(regex, text) is not None,
            "발령 본문 시점 재검토 " + str(key),
        )
        times.append((key, r["notice_hours"]))
    check(len(times) == 5 and len(set(times)) == 4, "발령 공지와 지점 중복")
    return dict(
        source_boards=len(links),
        press_documents=len(set(times)),
        rises=len(times),
        effective_hours=sorted(set(v for _, v in times)),
    )


if __name__ == "__main__":
    print(check_dates())
