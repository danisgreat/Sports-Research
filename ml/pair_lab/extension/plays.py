"""Construct possession proxies and recorded drives. Require exact score reconciliation."""

import hashlib
import io

import numpy as np
import pandas as pd

from . import DATA, YEARS, fetch, save
from .college import URL


def nba(b):
    cols = [
        "game_id",
        "team_id",
        "home_team_id",
        "away_team_id",
        "game_play_number",
        "type_text",
        "score_value",
        "scoring_play",
        "shooting_play",
        "period_number",
    ]
    p = pd.read_parquet(io.BytesIO(b), columns=cols).sort_values(
        ["game_id", "game_play_number"]
    )
    typ = p.type_text.fillna("")
    rebound = typ.str.contains("Defensive Rebound", case=False)
    p = p[
        (
            rebound
            | p.shooting_play.eq(True)
            | p.scoring_play.eq(True)
            | typ.str.contains("Turnover|Free Throw", case=False)
        )
        & (p.team_id.eq(p.home_team_id) | p.team_id.eq(p.away_team_id))
    ].copy()
    p["home"] = p.team_id.eq(p.home_team_id) ^ rebound.loc[p.index]
    p["points"] = p.score_value.where(p.scoring_play.eq(True), 0)
    # Early ESPN seasons mark made free throws as scoring plays worth zero.
    p.loc[
        p.scoring_play.eq(True)
        & p.type_text.str.contains("Free Throw", case=False)
        & p.points.eq(0),
        "points",
    ] = 1
    p["unit"] = (
        p[["game_id", "period_number", "home"]]
        .ne(p[["game_id", "period_number", "home"]].shift())
        .any(axis=1)
        .cumsum()
    )
    p["end"] = p.type_text.str.replace("\n", " ", regex=False)
    d = (
        p.groupby(["game_id", "unit", "home"])
        .agg(
            points=("points", "sum"), plays=("team_id", "size"), outcome=("end", "last")
        )
        .reset_index()
    )
    d["defense"] = 0
    return d


def assign_delayed_scores(d, delta, side):
    # Some feeds first display a made field goal or touchdown on the next
    # drive. Only move the same team's points when the result identifies
    # the score and the receiving drive has no matching scoring result.
    following = delta.groupby(d.game_id).shift(-1)
    fg = d.outcome.eq("FG") & following.eq(3)
    td = d.outcome.eq("TD") & following.isin([6, 7, 8])
    next_result = d.outcome.groupby(d.game_id).shift(-1)
    next_side = d.home.groupby(d.game_id).shift(-1)
    other = next_result.isin(
        ["PUNT", "DOWNS", "END OF GAME", "END OF HALF", "INT", "FUMBLE", "MISSED FG"]
    )
    other |= next_result.isin(["FG", "TD"]) & next_side.ne(side)
    move = following.where((fg | td) & other & delta.eq(0) & d.home.eq(side), 0)
    return delta + move - move.groupby(d.game_id).shift(fill_value=0)


def cfb(b):
    cols = [
        "game_id",
        "drive.id",
        "drive.team.abbreviation",
        "homeTeamAbbrev",
        "awayTeamAbbrev",
        "homeScore",
        "awayScore",
        "drive.result",
        "drive.offensivePlays",
    ]
    p = pd.read_parquet(io.BytesIO(b), columns=cols).rename(
        columns={
            "drive.id": "unit",
            "drive.team.abbreviation": "offense",
            "drive.result": "outcome",
            "drive.offensivePlays": "plays",
        }
    )
    p["unit"] = pd.to_numeric(p.unit, errors="coerce")
    d = (
        p.groupby(["game_id", "unit"])
        .agg(
            {
                "homeScore": "max",
                "awayScore": "max",
                "offense": "first",
                "homeTeamAbbrev": "first",
                "awayTeamAbbrev": "first",
                "outcome": "first",
                "plays": "first",
            }
        )
        .reset_index()
    )
    d["home"] = d.offense.eq(d.homeTeamAbbrev)
    valid = d.home | d.offense.eq(d.awayTeamAbbrev)
    a = d.homeScore - d.groupby("game_id").homeScore.shift(fill_value=0)
    b = d.awayScore - d.groupby("game_id").awayScore.shift(fill_value=0)
    a = assign_delayed_scores(d, a, True)
    b = assign_delayed_scores(d, b, False)
    valid &= a.isin([0, 2, 3, 6, 7, 8]) & b.isin([0, 2, 3, 6, 7, 8])
    d["points"] = a.where(d.home, b)
    d["defense"] = b.where(d.home, a)
    # Reject the entire game if timing or attribution is still ambiguous.
    valid &= ~d.outcome.eq("FG") | d.points.eq(3)
    valid &= ~d.outcome.eq("TD") | d.points.isin([6, 7, 8])
    valid &= d.defense.ne(3)
    valid &= ~d.outcome.isin(
        ["PUNT", "DOWNS", "END OF GAME", "END OF HALF", "INT", "FUMBLE", "MISSED FG"]
    ) | (d.points.eq(0) & d.defense.isin([0, 2]))
    return d[valid.groupby(d.game_id).transform("all")][
        ["game_id", "unit", "home", "points", "defense", "outcome", "plays"]
    ]


def reconcile(d, s):
    d = d.copy()
    d["a"] = d.points.where(d.home, d.defense)
    d["b"] = d.points.where(~d.home, d.defense)
    g = d.groupby("game_id").agg(
        a=("a", "sum"), b=("b", "sum"), sides=("home", "nunique")
    )
    v = g.merge(
        s[["game_id", "score_a", "score_b", "date"]], on="game_id", validate="1:1"
    )
    ids = v[v.a.eq(v.score_a) & v.b.eq(v.score_b) & v.sides.eq(2)]
    return d.drop(columns=["a", "b"]).merge(ids[["game_id", "date"]], on="game_id")


def simulate(t, n, seed):
    rng = np.random.default_rng(seed)
    sizes = t.groupby(["game_id", "home"]).size().unstack().sort_index(axis=1)
    counts = sizes.to_numpy(int)[rng.integers(len(sizes), size=n)]
    out = np.zeros((2, n), int)
    for side in (0, 1):
        bank = t.loc[t.home.eq(bool(side)), ["points", "defense"]].to_numpy(int)
        size = counts[:, side]
        events = bank[rng.integers(len(bank), size=size.sum())]
        totals = np.diff(
            np.vstack([np.zeros(2, int), events.cumsum(axis=0)])[
                np.r_[0, size.cumsum()]
            ],
            axis=0,
        )
        out[side] += totals[:, 0]
        out[1 - side] += totals[:, 1]
    return out


def main():
    schedule = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False)
    manifest = []
    checks = []
    for league, read, base in [
        ("nba", nba, "hoopR-data/main/nba/pbp"),
        ("fbs", cfb, "cfbfastR-data/main/pbp"),
    ]:
        s = schedule[schedule.league.eq(league) & schedule.eligible_scoring]
        rows = []
        for year in range(2015, 2023) if league == "nba" else YEARS:
            url = URL + base + f"/parquet/play_by_play_{year}.parquet"
            item = {"league": league, "season": year, "url": url}
            try:
                b = fetch(url)
                item["sha256"] = hashlib.sha256(b).hexdigest()
                d = read(b)
                v = reconcile(d, s)
                item.update(
                    source_games=d.game_id.nunique(),
                    retained=v.game_id.nunique(),
                    units=len(v),
                )
                rows.append(v.assign(season=year))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                item["error"] = str(exc)[:200]
            print(league, year, item.get("retained"), item.get("error"), flush=True)
            manifest.append(item)
        if not rows:
            continue
        t = pd.concat(rows)
        save("units_" + league, t, True)
        train = t[t.date < "2021"]
        held = t[t.date >= "2021"]
        if not len(train) or not len(held):
            continue
        sim = simulate(train, 10000, 771).sum(axis=0)
        truth = held.groupby("game_id")[["points", "defense"]].sum().sum(axis=1)
        checks.append(
            {
                "league": league,
                "prior": len(train),
                "prior_games": train.game_id.nunique(),
                "held_games": len(truth),
                "observed": truth.mean(),
                "simulated": sim.mean(),
                "observed_sd": truth.std(),
                "simulated_sd": sim.std(),
            }
        )
    save("plays_sources", pd.DataFrame(manifest))
    save("unit_checks", pd.DataFrame(checks))
    print(checks)


if __name__ == "__main__":
    main()
