"""Verify archive identity, cross-table relationships, cutoffs and published file custody."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ..completion.verify import receipt, sha
from . import BASE, DATA, PREV, REPORT, save
from .coverage import KEY, read

HERE = Path(__file__).parent


def audit():
    if not __debug__:
        raise RuntimeError("Do not disable assertions")
    for item in pd.read_csv(PREV / "manifest.csv").itertuples():
        folder = {
            "module": HERE.parent / "resolution",
            "report": PREV,
            "private": DATA / "resolution",
        }[item.location]
        assert sha((folder / item.name).read_bytes()) == item.sha256, item.name
    s = pd.read_csv(REPORT / "current.csv")
    assert (
        len(s) == 1400
        and not s.duplicated(KEY).any()
        and not s.complete_schedule_verified.any()
    )
    categories = pd.DataFrame(
        [
            s.now_dated,
            s.still_unresolved,
            # County Championship 2021 also has a Bob Willis Trophy record.
            s.substitute_evidence & ~s.now_dated,
            s.candidate.notna(),
            s.proposed.notna(),
            s.remaining,
        ]
    )
    assert categories.sum().eq(1).all()
    p = read("alternative_index")
    extra = pd.read_csv(REPORT / "extra.csv")
    keys = ["sport", "league", "year"]
    massey = read("massey").assign(
        sport="Rugby league", league="Ron Massey Cup", year=2015
    )
    counts = pd.concat([p[keys], extra[keys], massey[keys]]).groupby(keys).size()
    q = s[s.proposed.notna()].rename(columns={"proposed": "league"})
    assert not q.duplicated(keys).any()
    for r in q.itertuples():
        assert counts[r.sport, r.league, r.year] == r.proposed_games
    games = read("league")
    assert games.game.is_unique and not set(games.source) & set(
        pd.read_csv(PREV / "cup_checks.csv").source
    )
    assert games.events.sum() == len(read("events")) and games.officials.sum() == len(
        read("crew")
    )
    for r in games.dropna(subset=["path"]).itertuples():
        t = json.loads(r.path)
        assert [sum(v for _, side, v in t if side == i) for i in (0, 1)] == [
            r.score_a,
            r.score_b,
        ]
    trials = read("phase_paths")
    assert (trials.through < trials.date).all()
    senior = pd.read_csv(REPORT / "premiership_trials.csv")
    assert len(senior) == 8 and senior.series.eq("119 preseason").all()
    f = read("innings")
    v = (
        f[~f.super_over]
        .groupby("game")
        .agg(runs=("runs", "sum"), extras=("extras", "sum"))
    )
    assert (
        (v.runs - v.extras)
        .eq(read("players").groupby("game").runs.sum().reindex(v.index))
        .all()
    )
    assert read("t20_paths").trained_through.lt("2021").all()
    r = read("rotations")
    assert np.allclose(
        r.groupby(["game_id", "team"])[["sim_mean", "absent_mean"]].sum(), 240
    )
    assert r[["sim_mean", "absent_mean"]].max().max() <= 48 + 1e-8
    assert read("asof").lead.between(15, 2880, inclusive="left").all()
    band = read("intervals")
    assert band.calibration_through.lt(band.date).all()
    assert (band.lo.le(band.p10) & band.p90.le(band.hi)).all()
    links = pd.read_csv(REPORT / "linked_reports.csv")
    assert links.game.is_unique and set(links.game) <= set(games.game)
    assert links.minutes_from_start.between(60, 1440).all()
    pairs = pd.read_csv(REPORT / "pair_checks.csv")
    assert (
        pairs.request.nunique() == 6
        and not pairs.eligible_live.any()
        and pairs.through.lt(pairs.date).all()
    )
    for suffix, hours in [("", 1), ("_six_hours", 6)]:
        t = read("forecast_pairs" + suffix).dropna(subset=["issued"])
        start = pd.to_datetime(t.start, utc=True)
        issued = pd.to_datetime(t.issued, utc=True)
        valid = pd.to_datetime(t.effective, utc=True)
        assert (start - issued).dt.total_seconds().between(
            3600 * hours, 43200
        ).all() and ((valid > issued) & (valid <= start)).all()
    print("Checked tables and prior hashes", flush=True)
    urls = []
    for path in sorted((BASE / "requests").glob("*.json")):
        i = json.loads(path.read_bytes())
        u = i["url"]
        assert sha(u.encode()) == path.stem
        if "size" in i:
            assert receipt(u) == i["sha256"], u
            urls.append(i)
    print(len(urls), "receipts", flush=True)
    save(
        "verified_sources",
        pd.DataFrame(urls)[["url", "size", "sha256"]].sort_values("url"),
    )
    files = []
    for kind, root, pattern in [
        ("module", HERE, "*"),
        ("private", BASE, "*.csv.gz"),
        ("report", REPORT, "*"),
        ("tests", HERE.parents[2] / "tests", "test_portfolio.py"),
    ]:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and path.name != "manifest.csv":
                b = path.read_bytes()
                if path.suffix == ".gz":
                    gzip.decompress(b)
                files.append([kind, path.name, len(b), sha(b)])
    if "--write" in sys.argv:
        save(
            "manifest",
            pd.DataFrame(files, columns=["location", "name", "bytes", "sha256"]),
        )
    print(len(files), "artifacts")


if __name__ == "__main__":
    audit()
