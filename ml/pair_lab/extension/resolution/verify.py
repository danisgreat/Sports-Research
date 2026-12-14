"""Recompute source and output digests. Statistical and factual checks are separate."""

import gzip

import pandas as pd

from .. import DATA
from ..completion.verify import receipt, sha
from . import BASE, PREV, REPORT, save
from .build import KEY, MODULE, inputs, validate
from .replay import load, series


def read(name):
    return pd.read_csv(BASE / (name + ".csv.gz"), keep_default_na=False)


def verify():
    old = pd.read_csv(PREV / "manifest.csv")
    for r in old.itertuples():
        folder = {
            "module": MODULE.parent / "completion",
            "report": PREV,
            "private": DATA / "completion",
        }[r.location]
        if sha((folder / r.name).read_bytes()) != r.sha256:
            raise ValueError(r.name)
    d, alt = read("samples"), read("candidates")
    validate(d)
    validate(alt)
    q = pd.read_csv(REPORT / "coverage.csv", keep_default_na=False)
    raw = pd.read_csv(MODULE / "open.csv")
    if len(q) != 1400 or q.duplicated(KEY).any() or q.complete_schedule_verified.any():
        raise ValueError("scope")
    if len(
        q[q.still_unresolved]
        .merge(raw, on=KEY, how="outer", indicator=True, validate="1:1")
        .query("_merge!='both'")
    ):
        raise ValueError("missing evidence")
    if (
        q.new_samples.sum() != len(d)
        or q.now_dated.sum()
        + q.still_unresolved.sum()
        + q.status_now.isin(
            [
                "calendar_gap",
                "pre_launch",
                "off_cycle",
                "postponed",
                "cancelled",
                "tier_absent",
                "format_replaced",
                "hiatus",
            ]
        ).sum()
        != 1400
    ):
        raise ValueError("coverage")
    repl = q[q.candidate_samples > 0]
    if repl.duplicated(["sport", "candidate", "year"]).any() or repl.now_dated.any():
        raise ValueError("candidate overlap")
    l = pd.read_csv(REPORT / "sydney_ladders.csv")
    if len(l) != 67 or not l.agrees.all():
        raise ValueError("ladder")
    full = load()
    for pred in ["paths", "recent_paths"]:
        paths = read(pred)
        actual = full.loc[paths["sample"]].reset_index(drop=True)
        if (
            len(series(actual)) != len(paths)
            or paths["sample"].duplicated().any()
            or not paths.date.equals(actual.date)
            or not paths.league.equals(actual.league)
            or not (paths.date > paths.through).all()
        ):
            raise ValueError("path alignment")
    checks = pd.read_csv(REPORT / "cup_checks.csv")
    bad = checks[~checks.agrees].match
    if (
        read("cup_stats").match.isin(bad).any()
        or read("cup_events").match.isin(bad).any()
    ):
        raise ValueError("excluded feed")
    rosters = read("cup_rosters")
    for r in d[d.feed == "oceania"].itertuples():
        for side, pts in [(r.a, r.score_a), (r.b, r.score_b)]:
            p = rosters[(rosters.team == side) & (rosters.date == r.date)]
            if len(p) != 17 or p.points.sum() != pts:
                raise ValueError("roster")
    sel = (
        set(alt.source)
        | set(d.loc[d.feed != "reviewed", "source"])
        | set(checks.source)
    )
    nsw = d[d.feed == "league_unlimited"]
    for k in ["reference", "club_source", "opponent_source"]:
        sel.update(nsw[k])
    for name in ["geelong_staff", "geelong_undated", "australian_honours"]:
        tab = pd.read_csv(REPORT / f"{name}.csv", keep_default_na=False)
        for c in tab:
            sel.update(
                s.split("#")[0] for s in tab[c].astype(str) if s.startswith("https://")
            )
    receipts = pd.DataFrame([{"url": u, "sha256": receipt(u)} for u in sorted(sel)])
    if receipts.sha256.eq("").any():
        raise ValueError(receipts[receipts.sha256 == ""])
    save("receipts", receipts)
    save("open_evidence", raw)
    save("reviewed", inputs("reviewed"))
    records = []
    for root, pattern, location in [
        (BASE, "*.csv.gz", "private"),
        (REPORT, "*.csv", "report"),
        (MODULE, "*.py", "module"),
        (MODULE, "*.csv", "module"),
    ]:
        for f in sorted(root.glob(pattern)):
            if f.name == "manifest.csv":
                continue
            b = f.read_bytes()
            if f.suffix == ".gz":
                gzip.decompress(b)
            records.append(
                {
                    "location": location,
                    "name": f.name,
                    "bytes": len(b),
                    "sha256": sha(b),
                }
            )
    save("manifest", pd.DataFrame(records))
    print(
        "verified", len(old), len(records), len(receipts), len(d), len(alt), len(paths)
    )


if __name__ == "__main__":
    verify()
