#!/usr/bin/env python3 -I
"""Build American football year-by-year player tables from already-extracted tables.

Rebuild:  python3 -I <B>/player_year/american_football/scripts/build_af_player_year.py
One output table per source (no cross-source merging, no name matching):
  fox_nfl_player_year      Fox Sports NFL box scores (fox_r2/data/nfl/player_game_stats_*.csv): preseason, regular, postseason
  cfb_player_year          ESPN college football player box via the cfbfastR mirror (american_football_r2 cfb_player_box + cfb_schedules; workaround source)
  cfl_player_year          stats.cfl.ca per-player game logs (cfl_player_game_logs_2026 + _before_2026): regular season only
  cfl_greycup_player_year  Grey Cup individual stats from Wikipedia (cfl_greycup_player_stats) - 1 game per year
Grain: player x competition x calendar year x team.  `games` = distinct games in which the player has at least one box-score line.
Counting stats only are summed; averages, percentages, longest plays, QBR/passer ratings are never summed.
Games after 2026-12-09 and undated rows are excluded and counted in data/_build_info.json.
"""
import os, gzip, json, re
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
R2 = os.path.join(B, "american_football_r2", "data")
FOX = os.path.join(B, "fox_r2", "data", "nfl")
CUTOFF = "2026-12-09"
FIRST = "2021-01-01"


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
    assert sz < 36_000_000, (name, sz)
    return path, sz


def xy(s):
    """'21/34' -> (21, 34); anything else -> (nan, nan)"""
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", str(s))
    return (int(m.group(1)), int(m.group(2))) if m else (np.nan, np.nan)


def n(x):
    return pd.to_numeric(x, errors="coerce")


def modal(s):
    s = s.dropna()
    return s.mode().iloc[0] if len(s) else ""


def sum1(s):
    return s.sum(min_count=1)


def aggregate(df, keys, stat_cols, name, meta, info, extra=None):
    """df: one row per player-game with stat columns (NaN = category not recorded for that player-game)."""
    spec = dict(player_name_source=("player_name", modal), games=("game_key", "nunique"),
                first_game_date=("date", "min"), last_game_date=("date", "max"))
    if extra:
        spec.update(extra)
    gb = df.groupby(keys, dropna=False)
    t = gb.agg(**spec).join(gb[stat_cols].sum(min_count=1)).reset_index()
    t["source_name"] = meta["source_name"]
    t["provenance"] = meta["provenance"]
    head = keys + ["player_name_source", "games", "first_game_date", "last_game_date"]
    rest = [c for c in t.columns if c not in head]
    t = t[head + rest].sort_values(keys[:3] + ["player_name_source"] if len(keys) >= 3 else keys)
    p, sz = write_table(t, name)
    info[name] = dict(path=p, rows=len(t), bytes=sz, player_game_rows=len(df), **meta.get("counts", {}))
    return t


# ================================================================== Fox NFL
FOX_FILES = {
    "passing": {"COM": ("pass_completions", "pass_attempts"), "YDS": "pass_yards", "TD": "pass_td", "INT": "pass_int_thrown"},
    "rushing": {"ATT": "rush_att", "YDS": "rush_yards", "TD": "rush_td"},
    "receiving": {"REC": "receptions", "TGT": "targets", "YDS": "rec_yards", "TD": "rec_td"},
    "defensive": {"TCK": "tackles_total", "SOL": "tackles_solo", "SCK": "sacks", "TFL": "tackles_for_loss", "INT": "def_interceptions", "PD": "passes_defended", "TD": "def_td"},
    "fumbles": {"FUM": "fumbles", "LST": "fumbles_lost", "FF": "fumbles_forced", "REC": "fumbles_recovered"},
    "kicking": {"FG": ("fg_made", "fg_att"), "XP": ("xp_made", "xp_att"), "PTS": "kicking_points"},
    "punting": {"NO": "punts", "20": "punts_inside_20", "TB": "punt_touchbacks", "BLK": "punts_blocked"},
    "kick_return": {"RET": "kr_returns", "YDS": "kr_yards", "TD": "kr_td"},
    "punt_return": {"RET": "pr_returns", "YDS": "pr_yards", "TD": "pr_td"},
}
FOX_STATS = ["pass_completions", "pass_attempts", "pass_yards", "pass_td", "pass_int_thrown", "rush_att", "rush_yards", "rush_td",
             "receptions", "targets", "rec_yards", "rec_td", "tackles_total", "tackles_solo", "sacks", "tackles_for_loss", "def_interceptions",
             "passes_defended", "def_td", "fumbles", "fumbles_lost", "fumbles_forced", "fumbles_recovered", "fg_made", "fg_att", "xp_made",
             "xp_att", "kicking_points", "punts", "punts_inside_20", "punt_touchbacks", "punts_blocked", "kr_returns", "kr_yards", "kr_td",
             "pr_returns", "pr_yards", "pr_td"]


def fox_long():
    g = pd.read_csv(os.path.join(FOX, "games.csv"), low_memory=False)
    parts = []
    raw = 0
    dups = 0
    for f, mp in FOX_FILES.items():
        d = pd.read_csv(os.path.join(FOX, f"player_game_stats_{f}.csv"), low_memory=False, dtype={"player_uri": str})
        raw += len(d)
        k = ["game_id", "team_abbr", "player_uri"]
        dups += int(d.duplicated(k).sum())
        d = d.drop_duplicates(k)
        o = d[["game_id", "date", "season", "team_abbr", "team", "player_uri", "player", "position"]].copy()
        for src, dst in mp.items():
            if isinstance(dst, tuple):
                xyv = d[src].map(xy)
                o[dst[0]] = [a for a, b in xyv]
                o[dst[1]] = [b for a, b in xyv]
            else:
                o[dst] = n(d[src]).values
        parts.append(o)
    allp = pd.concat(parts, ignore_index=True)
    keys = ["game_id", "team_abbr", "player_uri"]
    meta_cols = ["date", "season", "team", "player", "position"]
    first = allp.groupby(keys)[meta_cols].first()
    stats = allp.groupby(keys)[FOX_STATS].sum(min_count=1)
    long = first.join(stats).reset_index()
    long["game_type"] = long.game_id.map(g.drop_duplicates("game_id").set_index("game_id")["game_type"])
    return long, raw, dups, g


def build_fox(info):
    long, raw, dups, g = fox_long()
    und = int(long.date.isna().sum())
    late = int((long.date > CUTOFF).sum())
    early = int((long.date < FIRST).sum())
    long = long[long.date.notna() & (long.date <= CUTOFF) & (long.date >= FIRST)].copy()
    long["year"] = long.date.str[:4].astype(int)
    long["competition"] = "NFL " + long.game_type.fillna("unknown")
    long["game_key"] = long.game_id
    long["player_name"] = long.player
    long["source_player_id"] = long.player_uri
    long["team_abbr_"] = long.team_abbr
    meta = dict(source_name="Fox Sports NFL box scores (fox_r2/data/nfl/player_game_stats_*.csv)",
                provenance="foxsports.com box-score tables; one row per player x game x category table merged on game_id+team_abbr+player_uri; games = games with any stat line "
                           "(not roster appearances); Fox has 1 game in 2021, full seasons 2022-2025 and 2026 to week 13; position blank for most rows",
                counts=dict(raw_rows_all_tables=raw, duplicates_dropped=dups, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early))
    keys = ["competition", "year", "team_abbr_", "source_player_id"]
    t = aggregate(long, keys, FOX_STATS, "fox_nfl_player_year", meta, info, extra=dict(team_name=("team", modal), position_listed=("position", modal)))
    t = t.rename(columns={"team_abbr_": "team"})
    write_table(t, "fox_nfl_player_year")
    info["fox_nfl_player_year"]["rows"] = len(t)
    return long


# ================================================================== CFB (ESPN via cfbfastR mirror)
def cfb_long():
    p = pd.read_csv(os.path.join(R2, "cfb_player_box.csv.gz"), low_memory=False)
    sc = pd.read_csv(os.path.join(R2, "cfb_schedules.csv"), low_memory=False).drop_duplicates("game_id")
    raw = len(p)
    p["dup"] = p.duplicated(["game_id", "athlete_id", "category", "team_id"])
    dups = int(p.dup.sum())
    p = p[~p.dup]
    c = p.category
    o = pd.DataFrame(dict(game_id=p.game_id, season=p.season, team_id=p.team_id, athlete_id=p.athlete_id, player=p.athlete_name))
    comp = p["completions/passingAttempts"].map(xy)
    isp = c == "passing"
    o["pass_completions"] = np.where(isp, [a for a, b in comp], np.nan)
    o["pass_attempts"] = np.where(isp, [b for a, b in comp], np.nan)
    o["pass_yards"] = np.where(isp, n(p.passingYards), np.nan)
    o["pass_td"] = np.where(isp, n(p.passingTouchdowns), np.nan)
    o["pass_int_thrown"] = np.where(isp, n(p.interceptions), np.nan)
    isr = c == "rushing"
    o["rush_att"] = np.where(isr, n(p.rushingAttempts), np.nan)
    o["rush_yards"] = np.where(isr, n(p.rushingYards), np.nan)
    o["rush_td"] = np.where(isr, n(p.rushingTouchdowns), np.nan)
    isc = c == "receiving"
    o["receptions"] = np.where(isc, n(p.receptions), np.nan)
    o["rec_yards"] = np.where(isc, n(p.receivingYards), np.nan)
    o["rec_td"] = np.where(isc, n(p.receivingTouchdowns), np.nan)
    isf = c == "fumbles"
    o["fumbles"] = np.where(isf, n(p.fumbles), np.nan)
    o["fumbles_lost"] = np.where(isf, n(p.fumblesLost), np.nan)
    o["fumbles_recovered"] = np.where(isf, n(p.fumblesRecovered), np.nan)
    isk = c == "kickReturns"
    o["kr_returns"] = np.where(isk, n(p.kickReturns), np.nan)
    o["kr_yards"] = np.where(isk, n(p.kickReturnYards), np.nan)
    o["kr_td"] = np.where(isk, n(p.kickReturnTouchdowns), np.nan)
    isu = c == "puntReturns"
    o["pr_returns"] = np.where(isu, n(p.puntReturns), np.nan)
    o["pr_yards"] = np.where(isu, n(p.puntReturnYards), np.nan)
    o["pr_td"] = np.where(isu, n(p.puntReturnTouchdowns), np.nan)
    isg = c == "kicking"
    fg = p["fieldGoalsMade/fieldGoalAttempts"].map(xy)
    xp = p["extraPointsMade/extraPointAttempts"].map(xy)
    o["fg_made"] = np.where(isg, [a for a, b in fg], np.nan)
    o["fg_att"] = np.where(isg, [b for a, b in fg], np.nan)
    o["xp_made"] = np.where(isg, [a for a, b in xp], np.nan)
    o["xp_att"] = np.where(isg, [b for a, b in xp], np.nan)
    o["kicking_points"] = np.where(isg, n(p.totalKickingPoints), np.nan)
    ispu = c == "punting"
    o["punts"] = np.where(ispu, n(p.punts), np.nan)
    o["punt_yards"] = np.where(ispu, n(p.puntYards), np.nan)
    o["punt_touchbacks"] = np.where(ispu, n(p.touchbacks), np.nan)
    o["punts_inside_20"] = np.where(ispu, n(p.puntsInside20), np.nan)
    isi = c == "interceptions"
    o["def_interceptions"] = np.where(isi, n(p.interceptions), np.nan)
    o["int_return_yards"] = np.where(isi, n(p.interceptionYards), np.nan)
    o["int_return_td"] = np.where(isi, n(p.interceptionTouchdowns), np.nan)
    isd = c == "defensive"
    o["tackles_total"] = np.where(isd, n(p.totalTackles), np.nan)
    o["tackles_solo"] = np.where(isd, n(p.soloTackles), np.nan)
    o["sacks"] = np.where(isd, n(p.sacks), np.nan)
    o["tackles_for_loss"] = np.where(isd, n(p.tacklesForLoss), np.nan)
    o["passes_defended"] = np.where(isd, n(p.passesDefended), np.nan)
    o["qb_hurries"] = np.where(isd, n(p.hurries), np.nan)
    o["def_td"] = np.where(isd, n(p.defensiveTouchdowns), np.nan)
    stats = [x for x in o.columns if x not in ("game_id", "season", "team_id", "athlete_id", "player")]
    k = ["game_id", "team_id", "athlete_id"]
    first = o.groupby(k)[["season", "player"]].first()
    agg = o.groupby(k)[stats].sum(min_count=1)
    long = first.join(agg).reset_index()
    # schedule: date (US Eastern = UTC-5 to keep late-evening kickoffs on their local calendar day), teams, season type
    sc["date"] = (pd.to_datetime(sc.game_date, utc=True, errors="coerce") - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
    names = pd.concat([sc[["home_id", "home_team"]].set_axis(["id", "name"], axis=1), sc[["away_id", "away_team"]].set_axis(["id", "name"], axis=1)]).drop_duplicates("id").set_index("id").name
    long["date"] = long.game_id.map(sc.set_index("game_id").date)
    long["season_type"] = long.game_id.map(sc.set_index("game_id").season_type)
    long["status"] = long.game_id.map(sc.set_index("game_id").status)
    long["team"] = long.team_id.map(names)
    return long, stats, raw, dups, sc


def build_cfb(info):
    long, stats, raw, dups, sc = cfb_long()
    und = int(long.date.isna().sum())
    late = int((long.date > CUTOFF).sum())
    early = int((long.date < FIRST).sum())
    long = long[long.date.notna() & (long.date <= CUTOFF) & (long.date >= FIRST)].copy()
    long["year"] = long.date.str[:4].astype(int)
    st = {2: "regular season", 3: "postseason", 4: "other (all-star/bowl-week)"}
    long["competition"] = "NCAA football (ESPN, FBS-involved games) " + long.season_type.map(st).fillna("unknown")
    long["game_key"] = long.game_id
    long["player_name"] = long.player
    long["source_player_id"] = long.athlete_id.astype(str)
    long["team_key"] = long.team_id.astype(str)
    meta = dict(source_name="ESPN college football player box via sportsdataverse/cfbfastR-cfb-data mirror (american_football_r2 cfb_player_box + cfb_schedules) - source_type=workaround",
                provenance="one row per player x game x ESPN category in the mirror, merged to player x game; interceptions column read by category (passing = thrown, interceptions = made); "
                           "date = schedule game_date shifted to US Eastern (UTC-5); ESPN schedule covers FBS-involved games only (FCS opponents appear when playing an FBS team); "
                           "mirror ends 2026-11-29 (no conference championship week); adjQBR/longs/averages not summed",
                counts=dict(raw_rows=raw, duplicates_dropped=dups, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early))
    keys = ["competition", "year", "team_key", "source_player_id"]
    t = aggregate(long, keys, stats, "cfb_player_year", meta, info, extra=dict(team_name=("team", modal)))
    t = t.rename(columns={"team_key": "team_id"})
    write_table(t, "cfb_player_year")
    return long


# ================================================================== CFL
def build_cfl(info):
    a = pd.read_csv(os.path.join(R2, "cfl_player_game_logs_2026.csv"), low_memory=False)
    b = pd.read_csv(os.path.join(R2, "cfl_player_game_logs_before_2026.csv.gz"), low_memory=False)
    pl = pd.read_csv(os.path.join(R2, "cfl_players_2026.csv"), low_memory=False)
    names = pl.drop_duplicates("player_id").set_index("player_id")
    nm = (names.firstname.fillna("").astype(str).str.strip() + " " + names.lastname.fillna("").astype(str).str.strip()).str.strip()
    allg = pd.concat([a, b], ignore_index=True)
    raw = len(allg)
    dups = int(allg.duplicated(["player_id", "fixture_id"]).sum())
    allg = allg.drop_duplicates(["player_id", "fixture_id"])
    dt = pd.to_datetime(allg.start_at, utc=True, errors="coerce") - pd.Timedelta(hours=5)
    allg["date"] = dt.dt.strftime("%Y-%m-%d")
    und = int(allg.date.isna().sum())
    late = int((allg.date > CUTOFF).sum())
    early = int((allg.date < FIRST).sum())
    allg = allg[allg.date.notna() & (allg.date <= CUTOFF) & (allg.date >= FIRST)].copy()
    skip = re.compile(r"average|_pct|percentage|rating|longest|efficiency|yards_per|per_game|rank|^season|_id$|^week$|abbreviation|^start_at|source_|retrieved|stats_record|^has_participated$|^was_starter$")
    cols = [c for c in allg.columns if c not in ("player_id", "fixture_id", "date") and not skip.search(c)]
    for c in cols:
        allg[c] = pd.to_numeric(allg[c], errors="coerce")
    cols = [c for c in cols if allg[c].notna().any()]
    allg["starts"] = allg.was_starter.astype(float)
    allg["participated"] = allg.has_participated.astype(float)
    allg["year"] = allg.date.str[:4].astype(int)
    allg["competition"] = "CFL regular season (stats.cfl.ca game logs)"
    allg["game_key"] = allg.fixture_id
    allg["source_player_id"] = allg.player_id.astype(str)
    allg["player_name"] = allg.player_id.map(nm)
    allg["team_key"] = allg.team_abbreviation
    stat_cols = cols + ["starts", "participated"]
    meta = dict(source_name="stats.cfl.ca player pages, per-player game logs (american_football_r2 cfl_player_game_logs_2026 + cfl_player_game_logs_before_2026)",
                provenance="one row per player x fixture from the game-log tab of the 566 player pages found on the 2026 category lists, so 2021-2025 rows exist only for players "
                           "who appear in the 2026 lists (survivor-only); regular season only (no preseason/playoff logs); start_at shifted to US Eastern; games = fixtures in the log "
                           "(games_played column also summed); starts = was_starter; participated = has_participated; averages/percentages/longest not summed",
                counts=dict(raw_rows=raw, duplicates_dropped=dups, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early))
    keys = ["competition", "year", "team_key", "source_player_id"]
    t = aggregate(allg, keys, stat_cols, "cfl_player_year", meta, info)
    t = t.rename(columns={"team_key": "team"})
    write_table(t, "cfl_player_year")
    return allg, stat_cols


def build_greycup(info):
    g = pd.read_csv(os.path.join(R2, "cfl_greycup_player_stats.csv"), low_memory=False)
    raw = len(g)
    g["col"] = (g.category.str.lower().str.replace(" ", "_") + "_" + g.stat.str.lower().str.replace("/", "_").str.replace(" ", "_").str.replace("%", "pct"))
    g = g[~g.col.str.contains("pct|avg|long|lng|rate|_pct", regex=True)]
    rows = []
    for (season, team, player), x in g.groupby(["season", "team", "player"]):
        d = dict(season=season, team=team, player=player)
        for col, v in zip(x.col, x.value):
            if "/" in str(v):
                a, b = xy(v)
                d[col + "_made"], d[col + "_att"] = a, b
            else:
                d[col] = pd.to_numeric(str(v).replace("%", ""), errors="coerce")
        rows.append(d)
    t = pd.DataFrame(rows)
    gdates = {2021: "2021-12-12", 2022: "2022-11-20", 2023: "2023-11-19", 2024: "2024-11-17", 2025: "2025-11-16", 2026: None}
    t["competition"] = "CFL Grey Cup (Wikipedia individual stats)"
    t["year"] = t.season
    t["games"] = 1
    t["source_player_id"] = t.player
    t["source_name"] = "Wikipedia Grey Cup articles (cfl_greycup_player_stats) - source_type=workaround"
    t["provenance"] = "american_football_r2/data/cfl_greycup_player_stats.csv long form pivoted; one game per year; stat names kept as printed per category; players identified by name only; " \
                      "percent/average/long columns not kept; calendar year taken from the season label (Grey Cup is played in Nov/Dec of that year)"
    t = t.drop(columns=["season"])
    head = ["competition", "year", "team", "source_player_id", "player", "games"]
    t = t[head + [c for c in t.columns if c not in head]].rename(columns={"player": "player_name_source"})
    p, sz = write_table(t, "cfl_greycup_player_year")
    info["cfl_greycup_player_year"] = dict(path=p, rows=len(t), bytes=sz, raw_rows=raw, undated_excluded=0, after_cutoff_excluded=0)


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    info = {}
    only = os.environ.get("ONLY")
    for name, fn in (("fox_nfl", build_fox), ("cfb", build_cfb), ("cfl", build_cfl), ("greycup", build_greycup)):
        if only and name not in only.split(","):
            continue
        print("building", name, flush=True)
        fn(info)
    path = os.path.join(OUT, "data", "_build_info.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(info)
    json.dump(old, open(path, "w"), indent=1, default=str)
    print(json.dumps(info, indent=1, default=str))


if __name__ == "__main__":
    main()
