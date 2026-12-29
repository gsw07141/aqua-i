"""K02 original table extraction and issue-time replay.

Uses the team's HWP record format (02_data_analysis/src/alerts.py) without importing
that program's logging or save routines. No retrospective dispute column is used.
"""

import re
import struct
import zlib
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import olefile
import numpy as np
import pandas as pd
from core import DATA, SITES, KEY, check
from paths import OUT, local
from documents import known_states

FIELDS = ("cells", "water_temp", "chla")
DAY = pd.Timedelta(days=1)


def hwp_fields(path):
    if path.suffix == ".hwpx":
        with ZipFile(path) as z:
            doc = ET.fromstring(z.read("Contents/section0.xml"))
        for cell in doc.iterfind(".//{*}tc"):
            yield "".join("".join(t.itertext()) for t in cell.iterfind(".//{*}t"))
        return
    check(path.suffix == ".hwp", "한글 파일")
    with olefile.OleFileIO(path) as f:
        b = f.openstream("BodyText/Section0").read()
        if f.openstream("FileHeader").read()[36] & 1:
            b = zlib.decompress(b, -15)
    i = 0
    while i < len(b):
        header = struct.unpack_from("<I", b, i)[0]
        i += 4
        length = header >> 20
        if length == 4095:
            length = struct.unpack_from("<I", b, i)[0]
            i += 4
        check(i + length <= len(b), "HWP 레코드 길이")
        if header & 1023 == 67:
            yield re.sub(r"[\x00-\x1f]", "", b[i : i + length].decode("utf-16le"))
        i += length


def read_k02():
    index = pd.read_csv(OUT[1] / "board_index.csv", parse_dates=["registered"])
    dates = index[index.board.eq(715)].set_index("id").registered
    files = sorted((DATA / "raw/bulletins").glob("*.hwp*"))
    check(len(files) == 232, "보관 현황표 수")
    rows = []
    for path in files:
        published = dates[int(path.name.split("_")[0])]
        tokens = [re.sub(r"\s+", "", v) for v in hwp_fields(path) if v.strip()]
        site = None
        chl = False
        for j, token in enumerate(tokens):
            if token.startswith(("보령", "금강")) or "조류관찰" in token:
                break
            if token in SITES:
                site = token
                if site == "회남":
                    chl = any("chl" in v.lower() for v in tokens[max(j - 10, 0) : j])
            if (
                site
                and re.fullmatch(r"20\d{1,2}[.-]\d{1,2}[.-]\d{1,2}\.*", token)
                and j + 3 < len(tokens)
            ):
                wt, ch, cell = (
                    tokens[j + 1 : j + 4] if chl else (tokens[j + 1], "", tokens[j + 2])
                )
                rows.append((path.name, published, site, token, wt, ch, cell))
    a = pd.DataFrame(
        rows,
        columns=[
            "file",
            "published",
            "site",
            "date_text",
            "wt_raw",
            "chla_raw",
            "cells_raw",
        ],
    )
    a["date"] = pd.to_datetime(
        a.date_text.str.rstrip("."), format="%Y.%m.%d", errors="coerce"
    )
    a["bad_date"] = (
        a.date.isna() | a.date.dt.year.ne(a.published.dt.year) | a.date.gt(a.published)
    )
    a["water_temp"] = pd.to_numeric(a.wt_raw.str.replace(",", "."), errors="coerce")
    a.loc[a.water_temp.ge(100), "water_temp"] = np.nan
    a["chla"] = pd.to_numeric(a.chla_raw, errors="coerce")
    n = a.cells_raw.str.split("(").str[0].str.replace(",", "")
    a["cells"] = pd.to_numeric(n.where(n.str.fullmatch("[0-9]+")), errors="coerce")
    return a.sort_values(["published", "file"], kind="stable").reset_index(drop=True)


def state_data(w, use_board=False):
    periods = pd.read_csv(
        DATA / "interim/alert_periods.csv", parse_dates=["start", "end"]
    )
    events = pd.read_csv(
        local(1) / "notices.csv", parse_dates=["effective", "registered", "distributed"]
    )
    if use_board:
        s = known_states(w, events)
        return s.set_index(KEY).board_stage
    result = {}
    for site, d in w.groupby("site_id"):
        cal = pd.date_range(d.issue_at.min() - DAY, d.issue_at.max())
        stage = pd.Series(0, index=cal)
        for r in periods[periods.site.eq(site)].itertuples():
            stage.loc[r.start : r.end] = r.stage
        for r in events[events.site.eq(site)].sort_values("effective").itertuples():
            stage.loc[r.effective :] = r.stage
        for t in d.issue_at:
            current = stage[t - DAY]
            # In the old manual only the day is known. Retain the historical exclusion explicitly.
            result[site, t] = (
                np.nan if t.year < 2025 and current != stage[t] else current
            )
    return pd.Series(result)


def asof(k, dates):
    """Apply an append-only sequence of dated editions. Conflicts remove a value going forward only."""
    history = {}
    k = iter(k.itertuples())
    record = next(k, None)
    for t in dates:
        while record is not None and record.published < t:
            day = record.date
            if not record.bad_date:
                if day not in history:
                    history[day] = (record, {c: set() for c in FIELDS})
                for c in FIELDS:
                    value = getattr(record, c)
                    if pd.notna(value):
                        history[day][1][c].add(value)
            record = next(k, None)
        out = {}
        for c in FIELDS:
            chosen = []
            for d in sorted(history, reverse=True):
                r, values = history[d]
                if len(values[c]) == 1 and np.isfinite(getattr(r, c)):
                    chosen.append(r)
                    if len(chosen) == 2:
                        break
            if chosen:
                r = chosen[0]
                check(r.date <= r.published < t, "공개 시차")
                out[c + "_last"] = getattr(r, c)
                out[c + "_age_days"] = (t - r.date).days
                out[c + "_available_at"] = r.published + DAY - pd.Timedelta(seconds=1)
                if c == "cells":
                    out["sample_date"] = r.date
                    out["source_file"] = r.file
            if len(chosen) > 1:
                out[c + "_prev"] = getattr(chosen[1], c)
                out[c + "_gap"] = (chosen[0].date - chosen[1].date).days
        yield dict(issue_at=t, **out)


def rebuild(w, rows, states, delay=0):
    k = rows.copy()
    k["published"] += delay * DAY
    out = []
    for site, g in w.groupby("site_id", sort=True):
        s = pd.DataFrame(asof(k[k.site.eq(site)], g.issue_at.sort_values()))
        s["site_id"] = site
        out.append(s)
    z = pd.concat(out, ignore_index=True).sort_values(KEY).reset_index(drop=True)
    z["state_asof"] = states.reindex(pd.MultiIndex.from_frame(z[KEY])).to_numpy()
    z["last_band"] = pd.cut(
        z.cells_last, [0, 1000, 10000, np.inf], labels=False, right=False
    )
    z["fresh"] = z.cells_age_days.le(14)
    z["quality"] = np.select(
        [z.cells_last.isna(), ~z.fresh], ["missing", "stale"], default="recent"
    )
    z["year"] = z.issue_at.dt.year
    z["month"] = z.issue_at.dt.month
    z["split"] = np.select(
        [z.year.eq(2026), z.year.ge(2022)], ["final", "development"], default="history"
    )
    return z
