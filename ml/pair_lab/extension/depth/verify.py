"""Recheck frozen inputs, training cutoffs, projections and source receipts offline."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ..completion.verify import receipt, sha
from . import BASE, DATA, PREV, REPORT, save
from .align import read

HERE = Path(__file__).parent


def report(name):
    return pd.read_csv(REPORT / (name + ".csv"))


def inventory():
    folders = {
        "module": HERE.parent / "portfolio",
        "private": DATA / "portfolio",
        "report": PREV,
        "tests": HERE.parents[2] / "tests",
    }
    for r in pd.read_csv(PREV / "manifest.csv").itertuples():
        assert sha((folders[r.location] / r.name).read_bytes()) == r.sha256, r.name
    s = report("current")
    assert len(s) == 1400 and not s.duplicated(["sport", "rank", "year"]).any()
    assert not s.remaining.any() and not s.complete_schedule_verified.any()
    assert s.groupby(["sport", "year"]).size().eq(20).all()
    a = report("reviewed_samples")
    assert not a.eligible_for_training.any()
    q = s[s.remaining_before]
    assert len(q) == 17 and q.proposed.is_unique and q.year.eq(2020).all()
    for r in q.itertuples():
        assert (
            len(a[(a.sport == r.sport) & (a.year == r.year) & (a.league == r.proposed)])
            == r.proposed_games
        )
    assert s.now_dated.sum() == 1206 and s.still_unresolved.sum() == 6
    v = report("sample_years")
    assert v.rows.sum() == 70315 and v.checked.sum() == v.period_rows.sum() == 63215
    out = s.groupby("sport").agg(
        slots=("rank", "size"),
        dated=("now_dated", "sum"),
        direct_unresolved=("still_unresolved", "sum"),
        new_candidates=("remaining_before", "sum"),
        complete=("complete_schedule_verified", "sum"),
    )
    out["alternatives_all"] = out.slots - out.dated - out.direct_unresolved
    save(
        "coverage",
        out.join(v.groupby("sport")[["rows", "checked"]].sum()).reset_index(),
    )
    print(
        len(a),
        len(a[a.year.eq(2020)]),
        report("path_scores").eval("crps < prior_crps").sum(),
        flush=True,
    )


def check():
    trials = report("ostrava_trials")
    drives = read("ostrava_drives")
    assert trials.through.lt(trials.date).all()
    assert set(drives.date) == set(report("ostrava_books").query("matched").date)
    assert len(drives) == 153 and len(read("ostrava_individual")) == 509
    assert not read("ostrava_individual").player.str.casefold().eq("team").any()
    assert (
        drives.result.eq("TOUCHDOWN")
        .groupby(drives.date)
        .sum()
        .reindex(trials.date)
        .to_numpy()
        == trials.actual
    ).all()
    d = read("linked_final")
    assert len(d) == 15749 and d.gid.is_unique and d.game.is_unique
    assert d.plays.sum() == 1231570 and d.first_five_check.sum() == 15744
    m = read("mlb").set_index("game").loc[d.game]
    assert (d.H.to_numpy() == m.hruns).all() and (d.V.to_numpy() == m.vruns).all()
    assert read("games_checked").states_ok.all()
    for table in ["batting_checked", "pitching_checked"]:
        assert (
            read(table)
            .groupby("gid")
            .pa.sum()
            .reindex(d.gid)
            .eq(d.plate_appearances.to_numpy())
            .all()
        )
    p = report("player_checks")
    assert p.equal.eq(p.compared).all() and p.equal.sum() == 140554
    assert (
        read("hitting_exceptions").plateAppearances.eq(0).all()
        and read("pitching_exceptions").empty
    )
    assert len(report("coaching_checks").dropna(subset="managers")) == 210
    assert "NO UMPIRE" not in set(read("assignments").person)
    assert read("crew_review").agreed.sum() == 63523
    assert read("editorial").query("timely").hours.between(1, 72).all()
    for table in ["format_trials", "batter_trials", "first_five", "path_trials"]:
        t = read(table)
        assert (t.through < t.get("day", t.get("date"))).all()
        if table == "format_trials":
            assert np.allclose(t.home + t.tie + t.away, 1)
    w = read("wind_complete")
    assert (
        len(w) == 2276
        and w.game_id.nunique() == 1138
        and not w.duplicated(["game_id", "model"]).any()
    )
    for col in ["start", "comparison_time", "comparison_valid"]:
        w[col] = pd.to_datetime(w[col], utc=True)
    assert (w.comparison_valid <= w.start).all() and (
        w.start - w.comparison_time
    ).dt.total_seconds().between(3600, 86400).all()
    assert (
        w.comparison_mph.notna().all() and (w.taf_mph.isna() ^ w.hrrr_mph.isna()).all()
    )
    band = read("intervals")
    assert (band.calibration_through < band.date).all()
    assert np.allclose(
        read("rotations")
        .groupby(["team", "game_id"])[["sim_mean", "absent_mean"]]
        .sum(),
        240,
    )
    assert read("statuses").lead.ge(15).all()
    assert report("availability_checks").status.eq("Available").sum() == 6
    print(
        len(read("assignments")),
        len(read("availability")),
        len(band),
        band.after.mean(),
        flush=True,
    )


def manifest():
    rows = []
    for p in sorted((BASE / "requests").glob("*.json")):
        r = json.loads(p.read_bytes())
        assert sha(r["url"].encode()) == p.stem
        if "size" in r:
            assert receipt(r["url"]) == r["sha256"], r["url"]
        rows.append(r)
    v = pd.DataFrame(rows).sort_values("url")
    czech = v.url.str.startswith("https://www.ostravasteelers.cz/")
    # The first snapshot was closed while the Dutch report archive was still responding.
    initial = (
        v.url.isin(read("access_log").url)
        if (BASE / "access_log.csv.gz").exists()
        else ~czech
    )
    for suffix, subset in [
        ("", v[initial]),
        ("_ostrava", v[czech]),
        ("_followup", v[~(initial | czech)]),
    ]:
        save(
            "verified_sources" + suffix,
            subset.dropna(subset="size")[["url", "size", "sha256"]].astype(
                {"size": "int64"}
            ),
        )
        save("access_log" + suffix, subset[["url", "error"]], True)
    print(len(v), v["size"].count(), flush=True)
    files = []
    for kind, root, pattern in [
        ("module", HERE, "*.py"),
        ("tests", HERE.parents[2] / "tests", "test_depth.py"),
        ("report", REPORT, "*"),
        ("private", BASE, "*.csv.gz"),
    ]:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and path.name != "manifest.csv":
                b = path.read_bytes()
                if path.suffix == ".gz":
                    gzip.decompress(b)
                files.append([kind, path.name, len(b), sha(b)])
    if "--write" in sys.argv or (REPORT / "manifest.csv").exists():
        save(
            "manifest",
            pd.DataFrame(files, columns=["location", "name", "bytes", "sha256"]),
        )
    print(len(files), "artifacts")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    inventory()
    check()
    manifest()
