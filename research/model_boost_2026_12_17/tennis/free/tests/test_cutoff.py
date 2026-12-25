"""Nothing the shipped tennis model learned from is later than the owner's cut-off: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z.

The lists give days, not times.  A match dated 20 December anywhere on earth was over by the cut-off; one dated 21 December is not
proven to be, so 20 December is the last playing day allowed.  The day after it is the last day a result may become known.
    python -m pytest -q <this file>"""
import csv
import gzip
import json
import os
from datetime import date
from pathlib import Path

import pytest

FREE = Path(__file__).resolve().parents[1]
SERVED = FREE / "params"
LAST = date(2026, 12, 20).toordinal()


def rows(name):
    with gzip.open(SERVED / name, "rt", encoding="utf8") as fp:
        return list(csv.DictReader(fp))


def test_no_shipped_result_or_state_is_later_than_the_cut_off():
    log = json.loads((SERVED / "free_refresh.json").read_text(encoding="utf8"))
    if log["runs"]:
        pytest.skip("the weekly refresh has added later results on purpose")
    meta = json.loads((SERVED / "free_params.json").read_text(encoding="utf8"))
    assert log["cutoff_utc"] == meta["cutoff"]["utc"] == "2026-12-21T13:00:00Z"
    assert "22 December 2026, 12:00 AM AEDT" in log["known"] and "2026-12-21 13:00 UTC" in log["known"]
    assert date.fromisoformat(log["end"]).toordinal() == LAST and max(log["complete"].values()) <= log["end"]
    assert date.fromisoformat(meta["fit_day"]).toordinal() == LAST + 1 == max(s["ord"] for s in meta["snapshots"])
    assert max(int(e["day"]) for e in rows("free_events.csv.gz")) <= LAST
    for f in ["free_state_quiet.csv.gz", *(s["file"] for s in meta["snapshots"])]:
        assert max(int(r["last"]) for r in rows(f)) <= LAST
    assert len(list(SERVED.glob("free_state_*.csv.gz"))) == 1 + len(meta["snapshots"])      # no state of an older fit is left


def test_no_row_of_the_training_table_is_later_than_the_cut_off():
    """The table itself is private: data/tennis/final_training/, or the folder named in TENNIS_FINAL_TRAINING."""
    pd = pytest.importorskip("pandas")
    d = Path(os.environ.get("TENNIS_FINAL_TRAINING") or FREE.parents[4] / "data/tennis/final_training")
    if not (d / "table.parquet").exists():
        pytest.skip("the private training table is not on this computer")
    t = pd.read_parquet(d / "table.parquet", columns=["source", "file", "tdate", "day", "exact_day"])
    last = pd.Timestamp("2026-12-20")
    assert t.day.max() <= last and pd.to_datetime(t.exact_day).max() <= last and t.tdate.max() <= last and (d / "end.txt").read_text().strip() == "2026-12-20"
    assert t.source.ne("").all() and not t.file.astype(str).str.contains("running_20261223|swarm.*flashscore").any()


def test_no_flashscore_material_in_the_shipped_files():
    """Its terms forbid collecting it; what was fetched on 23 December 2026 is withheld."""
    assert not list(SERVED.glob("*fs_*"))
    for p in SERVED.iterdir():
        b = p.read_bytes()
        b = gzip.decompress(b) if p.suffix == ".gz" else b
        assert b"lashscore" not in b, p.name


def test_private_rows_stay_in_their_own_folder():
    pd = pytest.importorskip("pandas")
    d = Path(os.environ.get("TENNIS_FINAL_TRAINING") or FREE.parents[4] / "data/tennis/final_training")
    if not (d / "sources.csv").exists():
        pytest.skip("no training table made after the gap fill on this computer")
    t = pd.read_parquet(d / "table.parquet", columns=["source", "private_only"])
    assert t.private_only.eq(0).all() and not t.source.eq("umpiry").any()
    if (d / "private_umpiry/table.parquet").exists():
        x = pd.read_parquet(d / "private_umpiry/table.parquet", columns=["source", "private_only", "tdate", "day", "exact_day", "round"])
        last = pd.Timestamp("2026-12-20")
        assert x.day.max() <= last and pd.to_datetime(x.exact_day).max() <= last
        assert x["round"][x.tdate > last].str.startswith("Q").all()  # qualifying played on 20 December of an event whose main draw starts on the 21st
        assert (x.private_only.eq(1) == x.source.eq("umpiry")).all() and x.private_only.sum() == len(x) - len(t)
