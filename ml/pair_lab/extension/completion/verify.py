"""Read back final outputs and check source custody separately from score truth."""

import gzip
import hashlib
import json
from pathlib import Path

import pandas as pd

from . import BASE, DATA, REPORT, save
from .aggregate import read
from .register import guard


def sha(b):
    return hashlib.sha256(b).hexdigest()


def receipt(u):
    cache = DATA / "cache" / sha(u.encode())
    rec = cache.with_suffix(".json")
    if not rec.exists():
        return ""
    info = json.loads(rec.read_text())
    if info["url"] != u or sha(cache.read_bytes()) != info["sha256"]:
        raise ValueError("bad receipt " + u)
    return info["sha256"]


def verify():
    d = read("samples")
    guard(d)
    active = read("nfl_assignments_final")
    field = active[active.off_pos != "RO"]
    if (
        len(field) != 7 * 1855
        or field.duplicated(["game_id", "name"]).any()
        or not field.groupby("game_id").off_pos.nunique().eq(7).all()
    ):
        raise ValueError("crew")
    predictions = read("paths")
    if not (predictions.date > predictions.through).all():
        raise ValueError("model chronology")
    if not (
        d.loc[predictions["sample"], "date"].to_numpy() == predictions.date.to_numpy()
    ).all():
        raise ValueError("sample index")
    if not (d.loc[predictions.example_path, "year"].to_numpy() < 2021).all():
        raise ValueError("path chronology")
    coverage = pd.read_csv(REPORT / "coverage.csv")
    if (
        coverage.duplicated(["sport", "rank", "year"]).any()
        or len(coverage) != 1400
        or coverage.complete_schedule_verified.astype(str).str.lower().eq("true").any()
    ):
        raise ValueError("scope")
    direct = set(d.loc[d.feed != "reviewed", "source"])
    extra = set(d.loc[d.feed == "top_league", "reference"]) | set(
        pd.read_csv(REPORT / "gamebook_references.csv").url
    )
    selected = sorted(direct | extra)
    checks = pd.DataFrame([{"url": u, "sha256": receipt(u)} for u in selected])
    if checks.sha256.eq("").any():
        raise ValueError(checks[checks.sha256.eq("")])
    save("receipts", checks)
    manual = pd.read_csv(Path(__file__).with_name("reviewed.csv"))
    save("manual_sources", manual)
    records = []
    for folder, mask in [
        (REPORT, "*.csv"),
        (BASE, "*.csv.gz"),
        (Path(__file__).parent, "*.py"),
        (Path(__file__).parent, "*.csv"),
    ]:
        for f in sorted(folder.glob(mask)):
            if f.name == "manifest.csv":
                continue
            content = f.read_bytes()
            if f.suffix == ".gz":
                gzip.decompress(content)
            records.append(
                {
                    "name": f.name,
                    "location": "private"
                    if folder == BASE
                    else "report"
                    if folder == REPORT
                    else "module",
                    "bytes": len(content),
                    "sha256": sha(content),
                }
            )
    save("manifest", pd.DataFrame(records))
    print(
        "read back",
        len(records),
        "products and modules",
        len(selected),
        "source receipts",
        len(d),
        "observations",
    )


if __name__ == "__main__":
    verify()
