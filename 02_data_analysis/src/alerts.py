"""조류경보 이력과 조사 관측을 독립적으로 읽는다."""

import re
import struct
import zipfile
import zlib

import numpy as np
import olefile
import pandas as pd
import pdfplumber

from utils import META, MID, OUT, RAW, SITES, TABLE, save


def preview(p):
    """첨부의 텍스트 미리보기에서 첫 표를 읽는다. 연락처 등은 내보내지 않는다."""
    if p.suffix == ".hwpx":
        with zipfile.ZipFile(p) as f:
            return f.read("Preview/PrvText.txt").decode("utf-8-sig")
    with olefile.OleFileIO(p) as f:
        return f.openstream("PrvText").read().decode("utf-16le")


def historical():
    """매뉴얼 표 1의 연도 열별로 기간과 인쇄된 일수를 동시에 대조한다."""
    rows = []
    with pdfplumber.open(RAW / "manual.pdf") as pdf:
        for n, y0, top, split, end in [(17, 2015, 278, 372, 411), (20, 2020, 229, 344, 437)]:
            page = pdf.pages[n - 1]
            for i in range(5):
                y = y0 + i
                if y < 2016:
                    continue
                x = 160 + 63 * i
                for stage, a, b in [(1, top, split), (2, split, end)]:
                    txt = page.crop((x, a, x + 63, b)).extract_text(x_tolerance=1)
                    site = None
                    for line in txt.splitlines():
                        if line in SITES:
                            site = line
                        m = re.search(r"(\d+\.\d+)[~∼](\d+\.\d+)\s*\((\d+)일\)", line)
                        if m:
                            first, last = [
                                pd.to_datetime(f"{y}.{v}", format="%Y.%m.%d")
                                for v in m.groups()[:2]
                            ]
                            assert site and (last - first).days + 1 == int(m[3]), (
                                site,
                                first,
                                last,
                                line,
                                txt,
                            )
                            rows.append((site, first, last, stage, f"K03 p.{n}"))
    return pd.DataFrame(rows, columns=["site", "start", "end", "stage", "source"])


def press():
    """제목의 최종 단계, 본문의 발효일을 사용한다. 배포일과는 구별한다."""
    rows = []
    for path in sorted((RAW / "press").glob("*.hwpx")):
        txt = re.sub(r"\s+", "", preview(path))
        head, body = txt.split("□", 1)
        first = body.split("밝혔다")[0].split("발령했다")[0]
        year = re.search(r"(20\d\d)\.", head)[1]
        m = re.search(r"(\d+)월(\d+)일\(.\)(\d+)시", first)
        date = pd.Timestamp(int(year), int(m[1]), int(m[2]))
        stage = 0 if "해제" in head else (2 if "경계" in head else 1 if "관심" in head else None)
        assert stage is not None and any(site in first for site in SITES)
        for site in SITES:
            if site in first:
                rows.append((site, date, int(m[3]), stage, path.stem))
    df = pd.DataFrame(rows, columns=["site", "effective", "hour_kst", "stage", "board_id"])
    assert df.board_id.nunique() == 22 and not df.duplicated(["site", "effective"]).any()
    return df.sort_values(["site", "effective"])


def alerts():
    h = historical()
    e = press()
    save(h, MID / "alert_periods.csv")
    save(e, MID / "alert_events.csv")
    days = pd.date_range("2016-01-01", "2026-12-16")
    df = pd.MultiIndex.from_product([SITES, days], names=["site", "date"]).to_frame(index=False)
    df["stage"] = 0
    df["source"] = df.date.dt.year.map(lambda y: "K03" if y < 2025 else "K07")
    for row in h.itertuples():
        mask = df.site.eq(row.site) & df.date.between(row.start, row.end)
        assert not df.loc[mask, "stage"].any()
        df.loc[mask, "stage"] = row.stage
    for row in e.itertuples():
        mask = df.site.eq(row.site) & (df.date >= row.effective)
        df.loc[mask, "stage"] = row.stage
    assert df.groupby("site").tail(1).stage.sum() == 0
    weekly = df[(df.date.dt.weekday == 6) & (df.date.dt.year < 2025)]
    assert weekly.stage.value_counts().to_dict() == {0: 1156, 1: 219, 2: 35}
    return df


def tokens(p):
    """한글 문서 본문을 순서대로 읽는다. 과거 미리보기는 뒤쪽 표가 잘린다."""
    import xml.etree.ElementTree as ET

    result = []
    if p.suffix == ".hwpx":
        with zipfile.ZipFile(p) as z:
            root = ET.fromstring(z.read("Contents/section0.xml"))
            for cell in root.iterfind(".//{*}tc"):
                result.append("".join("".join(el.itertext()) for el in cell.iterfind(".//{*}t")))
    else:
        with olefile.OleFileIO(p) as f:
            data = f.openstream("BodyText/Section0").read()
            if f.openstream("FileHeader").read()[36] & 1:
                data = zlib.decompress(data, -15)
            i = 0
            while i < len(data):
                (h,) = struct.unpack_from("<I", data, i)
                i += 4
                n = h >> 20
                if n == 4095:
                    (n,) = struct.unpack_from("<I", data, i)
                    i += 4
                if h & 1023 == 67:
                    v = data[i : i + n].decode("utf-16le")
                    result.append(re.sub(r"[\x00-\x1f]", "", v))
                i += n
    return [re.sub(r"\s+", "", v) for v in result if v.strip()]


def read_bulletins():
    dates = pd.read_csv(META / "bulletins.csv", dtype=str).set_index("board_id").published
    rows = []
    audit = []
    for p in sorted((RAW / "bulletins").glob("*")):
        if p.suffix == ".part":
            continue
        pub = pd.Timestamp(dates[p.name.split("_")[0]])
        items = tokens(p)
        site = None
        start = len(rows)
        for i, x in enumerate(items):
            if x.startswith(("보령", "금강")) or "조류관찰" in x:
                break
            if x in SITES:
                site = x
                if x == "회남":
                    chl = any("chl" in v.lower() for v in items[max(0, i - 10) : i])
                continue
            if site is None:
                continue
            m = re.fullmatch(r"(20\d{1,2})[.-](\d{1,2})[.-](\d{1,2})\.*", x)
            if m:
                date = x
                if i + 3 >= len(items):
                    continue
                wt, chla, cyano = items[i + 1 : i + 4] if chl else (items[i + 1], "", items[i + 2])
                rows.append((p.name, pub, site, date, wt, chla, cyano))
        audit.append((p.name, pub, len(rows) - start))
    save(
        pd.DataFrame(audit, columns=["file", "published", "records"]), TABLE / "bulletin_audit.csv"
    )
    return pd.DataFrame(
        rows, columns=["file", "published", "site", "date", "wt_raw", "chla_raw", "cells_raw"]
    )


def clean_samples(raw):
    """날짜가 모순된 원행은 격리하고, 최초 게시 결과와 나중의 상충을 구분한다."""
    x = raw.copy().rename(columns={"date": "date_text"}).sort_values(["published", "file"])
    x["date"] = pd.to_datetime(x.date_text.str.rstrip("."), format="%Y.%m.%d", errors="coerce")
    x["bad_date"] = x.date.isna() | (x.date.dt.year != x.published.dt.year) | (x.date > x.published)
    x["water_temp"] = pd.to_numeric(x.wt_raw.str.replace(",", "."), errors="coerce")
    x["chla"] = pd.to_numeric(x.chla_raw, errors="coerce")
    digits = x.cells_raw.str.split("(").str[0].str.replace(",", "")
    x["cells"] = pd.to_numeric(digits.where(digits.str.fullmatch("[0-9]+")), errors="coerce")
    x["qc_flag"] = "정상"
    x.loc[x.chla_raw == "", "qc_flag"] = "엽록소열 없음"
    x.loc[x.cells.isna(), "qc_flag"] = "세포수 결측·표기 확인"
    x.loc[x.bad_date, "qc_flag"] = "연도 오류 격리"
    cols = ["water_temp", "chla", "cells"]
    grp = ["site", "date"]
    clash = x.groupby(grp)[cols].transform("nunique").gt(1).any(axis=1)
    x["revision_conflict"] = clash
    for c in cols:
        mismatch = x.groupby(grp)[c].transform("nunique") > 1
        changed = x[c].ne(x.groupby(grp)[c].transform("first")) & x[c].notna() & mismatch
        x[c + "_dispute"] = x.published.where(changed).groupby([x.site, x.date]).transform("min")
    implausible = x.water_temp.ge(100)
    x.loc[implausible, "qc_flag"] = "상압 비등점 이상"
    x.loc[implausible, "water_temp"] = float("nan")
    save(x, MID / "reports_all.csv")
    save(
        x.loc[clash | x.bad_date | x.cells.isna() | x.wt_raw.str.contains(",")],
        MID / "questionable.csv",
    )
    valid = x.loc[~x.bad_date].sort_values(grp + ["published", "file"])
    first = valid.drop_duplicates(grp).copy()
    # 최초 조회일 기준으로 고정한다. 이후 판본은 미래 정보이므로 소급 정정하지 않는다.
    first["available_at"] = first.published + pd.Timedelta(hours=23, minutes=59, seconds=59)
    first["band"] = band(first.cells)
    first["log_cells"] = np.log1p(first.cells)
    save(first, OUT / "samples.csv")
    return x, first


def band(x):
    return pd.cut(x, [0, 1000, 10000, float("inf")], labels=False, right=False).astype("Int64")
