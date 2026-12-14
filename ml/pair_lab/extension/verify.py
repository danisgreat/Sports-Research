"""Offline verification. Check receipts, source exclusions, training cutoffs, and outputs."""

import hashlib
import json

import numpy as np
import pandas as pd

from . import DATA, OUT, save


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify():
    def read(n):
        return pd.read_csv(DATA / (n + ".csv.gz"), low_memory=False)

    def report(n):
        return pd.read_csv(OUT / (n + ".csv"))

    blocked = report("source_readback").query("status=='BLOCKED_FOR_AI'")
    excluded = set(blocked.url)
    ledger = {}
    for p in sorted((DATA / "cache").glob("*.json")):
        rec = json.loads(p.read_text())
        url = rec["url"]
        require(
            url not in excluded and p.stem == hashlib.sha256(url.encode()).hexdigest(),
            "Source admission",
        )
        require(
            hashlib.sha256(p.with_suffix("").read_bytes()).hexdigest() == rec["sha256"],
            "Download hash",
        )
        ledger[url] = rec["sha256"]
    for p in OUT.glob("*_sources.csv"):
        for r in pd.read_csv(p).dropna(subset=["sha256"]).itertuples():
            require(ledger.get(r.url) == r.sha256, "Unmatched receipt " + p.name)
    scope = report("scope")
    require(
        len(scope) == 1400 and not scope.duplicated(["year", "sport", "rank"]).any(),
        "Scope",
    )
    require((scope.groupby(["sport", "year"]).size() == 20).all(), "Missing rank")
    s = read("espn_schedules")
    require(
        not (s.sport.eq("Basketball") & s.score_a.eq(0) & s.score_b.eq(0)).any(),
        "Basketball placeholder",
    )
    require(
        not s.loc[
            s.phase.isin(["all_star", "rising_stars", "forfeit"]), "eligible_scoring"
        ].any(),
        "Special game included",
    )
    reports = read("nba_reports_checked")
    gap = (
        pd.to_datetime(reports.date) - pd.to_datetime(reports.report_time.str[:10])
    ).dt.days
    require(
        gap.between(0, 1).all()
        and not reports.duplicated(
            ["report_time", "date", "match", "team", "player"]
        ).any(),
        "Bulletin identity",
    )
    for league in ["fbs", "nba"]:
        units = read("units_" + league)
        if league == "fbs":
            require(
                units.loc[units.outcome.eq("FG"), "points"].eq(3).all()
                and units.loc[units.outcome.eq("TD"), "points"].isin([6, 7, 8]).all()
                and not units.defense.eq(3).any(),
                "Drive attribution",
            )
        require(not units.duplicated(["game_id", "unit"]).any(), "Duplicate unit")
        games = s[s.league.eq(league) & s.eligible_scoring].set_index("game_id")
        for home, col in [(True, "score_a"), (False, "score_b")]:
            points = (
                units.points.where(units.home.eq(home), units.defense)
                .groupby(units.game_id)
                .sum()
            )
            require(
                points.eq(games[col].reindex(points.index)).all(),
                "Mismatch or excluded game",
            )
    weather = read("weather")
    require(
        not weather.duplicated(["fixture_key", "model"]).any()
        and (weather.lead_h >= 8).all(),
        "Weather",
    )
    require(
        weather.groupby("fixture_key").model.nunique().eq(2).all(),
        "Missing weather pair",
    )
    w = read("nba_minutes")
    require(w.lead.dropna().ge(15).all() and w.gap.gt(0).all(), "NBA cutoff")
    remaining = (
        (~w.out & w.pid.ne(w.removed)).groupby([w.team, w.game_id]).transform("sum")
    )
    require(
        w.replacement.isna().eq(remaining < 5).all(), "Unexplained missing replacement"
    )
    limited = (
        w[remaining < 5]
        .assign(eligible_after_removal=remaining)[
            ["team", "game_id", "date", "eligible_after_removal"]
        ]
        .drop_duplicates()
    )
    save("infeasible_replacements", limited)
    for k in ["minutes", "baseline", "replacement"]:
        available = w[remaining >= 5] if k == "replacement" else w
        require(
            available[k].between(0, 48).all()
            and np.allclose(available.groupby(["team", "game_id"])[k].sum(), 240),
            "NBA workload",
        )
    require(
        w.loc[(w.pid == w.removed) & (remaining >= 5), "replacement"].eq(0).all(),
        "NBA replacement",
    )
    h = read("nhl_minutes")
    require(
        h.gap.gt(0).all() and h.loc[h.removed, "replacement"].eq(0).all(),
        "NHL replacement",
    )
    for k in ["expected_minutes", "replacement"]:
        require(
            np.allclose(
                h.groupby(["team", "game", "defender"])[k].sum(),
                h.groupby(["team", "game", "defender"]).budget.first(),
            ),
            "NHL workload",
        )
    phases = read("phase_grids")
    require(
        np.allclose(phases.groupby(["competition", "phase"]).probability.sum(), 1),
        "Phase distributions",
    )
    games = report("replayed")
    require(len(games) == 6 and games.through.lt(games.day).all(), "Replay cutoff")
    require(
        len(report("replayed_sides")) == 32 and len(report("replayed_pairs")) == 56,
        "Supplied lines",
    )
    rows = []
    for p in sorted([*DATA.glob("*.csv.gz"), *OUT.glob("*.csv")]):
        if p.name == "manifest.csv":
            continue
        rows.append(
            {
                "file": p.name,
                "private": p.parent == DATA,
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        )
    save("manifest", pd.DataFrame(rows))
    print(
        len(ledger),
        "cache receipts",
        len(rows),
        "outputs",
        len(excluded),
        "excluded source URLs",
    )


if __name__ == "__main__":
    verify()
