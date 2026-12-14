"""Australian rules derived statistics from the private AFL tables. Offline; output stays beside the private data.

    python -m ml.bulk.derived_afl      # writes ~/sports_private_data/afl/derived/

``AFL_TEAM_GAME_FEATURES``: the same earlier-dates-only features as ``ml.bulk.derived`` (close game = 12 points or fewer,
margin cap 60, Pythagorean exponent 3.87: both assumptions, not fitted). ``AFL_TEAM_GAME`` describes the game on its row
(lag it before use); ``expected_score`` uses the competition's goal accuracy on **earlier** dates of that season.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.bulk import derived as D

BASE = (Path.home() / "sports_private_data/afl")
CFG = dict(cap=60, close=12, k=3.87)


def matches() -> pd.DataFrame:
    """Every match once: the statistics sources first, Wikipedia only for competition-seasons they do not hold."""
    t = BASE / "tables"
    main = pd.concat([D.read(t / "AFL_MATCHES.csv"), D.read(t / "WAFL_MATCHES.csv")], ignore_index=True)
    wiki = D.read(t / "WIKI_MATCHES.csv")
    held = set(zip(main["competition"], main["season"]))
    wiki = wiki[[(c, s) not in held for c, s in zip(wiki["competition"], wiki["season"])]]
    both = pd.concat([main, wiki], ignore_index=True).drop_duplicates("game_id")
    return both[both["home_team"] != both["away_team"]]          # a side "playing itself" is a source error


def games(m: pd.DataFrame) -> pd.DataFrame:
    g = pd.DataFrame(dict(competition=m["competition"], season=m["season"], game_id=m["game_id"], home=m["home_team"],
                          away=m["away_team"], date=pd.to_datetime(m["date"].str[:10], errors="coerce").dt.date,
                          hs=D.num(m["home_points"]), as_=D.num(m["away_points"])))
    g["final_home"], g["final_away"], g["neutral"] = g["hs"], g["as_"], False
    g = g.dropna(subset=["date", "hs", "as_"])
    return g[(g["home"] != "") & (g["away"] != "")]


def team_game(m: pd.DataFrame) -> pd.DataFrame:
    """Scoring shots, accuracy, expected score and territory/midfield ratios for every side with goals and behinds."""
    sides = []
    for side, other in (("home", "away"), ("away", "home")):
        sides.append(pd.DataFrame(dict(competition=m["competition"], season=m["season"], date=m["date"], game_id=m["game_id"],
                                       team=m[f"{side}_team"], opponent=m[f"{other}_team"], points=D.num(m[f"{side}_points"]),
                                       goals=D.num(m[f"{side}_goals"]), behinds=D.num(m[f"{side}_behinds"]))))
    t = pd.concat(sides, ignore_index=True).dropna(subset=["points", "goals", "behinds"])
    t["scoring_shots"] = t["goals"] + t["behinds"]
    t["accuracy"] = D.div(t["goals"], t["scoring_shots"])
    t["date_d"] = pd.to_datetime(t["date"].str[:10], errors="coerce")
    day = t.dropna(subset=["date_d"]).groupby(["competition", "season", "date_d"])[["goals", "scoring_shots"]].sum().sort_index()
    prior = day.groupby(level=[0, 1]).cumsum() - day
    rate = D.div(prior["goals"], prior["scoring_shots"]).rename("league_accuracy_prior").reset_index()
    t = t.merge(rate, on=["competition", "season", "date_d"], how="left")
    t["expected_score"] = t["scoring_shots"] * (1 + 5 * t["league_accuracy_prior"])
    t["score_minus_expected"] = t["points"] - t["expected_score"]
    stats = pd.concat([D.read(BASE / "tables" / f"{name}_TEAM_STATS.csv") for name in ("AFL", "WAFL")], ignore_index=True)
    for c in ("inside_50s", "clearances", "hitouts", "contested_possessions"):
        stats[c] = D.num(stats[c])
    cols = ["game_id", "team", "inside_50s", "clearances", "hitouts", "contested_possessions"]
    stats = stats[cols].drop_duplicates(["game_id", "team"])
    t = t.merge(stats, on=["game_id", "team"], how="left")
    t = t.merge(stats.rename(columns={"team": "opponent", **{c: "opp_" + c for c in cols[2:]}}), on=["game_id", "opponent"], how="left")
    t["inside_50_share"] = D.div(t["inside_50s"], t["inside_50s"] + t["opp_inside_50s"])
    t["scoring_shots_per_inside_50"] = D.div(t["scoring_shots"], t["inside_50s"])
    t["points_per_inside_50"] = D.div(t["points"], t["inside_50s"])
    t["clearances_per_hitout"] = D.div(t["clearances"], t["hitouts"])
    t["clearance_differential"] = t["clearances"] - t["opp_clearances"]
    t["contested_possession_differential"] = t["contested_possessions"] - t["opp_contested_possessions"]
    return t[["competition", "season", "date", "game_id", "team", "opponent", "points", "scoring_shots", "accuracy",
              "league_accuracy_prior", "expected_score", "score_minus_expected", "inside_50_share",
              "scoring_shots_per_inside_50", "points_per_inside_50", "clearances_per_hitout", "clearance_differential",
              "contested_possession_differential"]]


def main() -> None:
    m = matches()
    out = BASE / "derived"
    print("features", D.save(D.features(games(m), CFG), "AFL_TEAM_GAME_FEATURES", out))
    print("team game", D.save(team_game(m), "AFL_TEAM_GAME", out))


if __name__ == "__main__":
    main()
