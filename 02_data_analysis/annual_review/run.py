"""기존 결과를 다시 쓰지 않고 연차 원문 보완과 전수 대조, 그림, 민감도 검사를 수행한다."""

import hashlib

import numpy as np
import pandas as pd
from collect import BASE, OUT, RAW, collect, digest
from crosscheck import alerts, align, band, maxima, summary
from evaluate import compare
from extract import KEY, annual, press_notes, save
from figures import month_plot, site_plot
from pathspec import GitIgnoreSpec
from PIL import Image
from weekly import WKEY, build, coverage


def snapshot():
    h = hashlib.sha256()
    for folder in (
        "data/processed",
        "data/interim",
        "data/metadata",
        "src",
        "notebooks",
        "outputs",
        "reports",
    ):
        for p in sorted((BASE / folder).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                h.update(p.relative_to(BASE).as_posix().encode())
                h.update(digest(p).encode())
    return h.hexdigest()


def check_original():
    refs = pd.read_csv(BASE / "data/metadata/download_manifest.csv")
    assert refs.path.nunique() == len(refs) == 436
    assert refs.bytes.sum() == 237094980
    for item in refs.itertuples():
        p = BASE / item.path
        assert p.stat().st_size == item.bytes and digest(p) == item.sha256, item.path


def independent(w, m):
    # 후보일을 역산한 본 코드와 별개로, 각 월요일마다 다섯 날짜를 순서대로 직접 조회한다.
    assert band(pd.Series([999, 1000, 9999, 10000])).tolist() == [0, 1, 1, 2]
    assert len(w) == 1716 and not w.duplicated(WKEY).any() and not m.duplicated(KEY).any()
    n = m.dropna(subset="review_band").set_index(KEY)
    valid = set(n.index)
    old = m.dropna(subset="cells").sort_values("date")
    keyed = {}
    for key, sub in old.groupby("site"):
        keyed[key] = [
            tuple(x)
            for x in sub[["date", "available_at", "cells", "file", "cells_dispute"]].itertuples(
                index=False, name=None
            )
        ]
    for row in w.itertuples():
        candidates = [(row.site_id, row.issue_at + pd.Timedelta(days=t)) for t in [7, 6, 8, 5, 9]]
        take = next((k for k in candidates if k in valid and row.issue_at.year >= 2017), None)
        if take:
            assert row.review_date == take[1] and row.review_band == n.at[take, "review_band"]
        else:
            assert pd.isna(row.review_band)
        current = next(
            (
                z
                for z in reversed(keyed[row.site_id])
                if z[0] < row.issue_at
                and z[1] < row.issue_at
                and (pd.isna(z[4]) or pd.Timestamp(z[4]) >= row.issue_at)
            ),
            None,
        )
        if current:
            assert current[:4] == (
                row.sample_date,
                row.cells_available_at,
                row.cells_last,
                row.source_record_id,
            )
        else:
            assert pd.isna(row.cells_last)
    assert not w.loc[w.review_date.notna()].duplicated(["site_id", "review_date"]).any()
    assert w.loc[w.retro_only, "review_available_at"].isna().all()
    assert w.loc[w.value_hold.eq(True), "review_cells"].isna().all()
    assert not w.loc[w.shifted.eq(True), "strict_d7"].any()
    assert (
        w.review_band.notna().sum(),
        w.added.sum(),
        w.countable.sum(),
        (w.countable & w.recent_input).sum(),
    ) == (1332, 557, 1260, 701)


def check_outputs():
    ignore = GitIgnoreSpec.from_lines((BASE / ".gitignore").read_text().splitlines())
    for f in OUT.rglob("*"):
        if f.is_file():
            assert ignore.match_file(f.relative_to(BASE).as_posix())
    assert len(list(RAW.glob("*"))) == 9
    for name in ["coverage", "site_year"]:
        with Image.open(OUT / f"{name}.png") as im:
            assert min(im.info["dpi"]) >= 299.9 and im.width >= 3900
            im.verify()
    sizes = []
    for p in sorted(OUT.glob("*.csv")):
        if p.name == "dimensions.csv":
            continue
        frame = pd.read_csv(p)
        sizes.append((p.name, *frame.shape))
    save(pd.DataFrame(sizes, columns=["file", "rows", "columns"]), "dimensions")


def main():
    if not __debug__:
        raise RuntimeError("검증을 위해 Python 최적화 옵션을 해제하세요.")
    check_original()
    before = snapshot()
    collect()
    a = annual()
    q = press_notes()
    m = align(a, q)
    c = summary(a, m)
    peak = maxima(a, m)
    d = alerts()
    assert (
        len(a),
        a.ann_cells.count(),
        c.same_key.sum(),
        c.added.sum(),
        c.values_differ.sum(),
        c.bands_differ.sum(),
    ) == (1320, 1264, 696, 564, 10, 0)
    assert (len(peak), peak.agrees.sum()) == (64, 61)
    assert (len(d), d.diff_kwater.eq(0).sum(), d.diff_annual.eq(0).sum()) == (27, 25, 16)
    w = build(m, q)
    independent(w, m)
    panel = coverage(w)
    score = compare(w)
    assert score.loc[
        score.split.eq("rolling") & score.subset.eq("review") & score.threshold.eq(10000),
        "entry_hits",
    ].tolist() == [2, 0, 1]
    assert not np.isinf(score.select_dtypes(include="number")).any().any()
    eligible = pd.read_csv(OUT / "eligibility.csv")
    assert eligible.loc[eligible.period_end.eq(2025), "known_before_cutoff"].tolist() == [
        172,
        172,
        172,
    ]
    transitions = pd.read_csv(OUT / "official_transitions.csv")
    check = transitions[(transitions.first_year == 2022) & (transitions.site == "전체")].iloc[0]
    assert (check.n, check.stable, check.up, check.entry_n, check.same_week) == (
        624,
        582,
        21,
        13,
        3,
    )
    assert (m.bad_year_match.sum(), m.restored.sum(), m.shifted.sum()) == (4, 4, 4)
    assert q.drop_duplicates(KEY).status.value_counts().to_dict() == {
        "confirmed": 23,
        "candidate": 14,
        "mismatch": 1,
        "ambiguous_format": 1,
    }
    assert pd.read_csv(OUT / "press_sensitivity.csv").selected.sum() == 11
    month_plot()
    site_plot()
    check_outputs()
    assert snapshot() == before
    print(panel.loc[(panel.site == "전체") & (panel.period == "calendar")].to_string(index=False))
    print("검증 통과. 기존 데이터·코드·노트북·보고서·결과의 실행 전후 해시 일치", before[:12])


if __name__ == "__main__":
    main()
