"""Derived statistics from the private (private-use) tables: Spanish, Italian and Greek basketball, and rugby league.

    python -m ml.bulk.derived_private      # writes ~/sports_private_data/derived/

Same rules as ``ml.bulk.derived``: the tables describe the game on their row (lag them before using them as predictors),
and nothing here feeds data packs, the reference or RANK-v6. The private tables are for the owner's private use only.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.bulk import derived as D

PRIVATE = (Path.home() / "sports_private_data")
OUT = PRIVATE / "derived"
NRLCOM = (Path.home() / "sports_bulk_cache/rugby_league/private_nrlcom_tables/v30.1")


def clock_to_minutes(s: pd.Series) -> pd.Series:
    """'00:17:11' or '17:11' -> minutes; plain numbers are read as minutes."""
    parts = s.astype(str).str.split(":", expand=True).apply(pd.to_numeric, errors="coerce")
    if parts.shape[1] == 3:
        return parts[0] * 60 + parts[1] + parts[2] / 60
    if parts.shape[1] == 2:
        return parts[0] + parts[1] / 60
    return parts[0]


def basketball_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    keys = ["competition", "season", "date", "game_id", "team", "opponent"]
    acb_t = D.read(PRIVATE / "basketball" / "tables" / "TEAM_GAME_STATS.csv")
    acb_t = acb_t.rename(columns={"points": "pts", "two_made": "fg2m", "two_att": "fg2a", "three_made": "fg3m", "three_att": "fg3a",
                                  "ft_made": "ftm", "ft_att": "fta", "off_reb": "oreb", "def_reb": "dreb", "turnovers": "tov"})
    gr_t = D.read(PRIVATE / "missing_comps" / "tables" / "basketball_greek_team_stats.csv")
    t = pd.concat([acb_t, gr_t], ignore_index=True)
    for c in ("pts", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "tov"):
        t[c] = D.num(t[c])
    t["fgm"], t["fga"] = t["fg2m"] + t["fg3m"], t["fg2a"] + t["fg3a"]
    opp = t[["game_id", "team", "pts"]].rename(columns={"team": "opponent", "pts": "opp_pts"})
    t = t.merge(opp.drop_duplicates(["game_id", "opponent"]), on=["game_id", "opponent"], how="left")
    acb_p = D.read(PRIVATE / "basketball" / "tables" / "PLAYER_GAME_STATS.csv")
    acb_p["minutes"] = D.num(acb_p["seconds"]) / 60
    acb_p = acb_p.rename(columns={"points": "pts", "two_made": "fg2m", "three_made": "fg3m", "two_att": "fg2a", "three_att": "fg3a",
                                  "ft_att": "fta", "turnovers": "tov"})
    gr_p = D.read(PRIVATE / "missing_comps" / "tables" / "basketball_greek_player_stats.csv")
    gr_p["minutes"] = clock_to_minutes(gr_p["minutes"])
    p = pd.concat([acb_p, gr_p], ignore_index=True)
    for c in ("pts", "fg2m", "fg2a", "fg3m", "fg3a", "fta", "tov"):
        p[c] = D.num(p[c])
    p["minutes"] = D.num(p["minutes"])
    p["fgm"], p["fga"] = p["fg2m"] + p["fg3m"], p["fg2a"] + p["fg3a"]
    # the team table rarely publishes game length: use the side's total player minutes (player_box divides by five)
    t = t.drop(columns=["minutes"], errors="ignore").merge(
        p.groupby(["game_id", "team"], as_index=False)["minutes"].sum(), on=["game_id", "team"], how="left")
    return t, p


def basketball() -> dict:
    t, p = basketball_inputs()
    t = D.team_box(t)
    keep = ["competition", "season", "date", "game_id", "team", "opponent", "poss_est", "off_rating", "def_rating", "net_rating",
            "efg_pct", "tov_pct", "orb_pct", "ft_rate", "three_attempt_rate", "ts_pct", "x_pts", "pts_minus_x_pts"]
    p = D.player_box(p, t)
    pk = ["competition", "season", "date", "game_id", "team", "player", "minutes", "usage_pct", "ts_pct", "efg_pct", "three_attempt_rate"]
    p = p[p["minutes"] > 0]
    return dict(EUROPE_BASKETBALL_TEAM_GAME=D.save(t[keep], "EUROPE_BASKETBALL_TEAM_GAME", OUT),
                EUROPE_BASKETBALL_PLAYER_GAME=D.save(p[[c for c in pk if c in p]], "EUROPE_BASKETBALL_PLAYER_GAME", OUT))


def rugby_league() -> dict:
    parts = [pd.read_csv(f, dtype=str, keep_default_na=False) for f in (
        PRIVATE / "rugby" / "tables" / "NRLNET_TEAM_GAME_STATS_LONG.csv", NRLCOM / "TEAM_GAME_STATS_LONG.csv") if f.exists()]
    long = pd.concat(parts, ignore_index=True).drop_duplicates(["game_id", "team", "stat"])
    long["value"] = D.num(long["value"])
    w = long.pivot_table(index=["competition", "season", "game_id", "team"], columns="stat", values="value", aggfunc="first").reset_index()

    def col(name):
        return w[name] if name in w else pd.Series(float("nan"), index=w.index)

    w["post_contact_share"] = D.div(col("post_contact_metres"), col("all_run_metres"))
    w["completion_rate_pct"] = col("completion_rate")
    w["metres_per_set"] = col("average_set_distance")
    w["effective_possession_metres"] = col("completion_rate") / 100 * col("average_set_distance")
    w["errors_per_100_runs"] = 100 * D.div(col("errors"), col("all_runs"))
    out = {"NRL_TEAM_GAME": D.save(w[["competition", "season", "game_id", "team", "post_contact_share", "completion_rate_pct",
                                      "metres_per_set", "effective_possession_metres", "errors_per_100_runs"]].dropna(
        subset=["post_contact_share", "effective_possession_metres"], how="all"), "NRL_TEAM_GAME", OUT)}
    sl = D.read(PRIVATE / "rugby" / "tables" / "SL_TEAM_GAME_STATS.csv")
    sl = sl[sl["player_table_complete"] == "Y"].copy()
    for c in ("carries", "metres", "errors", "tackles", "missed_tackles", "clean_breaks"):
        sl[c] = D.num(sl[c])
    sl["metres_per_carry"] = D.div(sl["metres"], sl["carries"])
    sl["errors_per_100_carries"] = 100 * D.div(sl["errors"], sl["carries"])
    sl["tackle_efficiency"] = D.div(sl["tackles"], sl["tackles"] + sl["missed_tackles"])
    out["SUPERLEAGUE_TEAM_GAME"] = D.save(sl[["competition", "season", "date", "game_id", "team", "metres_per_carry",
                                              "errors_per_100_carries", "tackle_efficiency", "clean_breaks"]],
                                          "SUPERLEAGUE_TEAM_GAME", OUT)
    return out


def main() -> None:
    for job in (basketball, rugby_league):
        print(job())


if __name__ == "__main__":
    main()
