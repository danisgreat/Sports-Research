#!/usr/bin/env python3 -I
"""Build rugby league year-by-year player tables from the already-extracted tables in B/rugby_league/data.

Rebuild:  python3 -I <B>/player_year/rugby_league/scripts/build_rl_player_year.py
Output (one table per source, no cross-source merging, names never matched across sources):
  data/nrlcom_player_year      NRL.com FullTime match JSON  (NRL, NRLW, State of Origin, Women's State of Origin)
  data/rlp_player_year         rugbyleagueproject.org team lists (all competitions: tries, goals, field goals, cards; games)
  data/superleague_player_year superleague.co.uk match-centre Opta table (PARTIAL: rows missing in many matches)
Grain: player x competition x calendar year (from match date) x team.  Season label(s) of the source kept in `season` (joined with | when a calendar year holds two labels, e.g. NRLW seasons 2021 and 2022 both played in 2022).
Counting stats only are summed; ratios (goalConversionRate, passesToRunRatio, playTheBallAverageSpeed, tackleEfficiency,
av_gain) and stint seconds are not summed.  NRL fantasy points are never read.  Games after 2026-12-09 and undated rows are excluded.
"""
import os, gzip, json
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
SRC = os.path.join(B, "rugby_league", "data")
CUTOFF = "2026-12-09"

NRL_STATS = ["allRunMetres", "allRuns", "bombKicks", "crossFieldKicks", "conversions", "conversionAttempts", "dummyHalfRuns",
             "dummyHalfRunMetres", "dummyPasses", "errors", "fieldGoals", "forcedDropOutKicks", "fortyThirtyKicks",
             "fortyTwentyKicks", "goals", "grubberKicks", "handlingErrors", "hitUps", "hitUpRunMetres", "ineffectiveTackles",
             "intercepts", "kicks", "kicksDead", "kicksDefused", "kickMetres", "kickReturnMetres", "lineBreakAssists", "lineBreaks",
             "lineEngagedRuns", "minutesPlayed", "missedTackles", "offloads", "offsideWithinTenMetres", "oneOnOneLost",
             "oneOnOneSteal", "onePointFieldGoals", "onReport", "passes", "playTheBallTotal", "penalties", "points",
             "penaltyGoals", "postContactMetres", "receipts", "ruckInfringements", "sendOffs", "sinBins", "tackleBreaks",
             "tacklesMade", "tries", "tryAssists", "twentyFiftyKicks", "twentyFortyKicks", "twoPointFieldGoals"]
RLP_STATS = ["tries", "goals", "goal_attempts", "field_goals", "field_goals_2pt", "sin_bins", "send_offs"]
SL_STATS = ["tries", "try_assists", "tackles", "marker_tackles", "missed_tackles", "tackle_busts", "attacking_kicks", "carries",
            "metres", "clean_breaks", "runs_from_dummy_half", "errors", "forty_twenty", "goals", "missed_goals", "offloads",
            "penalties", "drop_goals", "kicks_in_general_play", "yellow_cards", "red_cards"]


def write_table(df, name):
    path = os.path.join(OUT, "data", name + ".csv")
    df.to_csv(path, index=False)
    sz = os.path.getsize(path)
    if sz > 3_000_000:
        with open(path, "rb") as f, gzip.open(path + ".gz", "wb", 6) as g:
            g.write(f.read())
        os.remove(path)
        path += ".gz"
        sz = os.path.getsize(path)
    assert sz < 36_000_000
    return path, sz


def num(df, cols):
    for c in cols:
        df[c] = pd.to_numeric(df[c].replace("-", 0), errors="coerce").fillna(0)


def modal(s):
    s = s.dropna()
    return s.mode().iloc[0] if len(s) else ""


def names_join(s):
    s = [x for x in s.dropna().astype(str).unique() if x]
    return "|".join(sorted(s))


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    info = {}
    # ------------------------------------------------------------- NRL.com
    n = pd.read_csv(os.path.join(SRC, "nrlcom_player_match_stats.csv"), low_memory=False)
    m = pd.read_csv(os.path.join(SRC, "nrlcom_matches.csv"), low_memory=False)
    raw = len(n)
    md = m.drop_duplicates("nrl_match_id").set_index("nrl_match_id")["kickoff_utc"].str[:10]
    n["date"] = n.nrl_match_id.map(md)
    und = int(n.date.isna().sum()); late = int((n.date > CUTOFF).sum())
    n = n[n.date.notna() & (n.date <= CUTOFF)]
    dup = int(n.duplicated(["nrl_match_id", "team", "player_id"]).sum())
    n = n.drop_duplicates(["nrl_match_id", "team", "player_id"])
    n["year"] = n.date.str[:4].astype(int)
    num(n, NRL_STATS)
    n["g"] = 1
    n["g_min"] = (n.minutesPlayed > 0).astype(int)
    keys = ["competition", "year", "team", "player_id"]
    spec = {c: (c, "sum") for c in NRL_STATS}
    spec.update(season=("season", names_join), player_name_source=("player", modal), player_name_variants=("player", names_join),
                games=("g", "sum"), games_with_minutes=("g_min", "sum"),
                first_game_date=("date", "min"), last_game_date=("date", "max"),
                positions_listed=("position", names_join))
    t = n.groupby(keys).agg(**spec).reset_index().rename(columns={"player_id": "source_player_id"})
    t["source_name"] = "nrl.com FullTime match JSON (rugby_league nrlcom_player_match_stats + nrlcom_matches)"
    t["provenance"] = "rugby_league/data/nrlcom_player_match_stats.csv; date = kickoff_utc of nrlcom_matches.csv; keyed on nrl_match_id+team+player_id"
    head = ["competition", "year", "season", "team", "source_player_id", "player_name_source", "player_name_variants", "games",
            "games_with_minutes", "first_game_date", "last_game_date", "positions_listed"]
    t = t[head + NRL_STATS + ["source_name", "provenance"]].sort_values(["competition", "year", "team", "player_name_source"])
    p, sz = write_table(t, "nrlcom_player_year")
    info["nrlcom"] = dict(path=p, rows=len(t), bytes=sz, raw_rows=raw, undated_excluded=und, after_cutoff_excluded=late, duplicates_dropped=dup)

    # ------------------------------------------------------------- RLP
    r = pd.read_csv(os.path.join(SRC, "player_game_stats.csv"), low_memory=False)
    g = pd.read_csv(os.path.join(SRC, "games.csv"), low_memory=False).drop_duplicates("match_id").set_index("match_id")
    raw = len(r)
    r["date"] = r.match_id.map(g["date"])
    r["status"] = r.match_id.map(g["status"])
    not_completed = int((r.status != "Completed").sum())
    und = int(r.date.isna().sum()); late = int((r.date > CUTOFF).sum())
    r = r[r.date.notna() & (r.date <= CUTOFF) & (r.status == "Completed")]
    dup = int(r.duplicated(["match_id", "team", "player_id"]).sum())
    r = r.drop_duplicates(["match_id", "team", "player_id"])
    r["year"] = r.date.str[:4].astype(int)
    num(r, RLP_STATS)
    r["g"] = 1
    r["g_bench"] = (pd.to_numeric(r.interchange, errors="coerce").fillna(0) > 0).astype(int)
    r["g_capt"] = (pd.to_numeric(r.captain, errors="coerce").fillna(0) > 0).astype(int)
    keys = ["competition", "year", "team", "player_id"]
    spec = {c: (c, "sum") for c in RLP_STATS}
    spec.update(season=("season", names_join), player_name_source=("player", modal), games=("g", "sum"), games_as_interchange=("g_bench", "sum"),
                games_as_captain=("g_capt", "sum"), first_game_date=("date", "min"), last_game_date=("date", "max"),
                positions_listed=("position_code", names_join))
    t = r.groupby(keys).agg(**spec).reset_index().rename(columns={"player_id": "source_player_id"})
    t["source_name"] = "rugbyleagueproject.org team lists + scoresheets (rugby_league player_game_stats + games)"
    t["provenance"] = "rugby_league/data/player_game_stats.csv; date + status from games.csv (Completed only); keyed on match_id+team+player_id; no minutes in source"
    head = ["competition", "year", "season", "team", "source_player_id", "player_name_source", "games", "games_as_interchange",
            "games_as_captain", "first_game_date", "last_game_date", "positions_listed"]
    t = t[head + RLP_STATS + ["source_name", "provenance"]].sort_values(["competition", "year", "team", "player_name_source"])
    p, sz = write_table(t, "rlp_player_year")
    info["rlp"] = dict(path=p, rows=len(t), bytes=sz, raw_rows=raw, undated_excluded=und, after_cutoff_excluded=late,
                       not_completed_excluded=not_completed, duplicates_dropped=dup)

    # ------------------------------------------------------------- Super League (partial)
    s = pd.read_csv(os.path.join(SRC, "superleague_player_stats.csv.gz"), dtype=str, low_memory=False)
    sm = pd.read_csv(os.path.join(SRC, "superleague_matches.csv"), dtype=str).drop_duplicates("report_id").set_index("report_id")
    lu = pd.read_csv(os.path.join(SRC, "superleague_lineups.csv.gz"), dtype=str)
    raw = len(s)
    s["date"] = s.report_id.map(sm["date"])
    s["competition"] = "Super League"
    und = int(s.date.isna().sum()); late = int((s.date > CUTOFF).sum())
    s = s[s.date.notna() & (s.date <= CUTOFF)]
    s["name"] = (s.first_name.fillna("") + " " + s.last_name.fillna("")).str.strip()
    stat_cols = SL_STATS
    before = len(s)
    num(s, stat_cols)
    dupmask = s.duplicated(["report_id", "side", "name"], keep="first")
    dup = int(dupmask.sum())
    # the duplicates are whole-row repeats on one page (checked in verify); drop all but the first
    s = s[~dupmask]
    s["year"] = s.date.str[:4].astype(int)
    s["g"] = 1
    keys = ["competition", "year", "team", "name"]
    spec = {c: (c, "sum") for c in stat_cols}
    spec.update(season=("season", names_join), games_with_stats_row=("g", "sum"), first_game_date=("date", "min"), last_game_date=("date", "max"),
                source_player_id=("player_image_id", names_join))
    t = s.groupby(keys).agg(**spec).reset_index().rename(columns={"name": "player_name_source"})
    # lineup appearances from the same source (17 per side, names only)
    lu["date"] = lu.report_id.map(sm["date"])
    lu = lu[lu.date.notna() & (lu.date <= CUTOFF) & lu.first_name.notna()]
    lu["name"] = (lu.first_name.fillna("") + " " + lu.last_name.fillna("")).str.strip()
    lu = lu.drop_duplicates(["report_id", "side", "name"])
    lu["year"] = lu.date.str[:4].astype(int)
    lu["competition"] = "Super League"
    la = lu.groupby(["competition", "year", "team", "name"]).size().rename("games_in_lineup").reset_index().rename(columns={"name": "player_name_source"})
    t = t.merge(la, on=["competition", "year", "team", "player_name_source"], how="outer")
    t["season"] = t["season"].fillna(t["year"].astype(str))
    for c in ["games_with_stats_row", "games_in_lineup"] + stat_cols:
        t[c] = t[c].fillna(0)
    t["competition"] = "Super League"
    t["source_name"] = "superleague.co.uk match-centre report pages (rugby_league superleague_player_stats + superleague_matches + superleague_lineups)"
    t["provenance"] = ("PARTIAL: the site's per-player Opta table is missing rows in most matches (avg 14 rows/match 2021 to 33 2026); stat sums cover only "
                       "games_with_stats_row games; games_in_lineup = named list appearances (17 per side); no player ids, so grouped by team+name; "
                       "source_player_id = site image id(s) when present; '-' read as 0")
    head = ["competition", "year", "season", "team", "source_player_id", "player_name_source", "games_in_lineup", "games_with_stats_row",
            "first_game_date", "last_game_date"]
    t = t[head + stat_cols + ["source_name", "provenance"]].sort_values(["year", "team", "player_name_source"])
    p, sz = write_table(t, "superleague_player_year")
    info["superleague"] = dict(path=p, rows=len(t), bytes=sz, raw_rows=raw, undated_excluded=und, after_cutoff_excluded=late,
                               duplicates_dropped=dup,
                               note_lineup_rows_without_names_skipped=int(pd.read_csv(os.path.join(SRC, "superleague_lineups.csv.gz"), dtype=str).first_name.isna().sum()))
    json.dump(info, open(os.path.join(OUT, "data", "_build_info.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
