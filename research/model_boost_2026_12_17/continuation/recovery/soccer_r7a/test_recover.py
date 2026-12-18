"""Read-only regression tests on the private receipts and pinned output."""

import csv
import hashlib
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "sporty_reserves", Path(__file__).with_name("recover.py")
)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_club_disambiguation():
    assert report.old.canon("Csdc Espanol Reserve") != report.old.canon(
        "Centro Espanol Reserves"
    )
    assert report.club("Unidentified") is None


def test_rebuild(tmp_path):
    if not (report.D / "receipts.csv").exists():
        pytest.skip("Private receipts required")
    report.normalize(tmp_path)
    f = tmp_path / "matches.csv"
    rows = list(csv.DictReader(f.open(encoding="utf8")))
    assert hashlib.sha256(f.read_bytes()).hexdigest() == report.EXPECTED
    assert len(rows) == 43
    assert all(
        r["endpoint"] == "FT_90"
        and "2011-12-16" <= r["date"] < "2026-12-15"
        and r["home_score"].isdigit()
        and r["away_score"].isdigit()
        for r in rows
    )
    assert len({(r["date"], r[k]) for r in rows for k in ["home", "away"]}) == 2 * len(
        rows
    )
    assert sum("both_feeds" in r["source_ref"] for r in rows) == 19
    assert (
        len(list(csv.DictReader((tmp_path / "conflicts.csv").open(encoding="utf8"))))
        == 2
    )
    previous = report.D.parents[1] / "recovery/soccer_r7a/matches.csv"
    if previous.exists():

        def keys(path):
            return {
                tuple(
                    r[k] for k in ("date", "home", "away", "home_score", "away_score")
                )
                for r in csv.DictReader(path.open(encoding="utf8"))
            }

        assert keys(previous) <= keys(f)
