"""공통 경로, 로그, CSV와 원본 무결성 관리."""

import csv
import datetime as dt
import hashlib
import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW, MID, OUT, EXT, META = (
    DATA / s for s in ("raw", "interim", "processed", "external", "metadata")
)
TABLE = ROOT / "outputs/tables"
FIG = ROOT / "outputs/figures"
MAP = ROOT / "outputs/maps"
LOG = ROOT / "logs"
MAN = META / "download_manifest.csv"
SITES = ["문의", "추동", "회남"]
for p in (RAW, MID, OUT, EXT, META, TABLE, FIG, MAP, LOG, ROOT / ".cache"):
    p.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/mpl"))
logging.basicConfig(
    format="%(asctime)s %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(), logging.FileHandler(LOG / "pipeline.log", encoding="utf8")],
)
log = logging.info


def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")


def save(df, path):
    df.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.10g")


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def reference():
    if not MAN.exists():
        return {}
    with MAN.open(encoding="utf-8-sig") as f:
        return {row["path"]: row for row in csv.DictReader(f)}


def append(path, row):
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8-sig" if new else "utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row))
        if new:
            writer.writeheader()
        writer.writerow(row)


LOCAL_MAN = META / "retrievals.local.csv"


def manifest():
    records = reference()
    if LOCAL_MAN.exists():
        with LOCAL_MAN.open(encoding="utf-8-sig") as f:
            records.update({r["path"]: r for r in csv.DictReader(f)})
    return records
