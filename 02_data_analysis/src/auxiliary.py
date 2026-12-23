"""검사 원표와 타 측정망은 공정·수심의 대응을 확인하기 전까지 분리한다."""

import csv
import io
import zipfile

import numpy as np
import openpyxl
import pandas as pd

from utils import MID, OUT, RAW, TABLE, save


def wamis():
    """같은 표제가 반복되므로 호소 블록의 열 위치와 원코드를 함께 확인한다."""
    rows = []
    spans = {}
    with (RAW / "wamis.csv").open(encoding="cp949", newline="") as f:
        data = csv.reader(f)
        h = next(data)
        assert h[65] == "측정년월" and h[72:74] == ["총질소", "총인"]
        for i, x in enumerate(data, 1):
            assert len(x) == len(h)
            for j in [14, 35, 65, 96, 117, 149]:
                if x[j].isdigit() and len(x[j]) == 6:
                    spans[x[j]] = spans.get(x[j], 0) + 1
            if x[2].startswith("3008B"):
                assert x[0] == x[64]
                rows.append([x[j] for j in [2, 1, 4, 65, 66, 67, 68, 71, 72, 73, 76, 93]])
    w = pd.DataFrame(
        rows,
        columns=[
            "code",
            "name",
            "admin_code",
            "period",
            "type",
            "ph",
            "do",
            "ss",
            "tn",
            "tp",
            "water_temp",
            "chla",
        ],
    )
    save(w, MID / "wamis_local.csv")
    monthly = w[w.type.eq("M")].copy()
    for c in monthly.columns[5:]:
        monthly[c] = pd.to_numeric(monthly[c], errors="raise").replace([-9999, -8888], np.nan)
    save(monthly, OUT / "wamis_monthly.csv")
    return i, len(h), min(spans), max(spans), w


def archive():
    frames = []
    results = []
    with zipfile.ZipFile(RAW / "nier.zip") as z:
        for m in z.infolist():
            if m.is_dir():
                continue
            name = m.filename if m.flag_bits & 2048 else m.filename.encode("cp437").decode("cp949")
            b = io.BytesIO(z.read(m))
            with zipfile.ZipFile(b) as book:
                assert book.testzip() is None
            wb = openpyxl.load_workbook(b, read_only=True, data_only=True)
            for sh in wb:
                df = pd.DataFrame(sh.values)
                hits = (
                    df.astype(str).apply(lambda v: v.str.contains(r"3008G[345]0")).any(axis=1).sum()
                )
                results.append((name, sh.title, len(df) - 1, df.shape[1], hits))
                if name.endswith("_데이터.xlsx") and "조류측정망_조사_자료" in sh.title:
                    df.columns = df.iloc[0]
                    frames.append(df.iloc[1:])
    inv = pd.DataFrame(
        results, columns=["member", "sheet", "after_header", "fields", "g_code_rows"]
    )
    save(inv, TABLE / "archive_sheets.csv")
    return frames[0]


def treatment():
    for code, name in [
        ("K05", "odor"),
        ("K10", "raw_toxins"),
        ("K11", "treated_toxins"),
        ("K12", "raw_odor"),
    ]:
        tox = "toxins" in name
        df = pd.read_csv(RAW / (name + ".csv"), encoding="cp949" if tox else "utf-8-sig")
        slots = -10 if tox else -6
        local = df[df.iloc[:, slots] == "대청호"].copy()
        # 원수 냄새 자료에서 실제 열과 이름이 다름. 위치를 보존하고 범주·날짜 점검 후 격리
        cols = ["site", "basin", "source", "declared", "issued", "sample_date"] + (
            ["LR", "RR", "YR", "LA", "LY", "LF"] if tox else ["geosmin", "mib2"]
        )
        v = local.iloc[:, -len(cols) :].copy()
        v.columns = cols
        assert v.site.isin(["문의", "추동", "회남"]).all() and (v.basin == "금강").all()
        for c in ["issued", "sample_date"]:
            v[c] = pd.to_datetime(v[c], format="mixed", errors="coerce")
        v["before_issue"] = v.sample_date < v.issued
        v["file_row"] = v.index + 2
        save(v, MID / (name + "_local.csv"))
        yield code, name, df, v


def study():
    f = pd.read_csv(RAW / "oof.csv")
    local = f[f.ptNo.str.match("3008B[1-6]0")].copy()
    key = ["ptNo", "obs_date"]
    assert not local.duplicated(key + ["parameter"]).any()
    w = local.pivot(index=key, columns="parameter", values="y_true").reset_index()
    save(w, OUT / "lake_study.csv")
    return f, w


def upstream():
    """시트별 관측시간을 확인하고 보조 분석용 열만 남긴다."""
    wb = openpyxl.load_workbook(RAW / "dam.xlsx", read_only=True, data_only=True)
    rows = []
    for sh in wb:
        itr = sh.values
        head = next(itr)
        pos = head.index("date_o")
        first = last = None
        if sh.title == "Sheet1":
            df = pd.DataFrame(itr, columns=head)
            frame = df
            first, last = df.date_o.min(), df.date_o.max()
            count = len(df)
        else:
            for count, row in enumerate(itr, 1):
                value = row[pos]
                if value is not None:
                    first = value if first is None else min(first, value)
                    last = value if last is None else max(last, value)
        rows.append((sh.title, count, len(head), first, last))
    save(
        pd.DataFrame(rows, columns=["sheet", "rows", "fields", "first", "last"]),
        TABLE / "upstream_sheets.csv",
    )
    save(frame, MID / "study_hourly.csv")
    return frame


if __name__ == "__main__":
    print(wamis()[:3])
    print(archive().shape)
    for code, name, df, v in treatment():
        print(code, len(df), len(v), v.before_issue.sum())
    print(study()[1].shape)
    print(upstream().shape)
