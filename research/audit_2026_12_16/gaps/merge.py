"""Merge only compatible finals and use lagged team and player measurements."""

import json
from datetime import date

import numpy as np
import pandas as pd

from ml.sport_models.refresh.intake import expand, normalize

from .prepare import CUT, OUT, START, D

PREFIX = {
    "sevens": "Rugby Union/In Extenso SuperSevens",
    "baseball": "Baseball/",
    "basketball": "Basketball/",
    "american_football": "American Football/",
    "ice_hockey": "Ice Hockey/",
    "soccer_ft": "Soccer/",
}


def inputs(s):
    sport = "rugby_union" if s == "sevens" else "soccer" if s == "soccer_ft" else s
    d = pd.read_parquet(OUT / (sport + ".parquet"))
    fields = json.loads((OUT / (sport + ".json")).read_text())
    d = expand(sport, d)
    d = d.loc[d.date.ge(START)].copy()
    d["origin"] = "archive"
    if s in ("soccer_ft", "sevens"):
        d = d.iloc[:0]
        fields = []

    def add(z, origin, prior=False):
        nonlocal d
        z = z.copy()
        if not len(z):
            return
        z = z.dropna(
            subset=["competition", "date", "home", "away", "home_score", "away_score"]
        )
        z = z.loc[z.date.between(START, "2026-12-14") & z.home.ne(z.away)].copy()
        if prior:
            z = z[
                z.date.lt(
                    z.competition.map(d.groupby("competition").date.min()).fillna(
                        "9999"
                    )
                )
            ].copy()
        z["a"], z["b"] = z.home, z.away
        z["pf"], z["pa"] = z.home_score.astype(float), z.away_score.astype(float)
        if s in ("basketball", "ice_hockey", "baseball"):
            z = z.loc[z.pf.ne(z.pa)].copy()
        if s == "baseball":
            for side, col in [("a", z.pf), ("b", z.pa)]:
                z[side + "_shutout"] = col.eq(0).astype(float)
                z[side + "_six_plus_runs"] = col.ge(6).astype(float)
                z[side + "_close_game"] = (z.pf - z.pa).abs().eq(1).astype(float)
        z["u"] = z.pf - z.pa
        if s == "soccer":
            z = z.loc[z.ht_home.between(0, z.pf) & z.ht_away.between(0, z.pa)].copy()
            z["a_first_half"], z["b_first_half"] = z.ht_home, z.ht_away
            z["u"] = z.ht_home + z.ht_away
        if s == "corners":
            z = z.loc[z.corners_home.ge(0) & z.corners_away.ge(0)].copy()
            z["a_corners"], z["b_corners"] = z.corners_home, z.corners_away
            z["u"] = z.corners_home + z.corners_away
        z["v"] = z.pf + z.pa
        z["y"] = 0.5 + np.sign(z.pf - z.pa) * 0.5
        z["group"] = z.competition
        z["day"] = pd.to_datetime(z.date).map(date.toordinal)
        z["known"] = z.day + 1
        z["neutral"] = z.get("neutral", False)
        z["neutral"] = (
            z.neutral.astype(str).str.lower().isin(["true", "1", "1.0", "yes"])
        )
        z["origin"] = origin
        z["game_id"] = (
            origin + "/" + (z.game_id if "game_id" in z else z.index).astype(str)
        )
        z = (
            z.drop_duplicates(["competition", "day", "a", "b"], keep=False)
            if s != "baseball"
            else z
        )
        d = pd.concat([d, z.reindex(columns=d.columns)], ignore_index=True)

    if s in ("baseball", "american_football"):
        league = "MLB" if s == "baseball" else "NFL"
        raw = pd.read_csv(D / f"early/{league}_GAMES.csv", low_memory=False)
        if league == "MLB":
            raw = raw[
                raw.forfeit.isna()
                & raw.suspend.isna()
                & raw.gametype.isin(
                    ["regular", "division", "lcs", "wildcard", "worldseries"]
                )
            ]
        add(
            raw.rename(
                columns={
                    "team_a": "home",
                    "team_b": "away",
                    "score_a": "home_score",
                    "score_b": "away_score",
                }
            ).assign(competition=PREFIX[s] + league),
            "early",
            True,
        )
    if s == "basketball":
        t = D / "tables"
        b = pd.read_csv(t / "basketball/GAMES.csv", low_memory=False).rename(
            columns={
                "home_team": "home",
                "away_team": "away",
                "home_pts": "home_score",
                "away_pts": "away_score",
            }
        )
        box = pd.read_csv(t / "derived/BASKETBALL_TEAM_GAME.csv")
        p = pd.read_csv(t / "derived/BASKETBALL_PLAYER_GAME.csv")
        keys = ["game_id", "team", "date"]
        agg = (
            p.groupby(keys)
            .agg(
                player_sum=("pts", "sum"),
                leader=("pts", "max"),
                starters=("starter", "sum"),
            )
            .reset_index()
        )
        box = box.merge(agg, on=keys, how="left", validate="1:1")
        box["leader_share"] = (box.leader / box.pts).where(
            box.pts.eq(box.player_sum) & box.pts.gt(0)
        )
        for side, name in [("a", "home"), ("b", "away")]:
            cols = fields + ["leader_share"]
            b = b.merge(
                box[keys + cols + ["pts"]].rename(
                    columns={
                        "team": name,
                        "pts": name + "_score",
                        **{k: side + "_" + k for k in cols},
                    }
                ),
                on=["game_id", "date", name, name + "_score"],
                how="left",
                validate="1:1",
            )
            d[side + "_leader_share"] = np.nan
        fields.append("leader_share")
        add(b, "schedule", True)
    if s in ("soccer", "soccer_ft"):
        for path, tag in [
            ("early/MATCHES.csv", "early"),
            ("tables/soccer/MATCHES.csv", "J1"),
            ("league_supplements/SOCCER_MATCHES.csv", "league"),
        ]:
            if tag == "league" and s == "soccer":
                continue
            z = pd.read_csv(D / path, low_memory=False)
            if "status" in z:
                z = z.loc[
                    z.status.eq("PLAYED")
                    & z.went_extra_time.fillna("N").isin(["N", "False", False])
                ]
            if tag == "early" and s == "soccer_ft":
                continue
            add(
                z.rename(
                    columns={
                        "match_id": "game_id",
                        "ft_home": "home_score",
                        "ft_away": "away_score",
                    }
                ),
                tag,
                True,
            )
    if s == "corners":
        j = pd.read_csv(D / "tables/soccer/MATCHES.csv", low_memory=False)
        add(
            j.loc[j.status.eq("PLAYED")].rename(
                columns={
                    "match_id": "game_id",
                    "ft_home": "home_score",
                    "ft_away": "away_score",
                }
            ),
            "J1",
        )
    if s in PREFIX:
        for folder in ("soccer", "basketball", "other", "extra", "football3", "hoops2"):
            file = D / f"gaps/{folder}/matches.csv"
            if file.exists():
                z = pd.read_csv(file, low_memory=False)
                if folder == "football3":
                    z = z[z.competition.str.contains("Sikkim")].copy()
                if folder == "other":
                    keys = pd.read_csv(file.with_name("event_keys.csv"), dtype=str)
                    assert keys.competition.equals(z.competition)
                    z["game_id"] = keys.original_id
                z = z[z.competition.str.startswith(PREFIX[s])].copy()
                if set(z.competition) & set(d.competition):
                    raise ValueError("overlapping competition")
                if folder == "other":
                    z["neutral"] = z.competition.str.contains("MEAC|Goodall|Sevens")
                if folder in ("soccer", "extra", "football3"):
                    z["neutral"] = z.competition.str.contains(
                        "Cup|Pokalen|Coppa|Champions|Europa|Series"
                    )
                if not z.empty and folder != "hoops2":
                    z = attach_players(s, z, d, fields)
                add(z, "gap")
    d = normalize(
        d.sort_values(["day", "competition", "game_id"]).reset_index(drop=True)
    )
    assert d.known.gt(d.day).all() and d.known.max() <= CUT.toordinal()
    assert d.date.min() >= START and not d.duplicated(["competition", "game_id"]).any()
    assert not d[["pf", "pa", "a", "b", "day", "u", "v"]].isna().any().any()
    assert (d.pf.ge(0) & d.pa.ge(0) & d.a.ne(d.b)).all()
    return d, fields


def attach_players(s, z, d, fields):
    if s == "basketball":
        p = pd.read_csv(OUT.parent / "basketball/player_game_leaders.csv")
        cols = ["competition", "date", "team", "team_points"]
        leaders = (
            p.groupby(cols)
            .agg(
                n=("game_id", "nunique"),
                leader_share=("reported_scoring_leader_share", "max"),
            )
            .reset_index()
        )
        for side, name in [("a", "home"), ("b", "away")]:
            z = z.merge(
                leaders.loc[leaders.n.eq(1)]
                .drop(columns="n")
                .rename(
                    columns={
                        "team": name,
                        "team_points": name + "_score",
                        "leader_share": side + "_leader_share",
                    }
                ),
                how="left",
                on=["competition", "date", name, name + "_score"],
                validate="m:1",
            )
    if s == "baseball":
        p = pd.read_csv(OUT.parent / "PCL_PLAYER_SEASON.csv", low_memory=False)
        p = p.loc[p.team.notna() & p.opportunities.gt(0)]
        t = p.groupby(["season", "team", "discipline"])[
            ["strikeOuts", "baseOnBalls", "opportunities"]
        ].sum()
        k = ((t.strikeOuts - t.baseOnBalls) / t.opportunities).unstack().reset_index()
        k["season"] += 1
        z["season"] = z.date.str[:4].astype(int)
        for stat in ("hitting", "pitching"):
            col = "previous_k_minus_bb_" + stat
            fields.append(col)
            for side, name in [("a", "home"), ("b", "away")]:
                d[side + "_" + col] = np.nan
                z = z.merge(
                    k[["season", "team", stat]].rename(
                        columns={"team": name, stat: side + "_" + col}
                    ),
                    on=["season", name],
                    how="left",
                    validate="m:1",
                )
    return z
