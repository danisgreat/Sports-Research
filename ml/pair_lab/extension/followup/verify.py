"""Offline checks of prior artifacts, admitted inputs, model joins and delivered outputs."""

import gzip
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from .. import OLD
from ..completion.verify import receipt, sha
from . import BASE, DATA, PREV, REPORT, read, save
from .geelong import HANDBOOK
from .intervals import paired
from .register import report

HERE = Path(__file__).parent


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory():
    roots = {
        "module": HERE.parent / "depth",
        "private": DATA / "depth",
        "report": PREV,
        "tests": HERE.parents[2] / "tests",
    }
    old = pd.read_csv(PREV / "manifest.csv")
    for r in old.itertuples():
        assert digest(roots[r.location] / r.name) == r.sha256, r.name
    assert len(old) == 114
    print("prior artifacts", len(old), flush=True)
    files = [
        OLD / "tables" / name
        for name in [
            "NHL_TEAM_STATS.csv.gz",
            *[f"NHL_SHOTS_{i}.csv.gz" for i in range(2014, 2022)],
        ]
    ]
    save(
        "input_hashes",
        pd.DataFrame(
            [
                {"name": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
                for p in files
            ]
        ),
    )
    allowed = {
        "stmaryssc.com",
        "en.wikipedia.org",
        "www.hockeyarchives.info",
        "statsapi.mlb.com",
        "bet-done.com",
        "hrrrzarr.s3.amazonaws.com",
    }
    rows = []
    for p in sorted((BASE / "requests").glob("*.json")):
        q = json.loads(p.read_bytes())
        if urlsplit(q["url"]).hostname not in allowed or "size" not in q:
            continue
        assert sha(q["url"].encode()) == p.stem and receipt(q["url"]) == q["sha256"], q[
            "url"
        ]
        rows.append(q)
    assert receipt(HANDBOOK)
    s = pd.DataFrame(rows).sort_values("url")
    assert s.url.is_unique
    for col in [
        report("personnel").source,
        read("roster_moves").source,
        report("geelong").notice,
        report("verified_games").source.dropna(),
    ]:
        assert col.isin(s.url).all()
    save("verified_sources", s[["url", "size", "sha256"]])
    print("cached sources", len(s), flush=True)


def check():
    d = report("current")
    assert len(d) == 1400 and not d.duplicated(["sport", "rank", "year"]).any()
    assert (d.now_dated.sum(), d.alternative_only.sum(), d.still_unresolved.sum()) == (
        1210,
        188,
        2,
    )
    assert not d.complete_schedule_verified.any() and len(report("unresolved")) == 4
    assert (
        report("geelong").exact_score.sum() == 2
        and not report("geelong").eligible_for_training.any()
    )
    e = report("nba_events")
    assert (
        len(e) == 20 and e.action.eq("reconciled").sum() == 17 and e.mvp.count() == 13
    )
    changes = report("media_changes")
    assert changes.lead.eq(30).all() and len(changes) == 9
    assert len(read("nba_minutes")) == 48020 and np.allclose(
        read("media_sensitivity").groupby("team").minutes.sum(), 240
    )
    m = read("roster_moves")
    assert len(m) == 10089 and m.transaction.is_unique and m.team.nunique() == 30
    j = read("date_sensitivity")
    keys = ["game", "team"]
    assert (
        len(j) == 84832
        and j[j.dated.notna()].eval("dated < day", engine="python").all()
    )
    assert (
        not j[j.recent_placement][["ambiguous", "uncertain_date", "earlier_return"]]
        .any()
        .any()
    )
    assert np.allclose(
        j.groupby(keys).adjusted.sum(), j.groupby(keys).expected_pa.sum()
    )
    assert np.isclose(
        report("revised_sensitivity").adjusted_mae.iloc[0],
        (j.adjusted - j.actual).abs().mean(),
    )
    w = read("wind_panel")
    assert w.game_id.is_unique and w.both.sum() == 637 and w.grid_mph.count() == 645
    assert (w.grid_mph.notna() | w.taf_mph.notna()).all()
    grid = w.dropna(subset=["grid_mph"])
    for k in ["time_url", "u_url", "v_url"]:
        assert grid[k].isin(report("verified_sources").url).all()
    assert (
        pd.to_datetime(grid.cycle, utc=True) < pd.to_datetime(grid.start, utc=True)
    ).all()


def hockey():
    g = report("verified_games")
    assert len(g) == 8771 and g.game_id.is_unique and g.training.sum() == 8662
    assert (
        g[["final_home", "final_away"]].notna().all().all()
        and g.final_home.ne(g.final_away).all()
    )
    assert not g.final_basis.isin(["review", "one archive only"]).any()
    assert g[["source", "book", "tiebreak_source"]].notna().any(axis=1).all()
    assert (
        len(report("score_revisions")) == 82
        and report("score_revisions").winner_changed.sum() == 1
    )
    a = read("outcomes")
    assert a.home_win.eq(g.final_home.gt(g.final_away)).all()
    q = a[a.season.between(2015, 2020) & a.game_type.eq("REG")]
    z = pd.concat(
        [
            pd.DataFrame(
                {
                    "season": q.season,
                    "team": q[s],
                    "gf": q["final_" + s],
                    "ga": q["final_" + o],
                    "win": q["final_" + s] > q["final_" + o],
                }
            )
            for s, o in [("home", "away"), ("away", "home")]
        ]
    )
    sums = (
        z.groupby(["season", "team"])
        .agg(
            played=("win", "size"),
            victories=("win", "sum"),
            scored_ref=("gf", "sum"),
            conceded_ref=("ga", "sum"),
        )
        .sort_index()
    )
    v = report("hockey_standings").set_index(["season", "team"]).sort_index()
    assert (
        len(v) == 184
        and sums.index.equals(v.index)
        and np.array_equal(sums.values, v[sums.columns].values)
    )
    t = report("team_years")
    assert t.games.sum() == 2 * len(g) and t.wins.sum() == len(g)
    for role in ["shooters", "goalies"]:
        p = read(role)
        assert p.attempts.sum() == t.unblocked.sum() == 724471
        assert p.goals.sum() == t.goals.sum() == 47800
        assert p.on_target.sum() == t.on_target.sum()
        assert set(p.game_id) == set(g[g.training].game_id)
    assert len(report("personnel")) == 246 and len(read("player_history")) == 55
    f = read("regulation_trials")
    r = read("rolling")
    assert len(f) == len(r) == 1433 and set(r.game_id) == set(f.game_id)
    for v in [f, r]:
        assert v.through.lt(v.day).all() and v.game_id.is_unique
    assert np.allclose(f.new_home + f.new_level + f.new_away, 1)
    assert np.allclose(r.home_p + r.level + r.away_p, 1)
    pd.testing.assert_frame_equal(paired(r), report("paired_intervals"), atol=1e-10)


def manifest():
    rows = []
    for location, folder, pattern in [
        ("module", HERE, "*.py"),
        ("private", BASE, "*.csv.gz"),
        ("report", REPORT, "*"),
        ("tests", HERE.parents[2] / "tests", "test_followup.py"),
    ]:
        for p in sorted(folder.glob(pattern)):
            if not p.is_file() or p.name == "manifest.csv":
                continue
            if p.suffix == ".gz":
                with gzip.open(p) as f:
                    while f.read(1024 * 1024):
                        pass
            rows.append(
                {
                    "location": location,
                    "name": p.name,
                    "bytes": p.stat().st_size,
                    "sha256": digest(p),
                }
            )
    if "--write" in sys.argv or (REPORT / "manifest.csv").exists():
        save("manifest", pd.DataFrame(rows))
    print("verified artifacts", len(rows))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    inventory()
    check()
    hockey()
    manifest()
