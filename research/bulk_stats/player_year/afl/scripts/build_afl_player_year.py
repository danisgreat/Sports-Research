#!/usr/bin/env python3 -I
"""Build AFL year-by-year player tables from the already-extracted afl_r2 tables.

Rebuild:  python3 -I <B>/player_year/afl/scripts/build_afl_player_year.py
Reads only B/afl_r2/data/*.csv(.gz); writes only into B/player_year/afl/data and verify logs.
Sources (one output table each, no cross-source merging):
  afltables_player_stats.csv.gz + afltables_games.csv  -> data/afltables_player_year.csv(.gz)   competition AFL
  wafl2026_player_stats.csv + wafl2026_matches.csv      -> data/wafl2026_player_year.csv         competition WAFL League
Blank in a source stat cell means 0 / not recorded for that game; summed as 0 (verified against team Totals rows).
"""
import os, sys, gzip, json
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
SRC = os.path.join(B, "afl_r2", "data")
CUTOFF = "2026-12-09"

AFL_STATS = ["kicks", "marks", "handballs", "disposals", "goals", "behinds", "hit_outs", "tackles", "rebound_50s",
             "inside_50s", "clearances", "clangers", "frees_for", "frees_against", "brownlow_votes",
             "contested_possessions", "uncontested_possessions", "contested_marks", "marks_inside_50",
             "one_percenters", "bounces", "goal_assists"]
WAFL_STATS = ["kicks", "handballs", "disposals", "marks", "hitouts", "tackles", "inside_50s", "shepherds", "spoils",
              "smothers", "50m_penalties", "frees_for", "frees_against", "goals", "behinds",
              "contested_possessions", "uncontested_possessions", "contested_marks", "uncontested_marks",
              "clearances"]


def write_table(df, name):
    path = os.path.join(OUT, "data", name + ".csv")
    df.to_csv(path, index=False)
    sz = os.path.getsize(path)
    if sz > 3_000_000:
        with open(path, "rb") as f, gzip.open(path + ".gz", "wb", 6) as g:
            g.write(f.read())
        os.remove(path)
        path += ".gz"
    return path, os.path.getsize(path)


def agg_players(g, keys, stats, named):
    """named: {out_col: (src_col, func)}; stats summed with blanks as 0."""
    g = g.copy()
    for c in stats:
        g[c] = pd.to_numeric(g[c], errors="coerce").fillna(0)
    spec = {c: (c, "sum") for c in stats}
    spec.update(named)
    return g.groupby(keys, dropna=False).agg(**spec).reset_index()


def jn(s):
    return "|".join(str(int(x)) for x in sorted(set(s.dropna())))


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    info = {}
    # ---------------- AFL Tables ----------------
    p = pd.read_csv(os.path.join(SRC, "afltables_player_stats.csv.gz"), low_memory=False)
    gm = pd.read_csv(os.path.join(SRC, "afltables_games.csv"), low_memory=False)
    n_raw = len(p)
    gd = gm.drop_duplicates("game_code").set_index("game_code")["date"]
    p["date"] = p.game_code.map(gd)
    undated = int(p.date.isna().sum())
    late = int((p.date > CUTOFF).sum())
    p = p[p.date.notna() & (p.date <= CUTOFF)]
    dup = int(p.duplicated(["game_code", "team", "player_url"]).sum())
    p = p.drop_duplicates(["game_code", "team", "player_url"])
    p["year"] = p.date.str[:4].astype(int)
    p["sub_on"] = (p.sub_flag == "on").astype(int)
    p["sub_off"] = (p.sub_flag == "off").astype(int)
    p["played_pct_recorded"] = p.pct_played.notna().astype(int)
    p["g"] = 1
    keys = ["year", "season", "team", "player_url", "player"]
    t = agg_players(p, keys, AFL_STATS,
                    dict(games=("g", "sum"), sub_on=("sub_on", "sum"), sub_off=("sub_off", "sum"),
                         games_with_pct_played_recorded=("played_pct_recorded", "sum"),
                         first_game_date=("date", "min"), last_game_date=("date", "max"),
                         jumper_numbers=("jumper", jn)))
    t = t.rename(columns={"player_url": "source_player_id", "player": "player_name_source"})
    # year == season label for AFL (checked below); keep both
    t["competition"] = "AFL"
    t["source_name"] = "afltables.com (afl_r2 afltables_player_stats + afltables_games)"
    t["provenance"] = "afl_r2/data/afltables_player_stats.csv.gz; dates from afltables_games.csv; keyed on game_code+team+player_url"
    cols = ["competition", "year", "season", "team", "source_player_id", "player_name_source", "games", "sub_on", "sub_off",
            "games_with_pct_played_recorded", "first_game_date", "last_game_date", "jumper_numbers"] + AFL_STATS + \
           ["source_name", "provenance"]
    t = t[cols].sort_values(["year", "team", "player_name_source"])
    path, sz = write_table(t, "afltables_player_year")
    info["afltables"] = dict(path=path, rows=len(t), bytes=sz, raw_rows=n_raw, undated_excluded=undated,
                             after_cutoff_excluded=late, duplicates_dropped=dup,
                             season_ne_year=int((t.year != t.season).sum()))
    # ---------------- WAFL 2026 ----------------
    w = pd.read_csv(os.path.join(SRC, "wafl2026_player_stats.csv"), low_memory=False)
    wm = pd.read_csv(os.path.join(SRC, "wafl2026_matches.csv"), low_memory=False)
    n_raw = len(w)
    wd = wm.drop_duplicates("match_id").set_index("match_id")["start_datetime"].str[:10]
    w["date"] = w.match_id.map(wd)
    undated = int(w.date.isna().sum())
    late = int((w.date > CUTOFF).sum())
    w = w[w.date.notna() & (w.date <= CUTOFF)]
    dup = int(w.duplicated(["match_id", "side", "player_id"]).sum())
    w = w.drop_duplicates(["match_id", "side", "player_id"])
    w["year"] = w.date.str[:4].astype(int)
    w["name"] = (w["player_first"].fillna(w["first"]).astype(str) + " " + w["player_last"].fillna(w["last"]).astype(str))
    w["best_count"] = w.best.astype(float).fillna(0)
    w["reported_count"] = w.reported.map({True: 1, False: 0, "True": 1, "False": 0}).fillna(0)
    w["g"] = 1
    keys = ["year", "team_name", "player_id", "name"]
    t2 = agg_players(w, keys, WAFL_STATS + ["best_count", "reported_count"],
                     dict(games=("g", "sum"), first_game_date=("date", "min"), last_game_date=("date", "max")))
    t2 = t2.rename(columns={"team_name": "team", "player_id": "source_player_id", "name": "player_name_source"})
    t2["competition"] = "WAFL League"
    t2["season"] = t2.year
    t2["source_name"] = "wafl.com.au 2026 League match pages (afl_r2 wafl2026_player_stats + wafl2026_matches)"
    t2["provenance"] = "afl_r2/data/wafl2026_player_stats.csv; dates = UTC start_datetime of wafl2026_matches.csv; keyed on match_id+side+player_id"
    cols2 = ["competition", "year", "season", "team", "source_player_id", "player_name_source", "games",
             "first_game_date", "last_game_date"] + WAFL_STATS + ["best_count", "reported_count", "source_name", "provenance"]
    t2 = t2[cols2].sort_values(["team", "player_name_source"])
    path, sz = write_table(t2, "wafl2026_player_year")
    info["wafl2026"] = dict(path=path, rows=len(t2), bytes=sz, raw_rows=n_raw, undated_excluded=undated,
                            after_cutoff_excluded=late, duplicates_dropped=dup)
    json.dump(info, open(os.path.join(OUT, "data", "_build_info.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
