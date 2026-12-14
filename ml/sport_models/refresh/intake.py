"""Prepend earlier scores only at an explicit competition and calendar boundary."""

import re
from datetime import date

import numpy as np
import pandas as pd

from ml.pair_lab.extension import DATA, OLD

TABLE = OLD / "tables"
ALIASES = {
    "Soccer/Premier League": {
        **{
            name: name + " FC"
            for name in (
                "Liverpool",
                "Tottenham Hotspur",
                "Wolverhampton Wanderers",
                "Brighton & Hove Albion",
                "Aston Villa",
                "Manchester United",
                "Nottingham Forest",
                "Leeds United",
                "West Ham United",
                "Brentford",
                "Burnley",
                "Arsenal",
                "Manchester City",
                "Crystal Palace",
                "Everton",
                "Fulham",
                "Newcastle United",
            )
        },
        "Bournemouth": "AFC Bournemouth",
        "Sunderland": "Sunderland AFC",
    },
    "Basketball/NBL": {
        "S.E. Melbourne Phoenix": "South East Melbourne Phoenix",
        "S.E Melbourne Phoenix": "South East Melbourne Phoenix",
    },
    "American Football/NCAA FBS": {"Alabama": "Alabama Crimson Tide"},
}


def normalize(d):
    out = d.copy()
    for group, names in ALIASES.items():
        mask = out.group.eq(group)
        if not mask.any():
            continue
        for k in ["a", "b"]:
            out.loc[mask, k] = out.loc[mask, k].replace(names)
        if (
            out.loc[mask].duplicated(["day", "a", "b"]).any()
            or out.loc[mask, "a"].eq(out.loc[mask, "b"]).any()
        ):
            raise ValueError("Ambiguous alias")
    return out


NRL = dict(
    zip(
        [
            "Brisbane",
            "Parramatta",
            "Newcastle",
            "Gold Coast",
            "North Qld",
            "Penrith",
            "Cronulla",
            "St Geo Illa",
            "Canterbury",
            "Manly",
            "South Sydney",
            "Canberra",
            "Wests Tigers",
            "Warriors",
            "Melbourne",
            "Sydney",
        ],
        [
            "Brisbane Broncos",
            "Parramatta Eels",
            "Newcastle Knights",
            "Gold Coast Titans",
            "North Queensland Cowboys",
            "Penrith Panthers",
            "Cronulla Sutherland Sharks",
            "St George Illawarra Dragons",
            "Canterbury Bankstown Bulldogs",
            "Manly Warringah Sea Eagles",
            "South Sydney Rabbitohs",
            "Canberra Raiders",
            "Wests Tigers",
            "Warriors",
            "Melbourne Storm",
            "Sydney Roosters",
        ],
        strict=True,
    )
)
INPUTS = {
    "ice_hockey": [DATA / "followup/outcomes.csv.gz"],
    "baseball": [DATA / "depth/linked_final.csv.gz", DATA / "depth/mlb.csv.gz"],
    "basketball": [
        TABLE / "NBA_TEAM_BOXES.csv.gz",
        TABLE / "NBA_PLAYER_TEAM_RECONCILIATION.csv",
    ],
    "rugby_league": [TABLE / "NRL_2015_2020_RESULTS_AND_REFEREES.csv"],
    "afl": [TABLE / "AFL_2015_2020_SEASON_SCORES.csv"],
    "soccer": [DATA / "openfootball.csv.gz"],
    "tennis": [TABLE / "TENNIS_EVENT_RESULTS.csv"],
    "american_football": [DATA / "espn_schedules.csv.gz"],
}


def sets(text, best):
    # Conventional completed sets only. Exclude retirements and match tiebreaks.
    if best not in (3, 5) or not isinstance(text, str):
        return
    pairs = []
    for token in text.split():
        m = re.fullmatch(r"([0-7])-([0-7])(?:\(\d+\))?", token)
        if not m:
            return
        a, b = map(int, m.groups())
        if not (
            (max(a, b) == 6 and min(a, b) <= 4)
            or (max(a, b) == 7 and min(a, b) in (5, 6))
        ):
            return
        pairs.append((a, b))
    target = best // 2 + 1
    if (
        not pairs
        or pairs[-1][0] < pairs[-1][1]
        or sum(a > b for a, b in pairs) != target
        or len(pairs) - target >= target
    ):
        return
    return (
        sum(a for a, b in pairs),
        sum(b for a, b in pairs),
        target,
        len(pairs) - target,
        int(len(pairs) == best),
        int(any(min(a, b) == 6 for a, b in pairs)),
    )


def historical(s, d):
    files = INPUTS[s]
    x = pd.read_csv(files[0], low_memory=False)
    if s == "ice_hockey":
        g = "Ice Hockey/NHL"
        x["date"] = pd.to_datetime(x.day.astype(str)).dt.strftime("%Y-%m-%d")
        x = x.rename(
            columns={"home": "a", "away": "b", "final_home": "pf", "final_away": "pa"}
        )
        check = d[d.group.eq(g)].merge(
            x.assign(game_id=x.game_id.astype(str)),
            on=["game_id", "date", "a", "b", "pf", "pa"],
        )
        if len(check) != 1445:
            raise ValueError("NHL overlap changed")
        x["neutral"] = x.date.between("2020-08-01", "2020-09-30")
    elif s == "baseball":
        g = "Baseball/MLB"
        x = x[
            x.phase.isin(["R", "D", "W", "L", "F"])
            & x["part"].eq(0)
            & x.H.ne(x.V)
            & x.first_five_check
        ]
        y = pd.read_csv(files[1], low_memory=False)
        x = x.merge(
            y[["game", "day", "home", "away", "hruns", "vruns"]],
            on=["game", "day"],
            validate="1:1",
        )
        if not (x.H.eq(x.hruns) & x.V.eq(x.vruns)).all():
            raise ValueError("MLB disagreement")
        x = x.rename(
            columns={
                "game": "game_id",
                "day": "date",
                "home": "a",
                "away": "b",
                "H": "pf",
                "V": "pa",
            }
        )
        for k, col in [("a", x.pf), ("b", x.pa)]:
            x[k + "_shutout"] = col.eq(0).astype(float)
            x[k + "_six_plus_runs"] = col.ge(6).astype(float)
            x[k + "_close_game"] = (x.pf - x.pa).abs().eq(1).astype(float)
        x["neutral"] = x.date.str.startswith("2020") & x.phase.isin(["D", "L", "W"])
    elif s == "basketball":
        g = "Basketball/NBA"
        r = pd.read_csv(files[1])
        x = x.merge(
            r[r.score_check.eq("PLAYER_TOTAL_EQUALS_TEAM_POINTS")][
                ["game_id", "TEAM_ID", "PTS", "date"]
            ],
            on=["game_id", "TEAM_ID", "PTS", "date"],
            validate="1:1",
        )
        x = x[["game_id", "date", "MATCHUP", "TEAM_ABBREVIATION", "PTS"]].copy()
        a = x[x.MATCHUP.str.contains(" vs. ", regex=False)]
        b = x[x.MATCHUP.str.contains(" @ ", regex=False)]
        x = a.merge(b, on=["game_id", "date"], suffixes=("_a", "_b"), validate="1:1")
        x = x.rename(
            columns={
                "TEAM_ABBREVIATION_a": "a",
                "TEAM_ABBREVIATION_b": "b",
                "PTS_a": "pf",
                "PTS_b": "pa",
            }
        )
        x["neutral"] = x.date.between("2020-07-30", "2020-10-11")
    elif s == "soccer":
        g = "Soccer/Premier League"
        x = x[
            x.league.eq("en.1")
            & x.HTHG.between(0, x.score_a)
            & x.HTAG.between(0, x.score_b)
        ].copy()
        teams = set(d.loc[d.group.eq(g), "a"])
        for c in ["a", "b"]:
            x[c] = x[c].map(lambda t: t + " FC" if t + " FC" in teams else t)
        x = x.rename(
            columns={
                "score_a": "pf",
                "score_b": "pa",
                "HTHG": "a_first_half",
                "HTAG": "b_first_half",
            }
        )
    elif s == "american_football":
        g = "American Football/NCAA FBS"
        x = x[x.league.eq("fbs") & x.eligible_scoring & x.neutral_site.notna()].copy()
        # Only keep aliases corroborated by multiple exact 2021 scores and one unique school.
        t = d[d.group.eq(g) & d.date.str.startswith("2021")]
        links = {}
        for key in ["a", "b"]:
            z = x.merge(t, on=["date"], suffixes=("_raw", ""))
            z = z[z.score_a.eq(z.pf) & z.score_b.eq(z.pa)]
            for left, right in zip(z[key + "_raw"], z[key]):
                if right == left or right.startswith(left + " "):
                    links.setdefault(left, []).append(right)
        aliases = {
            k: v[0] for k, v in links.items() if len(v) >= 2 and len(set(v)) == 1
        }
        for k in ["a", "b"]:
            x[k] = x[k].map(aliases)
        x = x.dropna(subset=["a", "b"]).rename(
            columns={"score_a": "pf", "score_b": "pa", "neutral_site": "neutral"}
        )
    elif s == "tennis":
        groups = {
            "ATP main draw": "Tennis/ATP Tour",
            "WTA main draw": "Tennis/WTA Tour",
            "ATP Challenger": "Tennis/ATP Challenger Tour",
        }
        x = x[
            x.series.isin(groups) & x.tourney_date.lt(20210101) & x.surface.notna()
        ].copy()
        x["date"] = pd.to_datetime(x.tourney_date, format="%Y%m%d").dt.strftime(
            "%Y-%m-%d"
        )
        x["game_id"] = x.series + "/" + x.tourney_id + "/" + x.match_num.astype(str)
        x["competition"] = x.series.map(groups)
        x["group"] = (
            x.competition + "|" + x.best_of.astype(int).astype(str) + "|" + x.surface
        )
        x = x[x.group.isin(d.group)].copy()
        x = x.rename(columns={"winner_name": "a", "loser_name": "b"})
        values = [sets(t, b) for t, b in zip(x.score, x.best_of)]
        x[["pf", "pa", "a_sets", "b_sets", "a_decider", "a_tiebreak"]] = [
            v or [np.nan] * 6 for v in values
        ]
        x["b_decider"] = x.a_decider
        x["b_tiebreak"] = x.a_tiebreak
        x["neutral"] = True
        x = x.dropna(subset=["pf", "pa", "a", "b"]).copy()
        # Never use the source's winner-first orientation as an input signal.
        flip = x.a > x.b
        for k, h in [("pf", "pa"), ("a", "b"), ("a_sets", "b_sets")]:
            x.loc[flip, [k, h]] = x.loc[flip, [h, k]].to_numpy(copy=True)
        x["y"] = x.a_sets.gt(x.b_sets).astype(float)
        return x
    else:
        g = "Australian Football/AFL" if s == "afl" else "Rugby League/NRL"
        x = x.rename(
            columns={
                "home": "a",
                "away": "b",
                "home_score": "pf",
                "away_score": "pa",
                "home_points": "pf",
                "away_points": "pa",
            }
        )
        if s == "rugby_league":
            for k in ["a", "b"]:
                x[k] = x[k].map(NRL)
    x["competition"] = x["group"] = g
    if "neutral" not in x:
        x["neutral"] = False
    x["y"] = 0.5 + 0.5 * np.sign(x.pf - x.pa)
    return x


def expand(s, d):
    if s not in INPUTS:
        return d
    x = historical(s, d)
    x = x[x.date.lt(x.group.map(d.groupby("group").date.min()))].copy()
    x = x.dropna(subset=["a", "b", "pf", "pa", "game_id"])
    x["day"] = pd.to_datetime(x.date).map(date.toordinal)
    x["known"] = x.day + (21 if s == "tennis" else 1)
    x["game_id"] = "prior/" + x.game_id.astype(str)
    x["u"] = x.a_first_half + x.b_first_half if s == "soccer" else x.pf - x.pa
    x["v"] = x.pf + x.pa
    x = x.drop_duplicates(["group", "day", "a", "b"], keep=False).drop_duplicates(
        ["competition", "game_id"], keep=False
    )
    if x.empty or x.a.eq(x.b).any() or x[["pf", "pa"]].min().min() < 0:
        raise ValueError("Invalid archive " + s)
    z = (
        pd.concat([x.reindex(columns=d.columns), d], ignore_index=True)
        .sort_values(["day", "competition", "game_id"])
        .reset_index(drop=True)
    )
    if z.duplicated(["competition", "game_id"]).any():
        raise ValueError("overlap")
    return z
