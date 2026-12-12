"""Build paired score labels and postgame measurements for lagging. No live inputs here."""

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ml.form_model import games

ROOT = games.ROOT
PRIVATE = Path.home() / "sports_private_data"
BULK = games.DATA
DERIVED = BULK / "derived/v30.1"
BRAZIL = ROOT / "research/bulk_stats/soccer_r2/data"
CUTOFF = date(2026, 12, 12)
# Each lane has a separate fit, feature set, score archive and endpoint.
BOX = {
    "basketball": ("BASKETBALL", ["poss_est", "off_rating", "def_rating", "efg_pct", "tov_pct", "orb_pct"]),
    "american_football": (
        "FOOTBALL",
        ["yards_per_play", "yards_per_rush", "yards_per_pass_att", "sack_rate_taken", "turnover_margin"],
    ),
    "ice_hockey": ("HOCKEY", ["corsi_for_pct", "xg_for_pct", "shooting_pct", "save_pct", "special_teams_net"]),
    "rugby_league": ("", ["tries", "goals", "field_goals", "sin_bins"]),
    "rugby_union": ("", ["tries", "conversions", "penalty_goals", "drop_goals"]),
    "afl": ("AFL", ["scoring_shots", "accuracy", "inside_50_share", "clearance_differential"]),
}
SPORTS = (*BOX, "baseball", "soccer", "tennis", "cricket", "corners")
KEYS = {
    "cricket": ("runs_6", "runs_20"),
    "soccer": ("first_half", "goals"),
    "corners": ("corners", "goals"),
    "tennis": ("games_margin", "games_total"),
}
ENDPOINTS = {
    "basketball": "full game including overtime",
    "ice_hockey": "final including OT and shootout goal",
    "rugby_league": "recorded final including extra time",
    "rugby_union": "80 minutes, known extra-time games excluded",
    "american_football": "final including overtime",
    "baseball": "final including extras",
    "afl": "recorded final points",
    "tennis": "completed match games, no retirements",
    "soccer": "first half including stoppage and regulation goals",
    "cricket": "first batting team, normal T20 first innings, six and twenty overs or all out",
    "corners": "Brazil Serie A full game corners and goals, historical only",
}


def source_files(s):
    if s == "afl":
        return [PRIVATE / f"afl/derived/AFL_TEAM_GAME{suffix}.csv" for suffix in ("_FEATURES", "")]
    if s == "corners":
        return [BRAZIL / f"brasileirao_{name}.csv" for name in ("games", "team_game_stats")]
    if s == "cricket":
        return [BULK / "cricket/v30.1/INNINGS.csv"]
    if s == "soccer":
        return [BULK / "soccer/v30.1/MATCHES.csv"]
    paths = games.sources(s)
    if s in {"rugby_league", "rugby_union", "ice_hockey", "baseball"}:
        paths.append(BULK / f"{s}/v30.1/GAMES.csv")
    if s in BOX:
        name = BOX[s][0]
        paths.append(DERIVED / f"{name}_TEAM_GAME.csv" if name else BULK / f"{s}/v30.1/TEAM_GAME_STATS.csv")
    return paths


def csv(path):
    return pd.read_csv(path, low_memory=False, dtype={"game_id": str})


def join_box(d, s):
    fields = BOX[s][1]
    stats = csv(source_files(s)[-1])
    if "scoring_reconciles" in stats:
        stats = stats.loc[stats.scoring_reconciles.eq("Y")]
    keys = ["competition", "game_id", "team"]
    stats = stats.drop_duplicates(keys, keep=False)[keys + fields]
    for side in ("a", "b"):
        lookup = stats.rename(columns={"team": side, **{f: side + "_" + f for f in fields}})
        d = d.merge(lookup, how="left", on=["competition", "game_id", side], validate="many_to_one")
    return d


def team_games(s, cutoff):
    if s == "afl":
        d = csv(source_files(s)[0])
        d = d.loc[d.is_home.eq(1)].copy()
        d["a"], d["b"] = d.team, d.opponent
    else:
        d, _ = games.load(s, cutoff)
        d["game_id"] = d.game_id.astype(str)
    fields = []
    if s in {"rugby_league", "rugby_union", "ice_hockey", "baseball"}:
        raw = csv(source_files(s)[1])
        if s == "rugby_league":
            raw = raw.loc[raw.status.eq("Completed")]
        if s == "rugby_union":
            raw = raw.loc[
                raw.status.eq("played") & raw.extra_time.ne("Y").fillna(True) & raw.date_precision.isna()
            ]
        if s == "ice_hockey":
            raw = raw.loc[
                raw.decided_in.isin(["REG", "OT", "SO"])
                & raw.home_score.ne(raw.away_score)
                & (
                    raw.decided_in.eq("REG")
                    | (raw.home_reg.eq(raw.away_reg) & (raw.home_score - raw.away_score).abs().eq(1))
                )
            ]
        if s == "baseball":
            raw = raw.loc[raw.score_conflict.eq(0)]
        raw = raw.rename(columns={"home_team": "a", "away_team": "b"})
        keys = ["game_id", "competition", "date", "a", "b"]
        d = d.merge(raw[keys + ["home_score", "away_score"]], on=keys, validate="one_to_one")
        if s == "ice_hockey":
            fields.append("regulation_goals")
            d["a_regulation_goals"], d["b_regulation_goals"] = d.result_for, d.result_against
        d["result_for"], d["result_against"] = d.home_score, d.away_score
    if s in BOX:
        d = join_box(d, s)
        fields += BOX[s][1]
    d["u"], d["v"] = d.result_for - d.result_against, d.result_for + d.result_against
    if s == "baseball":
        for side, runs in [("a", d.result_for), ("b", d.result_against)]:
            d[side + "_shutout"] = runs.eq(0).astype(float)
            d[side + "_six_plus_runs"] = runs.ge(6).astype(float)
            d[side + "_close_game"] = d.u.abs().eq(1).astype(float)
        fields = ["shutout", "six_plus_runs", "close_game"]
    return d, fields


def special(s, cutoff):
    paths = source_files(s)
    if s == "tennis":
        d, _ = games.load(s, cutoff)
        d = d.loc[
            d.best_of.isin([3, 5])
            & d.sets_w.eq((d.best_of + 1) // 2)
            & (d.games_w + d.games_l).ge(12)
            & d.surface.ne("")
        ].copy()
        d["u"], d["v"] = d.margin, d.games_w + d.games_l
        d["group"] = d.competition + "|" + d.best_of.astype(str) + "|" + d.surface
        d["a_sets"] = np.where(d.y.eq(1), d.sets_w, d.sets_l)
        d["b_sets"] = d.sets_w + d.sets_l - d.a_sets
        for k in ["a", "b"]:
            d[k + "_decider"] = (d.sets_w + d.sets_l).eq(d.best_of).astype(float)
            d[k + "_tiebreak"] = d.score.str.contains(r"[76]-[67]\(", na=False).astype(float)
        return d, ["sets", "decider", "tiebreak"]
    d = csv(paths[0])
    if s == "cricket":
        d = d.loc[
            d.format.eq("T20")
            & d.innings.eq(1)
            & d.super_over.eq("N")
            & d.balls_per_over.eq(6)
            & d.p1_label.eq("overs 1-6")
            & (d.legal_balls.eq(120) | (d.all_out.eq("Y") & d.legal_balls.lt(120)))
            & d.p1_runs.le(d.runs)
        ].copy()
        d["a"], d["b"], d["date"], d["game_id"] = d.batting_team, d.bowling_team, d.start_date, d.match_id
        d["u"], d["v"] = d.p1_runs, d.runs
        for k in ("a", "b"):
            d[k + "_early_wickets"] = d.p1_wickets
            d[k + "_boundary_runs"] = 4 * d.fours + 6 * d.sixes
            d[k + "_dots"] = d.dots
        return d, ["early_wickets", "boundary_runs", "dots"]
    if s == "soccer":
        d = d.loc[d.status.eq("PLAYED") & d.ht_home.le(d.ft_home) & d.ht_away.le(d.ft_away)].copy()
        d["a"], d["b"], d["game_id"] = d.home, d.away, d.match_id
        d["u"], d["v"] = d.ht_home + d.ht_away, d.ft_home + d.ft_away
        d["a_first_half"], d["b_first_half"] = d.ht_home, d.ht_away
        return d, ["first_half"]
    stats = csv(paths[1])
    stats = stats.loc[stats.stats_present.eq(1)].drop_duplicates(["source_game_id", "team"], keep=False)
    for side in ("home", "away"):
        other = stats[["source_game_id", "team", "corners", "shots", "shots_on_target"]].rename(
            columns={
                "team": side + "_team",
                **{f: side + "_" + f for f in ["corners", "shots", "shots_on_target"]},
            }
        )
        d = d.merge(other, on=["source_game_id", side + "_team"], validate="one_to_one")
    d["competition"] = "Soccer/Brasileirao Serie A"
    d["a"], d["b"], d["game_id"] = d.home_team, d.away_team, d.source_game_id
    d["u"], d["v"] = d.home_corners + d.away_corners, d.home_ft + d.away_ft
    for key, side in [("a", "home"), ("b", "away")]:
        for f in ["shots", "shots_on_target", "corners"]:
            d[key + "_" + f] = d[side + "_" + f]
    return d, ["shots", "shots_on_target", "corners"]


def load(s, cutoff=CUTOFF):
    d, fields = special(s, cutoff) if s in KEYS else team_games(s, cutoff)
    d = d.dropna(subset=["u", "v", "a", "b", "date", "competition", "game_id"]).copy()
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + (21 if s == "tennis" else 1)
    d["game_id"] = d.game_id.astype(str)
    d = d.loc[d.known.le(cutoff.toordinal()) & d.a.ne(d.b)].copy()
    if s != "baseball":
        d = d.drop_duplicates(["competition", "day", "a", "b"], keep=False)
    if d.duplicated(["competition", "game_id"]).any() or (d.v < 0).any():
        raise ValueError(f"Invalid game identities or scores in {s}")
    if "group" not in d:
        d["group"] = d.competition
    if "neutral" not in d:
        d["neutral"] = s in ("tennis", "cricket")
    if s == "cricket":
        d["pf"], d["pa"] = d.v, d.u
    elif s in ("soccer", "corners"):
        d["pf"], d["pa"] = (d.ft_home, d.ft_away) if s == "soccer" else (d.home_ft, d.away_ft)
    else:
        d["pf"], d["pa"] = (d.v + d.u) / 2, (d.v - d.u) / 2
    if s == "cricket":
        d["y"] = 0.5
    elif s != "tennis":
        d["y"] = np.sign(d.pf - d.pa) * 0.5 + 0.5
    columns = [
        "competition",
        "group",
        "date",
        "day",
        "known",
        "a",
        "b",
        "game_id",
        "neutral",
        "u",
        "v",
        "pf",
        "pa",
        "y",
    ]
    extras = [k + "_" + f for k in ("a", "b") for f in fields]
    d[extras] = d[extras].apply(pd.to_numeric, errors="coerce")
    return d[columns + extras].sort_values(["day", "competition", "game_id"]).reset_index(drop=True), fields
