"""1주차 스냅샷과 보고서, Git 공유 후보의 일관성을 점검한다."""

import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import nbformat
import pandas as pd
from pathspec import GitIgnoreSpec
from PIL import Image, ImageStat

from utils import (
    META,
    MID,
    OUT,
    RAW,
    ROOT,
    TABLE,
    digest,
    log,
    manifest,
    reference,
    save,
)

PATTERNS = [
    r"\b01[016789][ -]\d{3,4}[ -]\d{4}\b",
    r"\b\d{6}-[1-4]\d{6}\b",
    r"[\w.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    r"(?:serviceKey|api_key|DATA_GO_KR_KEY|password|access_token)\s*=\s*['\x22]?[A-Za-z0-9%/_+-]{10,}",
    r"(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9_-]{18,}",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    r"(?<![a-z0-9_./-])/home/[a-z0-9_.-]+/",
]


def csv(folder, name):
    return pd.read_csv(folder / (name + ".csv"))


def boundaries():
    """메모리에서만 경계 조건을 단위 시험한다. 관측 파일을 읽거나 쓰지 않는다."""
    from alerts import band
    from merge_data import weekly_samples

    assert band(pd.Series([999, 1000, 9999, 10000])).tolist() == [0, 1, 1, 2]
    issue = pd.Timestamp("2000-01-03")
    cal = pd.DataFrame({"site_id": ["A", "B"], "issue_at": [issue, issue]})
    dates = issue + pd.to_timedelta([-10, -5, 6, 8, 4, 10], unit="D")
    checks = pd.DataFrame(
        {
            "site": list("AAAABB"),
            "date": dates,
            "file": "test",
            "available_at": dates + pd.Timedelta(days=5),
            "cells": [999, 1000, 10000, 999, 1000, 1000],
            "water_temp": float("nan"),
            "chla": float("nan"),
        }
    )
    for name in ["cells", "water_temp", "chla"]:
        checks[name + "_dispute"] = pd.NaT
    test = weekly_samples(cal, checks).set_index("site_id")
    assert test.loc["A", "cells_last"] == 999 and test.loc["A", "lead_days"] == 6
    assert test.loc["A", "target_band"] == 2 and pd.isna(test.loc["B", "target_cells"])
    log("동률·창 밖 날짜·공표 시각 경계·농도 문턱 단위 시험 통과")


def counts():
    """공표일, 표본, 검증 구간, 공통 분모를 독립적으로 다시 계산한다."""
    refs, live = reference(), manifest()
    assert len(refs) == len(live) == 436
    assert len({v["sha256"] for v in refs.values()}) == 436
    assert sum(int(v["bytes"]) for v in refs.values()) == 237094980
    assert set(live) == {p.relative_to(ROOT).as_posix() for p in RAW.rglob("*") if p.is_file()}
    changed = []
    for key, v in live.items():
        path = ROOT / key
        assert path.stat().st_size == int(v["bytes"]) and digest(path) == v["sha256"], key
        if v["sha256"] != refs[key]["sha256"]:
            changed.append(key)
    if changed:
        log("최초 판본과 해시가 다른 파일 %d개. 표와 기간 대조 필요", len(changed))
    q = csv(META, "data_quality")
    c = csv(META, "data_catalog")
    assert len(q) == 18 and len(c) == 25 and q.files.sum() == 436
    assert q.bytes.sum() == sum(int(v["bytes"]) for v in live.values())
    assert c.loc[c.id.isin(q.id), "total100"].astype(int).between(0, 100).all()
    assert (c.loc[~c.id.isin(q.id), "quality20"] == "미검증").all()
    for r in q.itertuples():
        assert len(csv(TABLE, "column_profile").query("id==@r.id")) == r.profile_cols
        cat = c[c.id.eq(r.id)].iloc[0]
        assert (int(cat.rows), int(cat.cols), int(cat.bytes)) == (r.rows, r.cols, r.bytes)
    a = csv(MID, "reports_all")
    s = csv(OUT, "samples")
    assert (len(a), a.bad_date.sum(), len(s), s.cells.count(), s.cells_dispute.count()) == (
        2142,
        14,
        856,
        852,
        4,
    )
    assert not s.duplicated(["site", "date"]).any()
    assert s.cells.ge(10000).sum() == 131
    assert s.loc[s.date.str[5:7].isin(["08", "09"]), "cells"].ge(10000).sum() == 111
    keys = ["site_id", "issue_at"]
    x = csv(OUT, "weekly_integrated")
    i = csv(OUT, "weekly_inputs")
    y = csv(OUT, "weekly_targets")
    assert list(x) == list(csv(META, "weekly_dictionary").field)
    assert not set(i).intersection(y).difference(keys)
    assert x.shape == (1716, 67) and i.shape == (1716, 17) and y.shape == (1716, 10)
    both = i.merge(y, on=keys, validate="1:1")
    pd.testing.assert_frame_equal(both, x[both.columns])
    d = pd.to_datetime(x.issue_at)
    assert d.dt.weekday.eq(0).all() and d.nunique() == 572
    for k in ["cells", "chla", "water_temp"]:
        avail = pd.to_datetime(i[k + "_available_at"])
        assert (avail.isna() | (avail < d)).all()
    t = pd.to_datetime(y.target_sample_date)
    assert ((t - d).dt.days.fillna(-1) == y.lead_days.fillna(-1)).all()
    assert (t.isna() | (pd.to_datetime(y.target_available_at) >= t)).all()
    assert not y.dropna(subset="target_cells").duplicated(["site_id", "target_sample_date"]).any()
    assert y.lead_days.value_counts().to_dict() == {7: 715, 8: 55, 9: 5}
    usable = x.target_cells.notna()
    assert x.target_band.value_counts().to_dict() == {0: 499, 1: 194, 2: 82}
    result = {
        "total": len(x),
        "valid": usable.sum(),
        "exact": x.lead_days.eq(7).sum(),
        "state": x.state_t7.count(),
        "both": (usable & x.cells_last.notna()).sum(),
        "recent": (usable & x.cells_age_days.le(14)).sum(),
        "weather": x[["air_temp_7d", "wind_7d", "sunshine_7d"]].dropna().shape[0],
        "hydro": x[["inflow_7d", "outflow_7d"]].dropna().shape[0],
        "rain": x.rain_7d.count(),
    }
    assert result == csv(TABLE, "join_rates").set_index("test").matched.to_dict()
    assert list(result.values()) == [1716, 775, 715, 1712, 763, 621, 1678, 1716, 39]
    paired = x.dropna(subset=["state_asof", "state_t7"])
    diff = paired.state_t7 - paired.state_asof
    assert (len(diff), diff.eq(0).sum(), diff.gt(0).sum(), diff.lt(0).sum()) == (1711, 1619, 45, 47)
    val = csv(MID, "development_predictions")
    assert len(val) == 170 and (val.target_band == 2).sum() == 31
    assert [sum((val.target_band == 2) & (val[m] == 2)) for m in ["B0", "B1", "B2"]] == [18, 0, 0]
    roll = csv(MID, "rolling_predictions")
    assert len(roll) == 296 and roll.issue_at.max() < "2026"
    entry = roll.target_band.ge(2) & roll.actual_prev.lt(2)
    assert (entry.sum(), (entry & roll.B0.eq(2)).sum(), (entry & roll.B2.eq(2)).sum()) == (13, 2, 1)
    log("출처·표본·주간 키·공개일·결합률·성능 건수 검증 완료")


def validate_notebook(p):
    book = nbformat.read(p, as_version=4)
    nbformat.validate(book)
    code = [c for c in book.cells if c.cell_type == "code"]
    assert [c.execution_count for c in code] == list(range(1, len(code) + 1))
    assert any(c.outputs for c in code)
    parts = [c.source for c in book.cells]
    for cell in code:
        for obj in cell.outputs:
            assert obj.output_type != "error"
            parts.append(obj.get("text", ""))
            parts.extend(v for k, v in obj.get("data", {}).items() if k.startswith("text/"))
    return len(code), "\n".join(parts)


def verify_sharing():
    spec = GitIgnoreSpec.from_lines((ROOT / ".gitignore").read_text().splitlines())
    for name in [
        ".env",
        ".env.private",
        "logs/run.log",
        ".venv/bin/python",
        "data/raw/doc.pdf",
        "data/external/api.xml",
        "data/processed/test.csv",
        "data/interim/test.csv",
        "data/metadata/retrievals.local.csv",
        "outputs/tables/column_profile.csv",
        "outputs/tables/jumps.csv",
        "outputs/tables/rain_month_check.csv",
        "data/metadata/site_mapping.csv",
        "test.key",
        ".cache/data",
    ]:
        assert spec.match_file(name), name
    assert not spec.match_file(".env.example") and not os.getenv("PYTHONOPTIMIZE")
    assert (ROOT / ".env.example").read_text().strip().endswith("DATA_GO_KR_KEY=")
    files = []
    books = 0
    cells = 0
    pictures = 0
    links = []
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = [
            d
            for d in dirs
            if d
            not in (
                ".venv",
                "venv",
                ".cache",
                "__pycache__",
                ".git",
                "logs",
                ".ipynb_checkpoints",
                ".ruff_cache",
            )
        ]
        for name in names:
            p = Path(folder) / name
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith("data/raw/"):
                assert spec.match_file(rel)
                continue
            public = not spec.match_file(rel)
            if rel.startswith(("data/processed/", "data/interim/", "data/external/")):
                assert not public
            if (
                rel.startswith("data/external/")
                or rel.endswith(".local.csv")
                or (name.startswith(".env") and not public)
            ):
                continue
            if (
                not public
                and rel
                not in [
                    "outputs/tables/column_profile.csv",
                    "data/metadata/site_mapping.csv",
                    "outputs/tables/rain_month_check.csv",
                    "outputs/tables/jumps.csv",
                ]
                and not rel.startswith(("data/interim/", "data/processed/"))
            ):
                continue
            if rel == "outputs/tables/file_inventory.csv":
                continue
            files.append([rel, "공유 검토 후보" if public else "로컬 전용"])
            if not public:
                continue
            assert not p.is_symlink()
            if p.suffix == ".png":
                with Image.open(p) as pic:
                    assert pic.size == (3300, 1920) and min(pic.info["dpi"]) >= 299.99
                    assert min(ImageStat.Stat(pic.convert("RGB")).stddev) > 5
                    pictures += 1
                continue
            if p.suffix == ".ipynb":
                n, body = validate_notebook(p)
                cells += n
                books += 1
            else:
                body = p.read_text(encoding="utf-8-sig")
            for k, pat in enumerate(PATTERNS):
                assert not re.search(pat, body, re.IGNORECASE), (rel, "공개 검토 필요", k)
            if p.suffix == ".md":
                for target in re.findall(r"\]\(([^)]+)\)", body):
                    parsed = urlsplit(target)
                    if parsed.scheme or not parsed.path:
                        continue
                    dest = (p.parent / unquote(parsed.path)).resolve()
                    links.append((dest, rel, target))
    assert books == 5 and cells == 16 and pictures == 8
    assert len(list((ROOT / "reports").glob("*.md"))) == 11 and (ROOT / "README.md").is_file()
    files.append(["outputs/tables/file_inventory.csv", "공유 검토 후보"])
    save(pd.DataFrame(sorted(files), columns=["path", "scope"]), TABLE / "file_inventory.csv")
    for dest, rel, target in links:
        assert dest.is_file() and dest.is_relative_to(ROOT), (rel, target)
        assert not spec.match_file(dest.relative_to(ROOT).as_posix()), (rel, target)
    for k, pat in enumerate(PATTERNS):
        assert not re.search(pat, (TABLE / "file_inventory.csv").read_text(), re.IGNORECASE), k
    log(
        "노트북 %d개·코드 셀 %d개·그림 %d개·내부 링크 %d개 검사 완료",
        books,
        cells,
        pictures,
        len(links),
    )
    log("제외 패턴과 공유 후보 텍스트 검사 완료. 원본별 경로는 별도 수집 목록 참조")


if __name__ == "__main__":
    boundaries()
    counts()
    verify_sharing()
