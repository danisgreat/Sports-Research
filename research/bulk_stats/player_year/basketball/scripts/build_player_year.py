"""Build the basketball player x competition x stage x calendar year x team tables.

Usage:  python3 -I build_player_year.py [source ...]      (no argument = all sources)
Sources: gleague acb esake nbl espn_nba espn_wnba espn_mbb ncaa_mbb fox_nba
Offline: reads only tables already on disk (basketball_r2/data, fox_r2/data/nba) and, for ncaa_mbb 2026, one saved raw
file (basketball_r2/raw/probe3/..ncaa_mbb_player_box_2026.parquet.gz, the 2025-26 season missing from the extract).
Writes data/<source>_player_year(.csv|.csv.gz|_partNN.csv.gz) and logs/build_<source>.log. Nothing else is touched.
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd  # noqa: E402
from bbcommon import *  # noqa: E402,F401,F403
import bbcommon as C  # noqa: E402

ESPN_STATS = {"points": "points", "fgm": "field_goals_made", "fga": "field_goals_attempted",
              "fg3m": "three_point_field_goals_made", "fg3a": "three_point_field_goals_attempted",
              "ftm": "free_throws_made", "fta": "free_throws_attempted", "oreb": "offensive_rebounds",
              "dreb": "defensive_rebounds", "reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks",
              "tov": "turnovers", "pf": "fouls"}


def S(df, col):
    return df[col] if col in df else pd.Series([""] * len(df), index=df.index)


# ======================================================================= loaders
def load_gleague():
    pb = C.read_csv(os.path.join(C.R2D, "gleague_player_box.csv.gz"))
    ga = C.read_csv(os.path.join(C.R2D, "gleague_games.csv"))
    ga["_d"] = ga["game_date"]
    long = pd.concat([
        ga[["game_id", "home_team_id", "home_team_city", "home_team_nickname"]].set_axis(["game_id", "team_id", "city", "nick"], axis=1),
        ga[["game_id", "visitor_team_id", "visitor_team_city", "visitor_team_nickname"]].set_axis(["game_id", "team_id", "city", "nick"], axis=1)])
    long["team_name"] = (long["city"] + " " + long["nick"]).str.strip()
    df = pb.merge(ga[["game_id", "season", "season_type"]], on="game_id", how="left")
    df = df.merge(long[["game_id", "team_id", "team_name"]].drop_duplicates(["game_id", "team_id"]), on=["game_id", "team_id"], how="left")
    info = {"rows_without_game_row": int(df["season"].isna().sum())}
    info["minutes_unparsed_nonblank"] = int(((df["min"] != "") & df["min"].map(C.sec_mmss).isna()).sum())
    n = pd.DataFrame({
        "game_id": df.game_id, "game_date": C.dates_series(df.game_date), "season_label": df.season,
        "competition": "NBA G League", "stage": df.season_type.fillna("(game not in games table)"),
        "team_key": df.team_id, "team_id": df.team_id, "team_name": df.team_name.fillna(df.team_city + " " + df.team_abbreviation),
        "player_key": df.player_id, "player_id": df.player_id, "player_name": df.player_name,
        "sec": df["min"].map(C.sec_mmss), "started": df.start_position != "",
        "points": C.num(df.pts), "fgm": C.num(df.fgm), "fga": C.num(df.fga), "fg3m": C.num(df.fg3m), "fg3a": C.num(df.fg3a),
        "ftm": C.num(df.ftm), "fta": C.num(df.fta), "oreb": C.num(df.oreb), "dreb": C.num(df.dreb), "reb": C.num(df.reb),
        "ast": C.num(df.ast), "stl": C.num(df.stl), "blk": C.num(df.blk), "tov": C.num(df["to"]), "pf": C.num(df.pf),
        "plus_minus": C.num(df.plus_minus)})
    spec = dict(source="stats.gleague.nba.com", source_type="original", original_provider="NBA G League (stats.gleague.nba.com JSON)",
                mirror_repo="", licence="", source_tables="basketball_r2/data/gleague_player_box.csv.gz; gleague_games.csv",
                stats=["points", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"],
                has_starts=True, decimal_minutes=False, plus_minus_recorded=True,
                player_id_basis="source_player_id", minutes_note="MM.000000:SS strings, summed in seconds")
    return n, spec, info


def load_acb():
    pb = C.read_csv(os.path.join(C.R2D, "acb_player_box.csv.gz"))
    ga = C.read_csv(os.path.join(C.R2D, "acb_games.csv"))
    long = pd.concat([
        ga[["match_id", "home_team_id", "home_club_id", "home_team_name"]].set_axis(["match_id", "team_id", "club_id", "team_name"], axis=1),
        ga[["match_id", "away_team_id", "away_club_id", "away_team_name"]].set_axis(["match_id", "team_id", "club_id", "team_name"], axis=1)])
    df = pb.merge(ga[["match_id", "competition_id", "season", "start_utc"]], on="match_id", how="left")
    df = df.merge(long.drop_duplicates(["match_id", "team_id"]), on=["match_id", "team_id"], how="left")
    comp = {"1": "Liga Endesa (ACB)", "2": "Copa del Rey (ACB)", "3": "Supercopa (ACB)",
            "10": "ACB competition_id 10 (name not given by the source)", "134": "ACB competition_id 134 (name not given by the source)"}
    info = {"rows_without_game_row": int(df["season"].isna().sum()),
            "minutes_unparsed_nonblank": int(((df.play_time != "") & df.play_time.map(C.sec_mmss).isna()).sum())}
    # date = UTC date of start_utc as recorded; count games whose Europe/Madrid date differs
    try:
        import zoneinfo
        z = zoneinfo.ZoneInfo("Europe/Madrid")
        from datetime import datetime, timezone
        diff = 0
        for s in ga.start_utc.unique():
            if s:
                dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                diff += dt.astimezone(z).date().isoformat() != s[:10]
        info["games_whose_madrid_date_differs_from_utc_date"] = diff
    except Exception as e:  # pragma: no cover
        info["madrid_date_check"] = "not run: %s" % e
    n = pd.DataFrame({
        "game_id": df.match_id, "game_date": C.dates_series(df.start_utc), "season_label": df.season,
        "competition": df.competition_id.map(comp).fillna("ACB competition_id " + df.competition_id),
        "stage": "", "team_key": df.club_id, "team_id": df.club_id, "team_id_recorded": df.team_id, "team_name": df.team_name,
        "player_key": df.player_id, "player_id": df.player_id, "player_name": (df.first_name + " " + df.last_name).str.strip(),
        "sec": df.play_time.map(C.sec_mmss), "started": df.is_starter == "1",
        "points": C.num(df.points), "ftm": C.num(df.free_throws_made), "fta": C.num(df.free_throws_attempted),
        "fg2m": C.num(df.two_pointers_made), "fg2a": C.num(df.two_pointers_attempted),
        "fg3m": C.num(df.three_pointers_made), "fg3a": C.num(df.three_pointers_attempted),
        "ast": C.num(df.assists), "oreb": C.num(df.off_rebounds), "dreb": C.num(df.def_rebounds), "reb": C.num(df.total_rebounds),
        "stl": C.num(df.steals), "tov": C.num(df.turnovers), "blk": C.num(df.blocks), "blocks_received": C.num(df.received_blocks),
        "dunks": C.num(df.dunks), "pf": C.num(df.personal_fouls), "fouls_drawn": C.num(df.fouls_drawn),
        "plus_minus": C.num(df.plus_minus)})
    spec = dict(source="live.acb.com", source_type="original", original_provider="Liga ACB (live.acb.com game pages)",
                mirror_repo="", licence="", source_tables="basketball_r2/data/acb_player_box.csv.gz; acb_games.csv",
                stats=["points", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf",
                       "blocks_received", "dunks", "fouls_drawn"],
                has_starts=True, decimal_minutes=False, plus_minus_recorded=True, team_ids_recorded=True,
                player_id_basis="source_player_id", minutes_note="MM:SS strings, summed in seconds; team_id = club_id")
    return n, spec, info


def load_esake():
    pb = C.read_csv(os.path.join(C.R2D, "esake_player_box.csv.gz"))
    ga = C.read_csv(os.path.join(C.R2D, "esake_games.csv"))
    df = pb.merge(ga[["game_id", "game_date", "phase_id", "phase_name"]], on="game_id", how="left")
    info = {"rows_without_game_row": int(df["game_date"].isna().sum()),
            "minutes_unparsed_nonblank": int(((df.minutes != "") & df.minutes.map(C.sec_hms).isna()).sum())}
    stage = df.phase_id.map({"00000001": "Regular season (phase 1)", "00000002": "Playoffs (phase 2, 'B Phase')"}).fillna("phase " + df.phase_id.fillna("?"))
    n = pd.DataFrame({
        "game_id": df.game_id, "game_date": C.dates_series(df.game_date.fillna("")), "season_label": df.season,
        "competition": "Greek Basket League (ESAKE)", "stage": stage, "team_key": df.team_id, "team_id": df.team_id,
        "team_name": df.team_name, "player_key": df.player_id, "player_id": df.player_id,
        "player_name": (df.last_name + " " + df.first_name).str.strip(),
        "sec": df.minutes.map(C.sec_hms), "started": math.nan,
        "points": C.num(df.points), "fg2m": C.num(df.two_pt_made), "fg2a": C.num(df.two_pt_att), "fg3m": C.num(df.three_pt_made),
        "fg3a": C.num(df.three_pt_att), "ftm": C.num(df.ft_made), "fta": C.num(df.ft_att), "reb": C.num(df.rebounds),
        "dreb": C.num(df.def_rebounds), "oreb": C.num(df.off_rebounds), "ast": C.num(df.assists), "blk": C.num(df.blocks),
        "blocks_against": C.num(df.blocks_against), "fouls_f": C.num(df.fouls_f), "fouls_m": C.num(df.fouls_m),
        "stl": C.num(df.steals), "tov": C.num(df.turnovers), "plus_minus": math.nan})
    spec = dict(source="www.esake.gr", source_type="original", original_provider="ESAKE / Greek Basket League (esake.gr box pages)",
                mirror_repo="", licence="", source_tables="basketball_r2/data/esake_player_box.csv.gz; esake_games.csv",
                stats=["points", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov",
                       "blocks_against", "fouls_f", "fouls_m"],
                has_starts=False, decimal_minutes=False, plus_minus_recorded=False,
                player_id_basis="source_player_id", minutes_note="hh:mm:ss strings, summed in seconds")
    return n, spec, info


def nbl_stage(label):
    if label.startswith("Round") or label == "":
        return "Regular season"
    if label.startswith("Play-in"):
        return "Play-in"
    if label.startswith(("Semi-final", "Grand Final")):
        return "Finals series (semi-finals / grand final)"
    return label


def load_nbl():
    pb = C.read_csv(os.path.join(C.R2D, "nbl_player_box.csv"))
    ga = C.read_csv(os.path.join(C.R2D, "nbl_games.csv"))
    gi = C.read_csv(os.path.join(C.R2D, "nbl_game_info.csv"))
    df = pb.merge(ga[["game_id", "date"]], on="game_id", how="left").merge(gi[["game_id", "round_label"]], on="game_id", how="left")
    df["round_label"] = df["round_label"].fillna("")
    info = {"rows_without_game_row": int(df["date"].isna().sum()),
            "rows_with_blank_round_label_classed_regular_season": int((df.round_label == "").sum()),
            "rows_not_played_flag_but_nonzero_stat": int(((df.played != "True") & ((df.pts != "0") | (df.fga != "0") | (df.reb != "0") | (df.ast != "0") | (df.tov != "0") | (df.pf != "0"))).sum())}
    n = pd.DataFrame({
        "game_id": df.game_id, "game_date": C.dates_series(df.date.fillna("")), "season_label": df.season,
        "competition": "Australia NBL", "stage": df.round_label.map(nbl_stage), "team_key": df.team, "team_id": None,
        "team_name": df.team, "player_key": df.player, "player_id": None, "player_name": df.player,
        "sec": df.minutes.map(C.sec_decimal_minutes), "started": (df.starter == "True") & (df.played == "True"),
        "points": C.num(df.pts), "reb": C.num(df.reb), "oreb": C.num(df.oreb), "dreb": C.num(df.dreb), "ast": C.num(df.ast),
        "stl": C.num(df.stl), "blk": C.num(df.blk), "tov": C.num(df.tov), "pf": C.num(df.pf), "fgm": C.num(df.fgm),
        "fga": C.num(df.fga), "fg3m": C.num(df.tpm), "fg3a": C.num(df.tpa), "ftm": C.num(df.ftm), "fta": C.num(df.fta),
        "plus_minus": C.num(df.plus_minus)})
    spec = dict(source="www.fancrew.com.au", source_type="original_allowed", original_provider="NBL stats via fancrew (fancrew.com.au game pages)",
                mirror_repo="", licence="", source_tables="basketball_r2/data/nbl_player_box.csv; nbl_games.csv; nbl_game_info.csv",
                stats=["points", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"],
                has_starts=True, decimal_minutes=True, plus_minus_recorded=True,
                player_id_basis="none in source: player name string within team",
                minutes_note="decimal minutes as printed (2 dp), summed")
    return n, spec, info


def _espn(name, file_parts, competition, stagemap, mirror, plus_minus):
    df = pd.concat([C.read_csv(os.path.join(C.R2D, f)) for f in file_parts], ignore_index=True)
    info = {"rows_blank_athlete_id": int((df.athlete_id == "").sum()),
            "rows_blank_athlete_id_with_points": int(((df.athlete_id == "") & (C.num(df.points).fillna(0) > 0)).sum()),
            "game_date_differs_from_game_date_time_date": int((df.game_date != df.game_date_time.str[:10]).sum())}
    cols = {"game_id": df.game_id, "game_date": C.dates_series(df.game_date), "season_label": df.season,
            "competition": competition, "stage": df.season_type.map(stagemap).fillna("season_type " + df.season_type),
            "team_key": df.team_id, "team_id": df.team_id, "team_name": df.team_display_name,
            "player_key": df.athlete_id, "player_id": df.athlete_id, "player_name": df.athlete_display_name,
            "sec": C.num(df.minutes) * 60.0, "started": df.starter == "TRUE"}
    for o, s in ESPN_STATS.items():
        cols[o] = C.num(df[s])
    cols["plus_minus"] = C.num(df.plus_minus) if plus_minus else math.nan
    n = pd.DataFrame(cols)
    n = n[n.player_key != ""]
    spec = dict(source="sportsdataverse mirror of ESPN (" + mirror + ")", source_type="workaround", original_provider="ESPN",
                mirror_repo="sportsdataverse/" + mirror, licence="CC BY 4.0",
                source_tables="basketball_r2/data/" + "; ".join(file_parts),
                stats=list(ESPN_STATS), has_starts=True, decimal_minutes=True, plus_minus_recorded=plus_minus,
                player_id_basis="source_player_id", minutes_note="whole minutes as recorded, summed")
    return n, spec, info


def load_espn_nba():
    return _espn("nba", ["sdv_nba_player_box.csv.gz"], "NBA", {"2": "Regular season", "3": "Postseason (playoffs)", "5": "Play-in"}, "hoopR-nba-data", True)


def load_espn_wnba():
    return _espn("wnba", ["sdv_wnba_player_box.csv.gz"], "WNBA", {"2": "Regular season", "3": "Postseason (playoffs)"}, "wehoop-wnba-data", True)


def load_espn_mbb():
    return _espn("mbb", ["sdv_mbb_player_box_part01.csv.gz", "sdv_mbb_player_box_part02.csv.gz"], "NCAA Division I men's basketball (ESPN)",
                 {"2": "Regular season", "3": "Postseason"}, "hoopR-mbb-data", False)


NCAA_RAW_2026 = os.path.join(C.R2, "raw", "probe3", "nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz")
NCAA_COLS = ["game_date", "team", "player", "mins", "pts", "orb", "drb", "ast", "stl", "blk", "tov", "pf", "fgm", "fga",
             "tpm", "tpa", "ftm", "fta", "contest_id", "team_ncaa_team_id", "player_id", "season"]


def load_ncaa_mbb():
    parts = [C.read_csv(os.path.join(C.R2D, f), usecols=NCAA_COLS) for f in
             ["sdv_ncaa_mbb_player_box_part01.csv.gz", "sdv_ncaa_mbb_player_box_part02.csv.gz"]]
    ext = pd.concat(parts, ignore_index=True)
    raw = C.read_parquet_gz(NCAA_RAW_2026)[NCAA_COLS]
    raw = raw.astype(object).where(raw.notna(), "").astype(str)   # same string view as the CSV reader
    # floats such as 5.0 would print as '5.0': convert numerically later, ids need the integer text
    for c in ["contest_id", "team_ncaa_team_id", "player_id", "season"]:
        raw[c] = raw[c].str.replace(r"\.0$", "", regex=True)
    info = {"rows_from_extracted_tables": len(ext), "rows_from_raw_2026_file": len(raw)}
    df = pd.concat([ext, raw], ignore_index=True)
    # one person can carry two spellings of the name (trailing '.') under the same id and season: use the most frequent
    has = df.player_id != ""
    canon = (df[has].groupby(["team", "season", "player_id"])["player"].agg(lambda s: s.value_counts().idxmax()).rename("canon"))
    df = df.join(canon, on=["team", "season", "player_id"])
    df["canon"] = df["canon"].fillna(df["player"])
    df["pkey"] = df["canon"].str.strip().str.strip(".").str.upper()
    info["rows_unknown_team_placeholder_dropped"] = int((df.player == "UNKNOWN.TEAM").sum())
    info["points_in_unknown_team_placeholder_rows"] = float(C.num(df.loc[df.player == "UNKNOWN.TEAM", "pts"]).sum())
    info["rows_player_id_blank"] = int((df.player_id == "").sum())
    df = df[df.player != "UNKNOWN.TEAM"]
    n = pd.DataFrame({
        "game_id": df.contest_id, "game_date": C.dates_series(df.game_date), "season_label": df.season,
        "competition": "NCAA men's basketball (stats.ncaa.org)", "stage": "", "team_key": df.team, "team_id": df.team_ncaa_team_id.mask(df.team_ncaa_team_id == "", None),
        "team_name": df.team, "player_key": df.pkey, "player_id": df.player_id.mask(df.player_id == "", None), "player_name": df.player,
        "sec": C.num(df.mins) * 60.0, "started": math.nan,
        "points": C.num(df.pts), "oreb": C.num(df.orb), "dreb": C.num(df.drb), "ast": C.num(df.ast), "stl": C.num(df.stl),
        "blk": C.num(df.blk), "tov": C.num(df.tov), "pf": C.num(df.pf), "fgm": C.num(df.fgm), "fga": C.num(df.fga),
        "fg3m": C.num(df.tpm), "fg3a": C.num(df.tpa), "ftm": C.num(df.ftm), "fta": C.num(df.fta), "plus_minus": math.nan})
    spec = dict(source="sportsdataverse mirror of stats.ncaa.org (ncaa-mbb-hoops-data)", source_type="workaround",
                original_provider="NCAA (stats.ncaa.org)", mirror_repo="sportsdataverse/ncaa-mbb-hoops-data",
                licence="CC BY 4.0 (repo LICENSE, Attribution 4.0 International)",
                source_tables="basketball_r2/data/sdv_ncaa_mbb_player_box_part01/02.csv.gz (seasons 2021-2025, 2027); "
                              "basketball_r2/raw/probe3/nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz (season 2026, not in the extract)",
                stats=["points", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"],
                has_starts=False, decimal_minutes=True, plus_minus_recorded=False,
                player_id_basis="name string within team (source id is per team-season and blank in 7.6% of rows); ids kept in player_id",
                extra_key="player_key", minutes_note="decimal minutes (3 dp) as recorded, summed")
    return n, spec, info


def load_fox_nba():
    pb = C.read_csv(os.path.join(C.FOX, "player_game_stats.csv.gz"))
    ga = C.read_csv(os.path.join(C.FOX, "games.csv"))
    df = pb.merge(ga[["game_id", "game_type", "date"]].rename(columns={"date": "gdate"}), on="game_id", how="left")
    info = {"rows_without_game_row": int(df["game_type"].isna().sum()),
            "rows_date_in_box_differs_from_games_csv": int((df.date != df.gdate).sum())}

    def made(s, k):
        t = s.str.extract(r"^(\d+)-(\d+)$")
        return pd.to_numeric(t[k])
    n = pd.DataFrame({
        "game_id": df.game_id, "game_date": C.dates_series(df.gdate.fillna(df.date)), "season_label": df.season,
        "competition": "NBA", "stage": df.game_type.fillna(""), "team_key": df.team_abbr, "team_id": df.team_abbr,
        "team_name": df.team, "player_key": df.player_uri, "player_id": df.player_uri, "player_name": df.player,
        "sec": C.num(df.MIN) * 60.0, "started": df.starter == "Y",
        "points": C.num(df.PTS), "oreb": C.num(df.OFF), "dreb": C.num(df.DEF), "reb": C.num(df.REB), "ast": C.num(df.AST),
        "stl": C.num(df.STL), "blk": C.num(df.BLK), "tov": C.num(df.TO), "pf": C.num(df.PF),
        "fgm": made(df.FG, 0), "fga": made(df.FG, 1), "fg3m": made(df["3FG"], 0), "fg3a": made(df["3FG"], 1),
        "ftm": made(df.FT, 0), "fta": made(df.FT, 1), "plus_minus": math.nan})
    info["rows_blank_FG_and_points_gt0"] = int(((df.FG == "") & (C.num(df.PTS).fillna(0) > 0)).sum())
    spec = dict(source="www.foxsports.com", source_type="original", original_provider="Fox Sports (foxsports.com NBA box pages)",
                mirror_repo="", licence="", source_tables="fox_r2/data/nba/player_game_stats.csv.gz; games.csv",
                stats=["points", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"],
                has_starts=True, decimal_minutes=True, plus_minus_recorded=False,
                player_id_basis="source_player_id (Fox athlete uri)", minutes_note="whole minutes as recorded, summed")
    return n, spec, info


SOURCES = {"gleague": load_gleague, "acb": load_acb, "esake": load_esake, "nbl": load_nbl, "espn_nba": load_espn_nba,
           "espn_wnba": load_espn_wnba, "espn_mbb": load_espn_mbb, "ncaa_mbb": load_ncaa_mbb, "fox_nba": load_fox_nba}


# ======================================================================= build
def build(name):
    t0 = time.time()
    n, spec, info = SOURCES[name]()
    log = {"source_key": name, "rows_in_game_level_table": len(n)}
    log.update(info)
    # identity
    noid = (n["player_key"].isna()) | (n["player_key"].astype(str).str.strip() == "")
    log["rows_dropped_no_player_identity"] = int(noid.sum())
    n = n[~noid]
    # dates
    nodate = n["game_date"] == ""
    log["rows_dropped_no_date"] = int(nodate.sum())
    log["games_dropped_no_date"] = int(n.loc[nodate, "game_id"].nunique())
    n = n[~nodate]
    late = n["game_date"] > C.CUTOFF
    log["rows_dropped_after_cutoff_" + C.CUTOFF] = int(late.sum())
    log["games_dropped_after_cutoff"] = int(n.loc[late, "game_id"].nunique())
    n = n[~late]
    early = n["game_date"] < C.FIRST_DATE
    log["rows_dropped_before_" + C.FIRST_DATE] = int(early.sum())
    log["games_dropped_before_2021"] = int(n.loc[early, "game_id"].nunique())
    n = n[~early]
    log["rows_used"] = len(n)
    log["games_used"] = int(n["game_id"].nunique())
    log["duplicate_rows_same_game_team_player"] = int(n.duplicated(["game_id", "team_key", "player_key"]).sum())
    gi = n.groupby(["competition", "stage", "game_id"], dropna=False).agg(game_date=("game_date", "first"), player_rows=("player_key", "size"),
                                                                         player_points=("points", "sum")).reset_index()
    os.makedirs(C.LOGS, exist_ok=True)
    gi.to_csv(os.path.join(C.LOGS, "game_index_%s.csv.gz" % name), index=False)
    out = C.aggregate(n, spec)
    # ---- columns
    out.insert(0, "source", spec["source"])
    out.insert(1, "source_type", spec["source_type"])
    out.insert(2, "original_provider", spec["original_provider"])
    out.insert(3, "mirror_repo", spec["mirror_repo"])
    out.insert(4, "licence", spec["licence"])
    out.insert(5, "source_tables", spec["source_tables"])
    out["player_id_basis"] = spec["player_id_basis"]
    if "extra_key" not in spec:
        pass
    cols = ["source", "source_type", "original_provider", "mirror_repo", "licence", "source_tables", "competition", "stage",
            "calendar_year", "season_labels", "team_id", "team_name"]
    if spec.get("team_ids_recorded"):
        cols.append("team_ids_recorded")
    cols += ["player_id", "player_name"]
    if spec.get("extra_key") == "player_key":
        cols.append("player_key")
    cols += ["player_id_basis", "first_game_date", "last_game_date", "games_listed", "games_played"]
    if spec.get("has_starts"):
        cols.append("games_started")
    cols.append("minutes_total")
    if not spec.get("decimal_minutes"):
        cols.append("seconds_total")
    cols.append("minutes_missing_games")
    stats = [c for c in C.STAT_ORDER if c in spec["stats"]]
    cols += stats
    if spec["plus_minus_recorded"]:
        cols += ["plus_minus_total", "plus_minus_games"]
    int_cols = ["games_listed", "games_played", "games_started", "minutes_missing_games", "plus_minus_games", "seconds_total"] + stats + ["plus_minus_total"]
    out = C.fmt_int_cols(out, [c for c in int_cols if c in out])
    out["calendar_year"] = out["calendar_year"].astype(int)
    out["team_id"] = out["team_id"].fillna("")
    out = out[cols].sort_values(["competition", "stage", "calendar_year", "team_name", "player_name", "player_id"], kind="stable")
    written = C.write_table(out, name + "_player_year")
    log["output_rows"] = len(out)
    log["output_files"] = "; ".join("%s (%d bytes, %d rows)" % w for w in written)
    log["distinct_players_player_key"] = int(n["player_key"].nunique())
    log["rows_by_competition_year"] = {"%s|%d" % (a, y): int(c) for (a, y), c in out.groupby(["competition", "calendar_year"]).size().items()}
    log["minutes_note"] = spec["minutes_note"]
    log["seconds"] = round(time.time() - t0, 1)
    os.makedirs(C.LOGS, exist_ok=True)
    with open(os.path.join(C.LOGS, "build_%s.log" % name), "w") as fh:
        fh.write(json.dumps(log, indent=1, ensure_ascii=False, default=str) + "\n")
    print(name, "rows", len(out), "files", [w[0] for w in written], "%.0fs" % log["seconds"], flush=True)
    return log


if __name__ == "__main__":
    names = sys.argv[1:] or list(SOURCES)
    for nm in names:
        build(nm)
