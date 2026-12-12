"""data/coverage_by_competition_year.csv : one row per source table x competition x calendar year.

Usage: python3 -I build_coverage.py      (run after build_player_year.py and check_team_totals.py)
Rows for the nine player tables: games in the source's own game table (dated 2021-01-01 .. 2026-12-09) vs games that have
player rows, the size of the output table, and the points check. Rows for competitions with NO per-player data
(B.League, FIBA, Wikipedia-only) list the games the source holds. Games with no date and games after 2026-12-09 are
counted in their own columns and are not in any table.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import bbcommon as C  # noqa: E402

R2D = C.R2D


def rc(f, **kw):
    return C.read_csv(os.path.join(R2D, f), **kw)


# ------------------------------------------------------------------ game tables: game_id, game_date, competition, completed(bool)
def gt_gleague():
    g = rc("gleague_games.csv")
    return pd.DataFrame({"game_id": g.game_id, "game_date": C.dates_series(g.game_date), "competition": "NBA G League", "stage": g.season_type,
                         "completed": g.game_status_text.str.startswith("Final")})


def gt_acb():
    g = rc("acb_games.csv")
    comp = {"1": "Liga Endesa (ACB)", "2": "Copa del Rey (ACB)", "3": "Supercopa (ACB)"}
    return pd.DataFrame({"game_id": g.match_id, "game_date": C.dates_series(g.start_utc),
                         "competition": g.competition_id.map(comp).fillna("ACB competition_id " + g.competition_id + " (name not given by the source)"),
                         "stage": "", "completed": g.status == "FINALIZED"})


def gt_esake():
    g = rc("esake_games.csv")
    return pd.DataFrame({"game_id": g.game_id, "game_date": C.dates_series(g.game_date), "competition": "Greek Basket League (ESAKE)",
                         "stage": g.phase_id.map({"00000001": "Regular season (phase 1)", "00000002": "Playoffs (phase 2, 'B Phase')"}),
                         "completed": g.home_score != ""})


def nbl_stage(l):
    return "Play-in" if l.startswith("Play-in") else "Finals series (semi-finals / grand final)" if l.startswith(("Semi-final", "Grand Final")) else \
        "Regular season" if (l.startswith("Round") or l == "") else l


def gt_nbl():
    g = rc("nbl_games.csv")
    gi = rc("nbl_game_info.csv")[["game_id", "round_label"]]
    g = g.merge(gi, on="game_id", how="left")
    return pd.DataFrame({"game_id": g.game_id, "game_date": C.dates_series(g.date), "competition": "Australia NBL",
                         "stage": g.round_label.fillna("").map(nbl_stage), "completed": g.home_pts != ""})


def _sched(f, comp, stagemap):
    s = rc(f)
    return pd.DataFrame({"game_id": s.game_id, "game_date": C.dates_series(s.game_date), "competition": comp,
                         "stage": s.season_type.map(stagemap).fillna("season_type " + s.season_type),
                         "completed": s.status_type_completed == "TRUE"})


def gt_espn_nba():
    return _sched("sdv_nba_schedules.csv.gz", "NBA", {"2": "Regular season", "3": "Postseason (playoffs)", "5": "Play-in"})


def gt_espn_wnba():
    return _sched("sdv_wnba_schedules.csv.gz", "WNBA", {"2": "Regular season", "3": "Postseason (playoffs)"})


def gt_espn_mbb():
    return _sched("sdv_mbb_schedules.csv.gz", "NCAA Division I men's basketball (ESPN)", {"2": "Regular season", "3": "Postseason"})


def gt_ncaa_mbb():
    s = pd.concat([rc("sdv_ncaa_mbb_schedule.csv.gz"),
                   C.read_parquet_gz(os.path.join(C.R2, "raw", "probe3", "nbastats_schedule_parquet_ncaa_mbb_schedule_2026.parquet.gz")).astype(str)], ignore_index=True)
    gid = s.contest_id.str.replace(r"\.0$", "", regex=True)
    hs = s.home_score.str.replace(r"\.0$", "", regex=True)
    return pd.DataFrame({"game_id": gid, "game_date": C.dates_series(s.game_date), "competition": "NCAA men's basketball (stats.ncaa.org)", "stage": "",
                         "completed": ~hs.isin(["", "nan", "None"])})


def gt_fox_nba():
    g = C.read_csv(os.path.join(C.FOX, "games.csv"))
    return pd.DataFrame({"game_id": g.game_id, "game_date": C.dates_series(g.date), "competition": "NBA", "stage": g.game_type,
                         "completed": g.is_final == "True"})


TABLES = {  # source -> (game table loader, human source label, source_type)
    "gleague": (gt_gleague, "stats.gleague.nba.com", "original", "gleague_games.csv"),
    "acb": (gt_acb, "live.acb.com", "original", "acb_games.csv"),
    "esake": (gt_esake, "www.esake.gr", "original", "esake_games.csv"),
    "nbl": (gt_nbl, "www.fancrew.com.au", "original_allowed", "nbl_games.csv"),
    "espn_nba": (gt_espn_nba, "sportsdataverse mirror of ESPN (hoopR-nba-data)", "workaround", "sdv_nba_schedules.csv.gz"),
    "espn_wnba": (gt_espn_wnba, "sportsdataverse mirror of ESPN (wehoop-wnba-data)", "workaround", "sdv_wnba_schedules.csv.gz"),
    "espn_mbb": (gt_espn_mbb, "sportsdataverse mirror of ESPN (hoopR-mbb-data)", "workaround", "sdv_mbb_schedules.csv.gz"),
    "ncaa_mbb": (gt_ncaa_mbb, "sportsdataverse mirror of stats.ncaa.org", "workaround", "sdv_ncaa_mbb_schedule.csv.gz + raw 2026 schedule"),
    "fox_nba": (gt_fox_nba, "www.foxsports.com", "original", "fox_r2/data/nba/games.csv"),
}
NOTES = {
    "acb": "live.acb.com has no game pages before Feb 2024: 2021-22, 2022-23 and most of 2023-24 are not in the source tables (README of basketball_r2); box totals incomplete for competition 134",
    "gleague": "2026-27 Regular Season log was empty at fetch time (Showcase only); games 2052600175/6 (9 Dec 2026) have an empty box",
    "fox_nba": "Fox NBA box pages only exist for 2016-17 (73 games, outside the window), 2025-26 and 2026-27",
    "esake": "complete to 6 Dec 2026 (14 listed games after 9 Dec not in tables)",
    "nbl": "fancrew pages: 2021-22 starts 3 Dec 2021 (earlier games not listed)",
    "ncaa_mbb": "2025-26 season (label 2026) read from the saved raw file raw/probe3 (missing from the extracted table); player_id is per team-season and blank in 7.6% of rows",
    "espn_mbb": "ESPN box rows include roster players listed with did-not-play",
    "espn_nba": "season label = season end year; 2020-21 games before 2021-01-01 excluded",
    "espn_wnba": "", "espn_mbb_": "",
}


def out_stats(src):
    o = C.read_table(src + "_player_year")
    o["calendar_year"] = o.calendar_year.astype(int)
    o["points"] = pd.to_numeric(o["points"], errors="coerce")
    pk = "player_key" if "player_key" in o and o.player_key.ne("").any() else ("player_id" if o.player_id.ne("").any() else "player_name")
    if src == "nbl":
        pk = "player_name"
    o["_pk"] = o[pk]
    o["_tk"] = np.where(o.team_id != "", o.team_id, o.team_name) if src not in ("nbl", "ncaa_mbb") else o.team_name
    g = o.groupby(["competition", "calendar_year"])
    r = g.agg(output_rows=("points", "size"), distinct_players=("_pk", "nunique"), distinct_teams=("_tk", "nunique"),
              points_in_table=("points", "sum"), first_game_date=("first_game_date", "min"), last_game_date=("last_game_date", "max"),
              stages=("stage", lambda s: " | ".join(sorted(set(s)))), season_labels=("season_labels", lambda s: " | ".join(sorted(set(";".join(s).split(";"))))))
    return r.reset_index()


def player_rows(src):
    fn, label, stype, gtname = TABLES[src]
    gt = fn()
    gt["game_id"] = gt.game_id.astype(str)
    gi = pd.read_csv(os.path.join(C.LOGS, "game_index_%s.csv.gz" % src), dtype=str, keep_default_na=False)
    gi["calendar_year"] = gi.game_date.str[:4].astype(int)
    gi["player_rows"] = gi.player_rows.astype(int)
    gi["player_points"] = pd.to_numeric(gi.player_points, errors="coerce")
    nodate = gt[gt.game_date == ""]
    late = gt[(gt.game_date > C.CUTOFF)]
    win = gt[(gt.game_date != "") & (gt.game_date >= C.FIRST_DATE) & (gt.game_date <= C.CUTOFF)].copy()
    win["calendar_year"] = win.game_date.str[:4].astype(int)
    rows = []
    comps = sorted(set(gt.competition) | set(gi.competition))
    ostat = out_stats(src)
    chk = pd.read_csv(os.path.join(C.VER, "points_vs_team_totals_by_competition_year.csv"), dtype=str, keep_default_na=False)
    chk = chk[chk.source == src].copy()
    for c in ["team_games", "ref1_available", "ref1_match", "ref2_available", "ref2_match"]:
        chk[c] = pd.to_numeric(chk[c], errors="coerce").fillna(0)
    chk["calendar_year"] = chk.calendar_year.astype(int)
    chk = chk.groupby(["competition", "calendar_year"])[["team_games", "ref1_available", "ref1_match", "ref2_available", "ref2_match"]].sum().reset_index()
    years = sorted(set(gt.game_date.str[:4]) - {""})
    for comp in comps:
        gtc = gt[gt.competition == comp]
        allyrs = sorted(set(int(y) for y in set(gtc.game_date.str[:4]) - {""}) | set(gi[gi.competition == comp].calendar_year))
        yrs = [y for y in allyrs if y >= 2021]
        pre = gtc[(gtc.game_date != "") & (gtc.game_date < C.FIRST_DATE)]
        if len(pre):
            rows.append(dict(table=src + "_player_year", source=label, source_type=stype, competition=comp, calendar_year="(before 2021, out of scope)",
                             player_data="per-player box scores", game_table=gtname, games_in_game_table=len(pre), output_rows=0,
                             notes="games dated before 2021-01-01 are not in the table (not counted as gaps)"))
        for y in yrs:
            wy = win[(win.competition == comp) & (win.calendar_year == y)]
            wc = wy[wy.completed]
            gy = gi[(gi.competition == comp) & (gi.calendar_year == y)]
            ids_player = set(gy.game_id)
            ids_table = set(wc.game_id)
            late_y = late[(late.competition == comp) & (late.game_date.str[:4].astype(int) == y)]
            rec = dict(table=src + "_player_year", source=label, source_type=stype, competition=comp, calendar_year=y, player_data="per-player box scores",
                       game_table=gtname, games_in_game_table=len(wy), games_completed_in_game_table=len(wc),
                       games_with_player_rows=len(ids_player), completed_games_without_player_rows=len(ids_table - ids_player),
                       games_with_player_rows_not_in_game_table=len(ids_player - set(wy.game_id)),
                       player_game_rows=int(gy.player_rows.sum()), games_after_cutoff_excluded=len(late_y), games_without_date_excluded="")
            o = ostat[(ostat.competition == comp) & (ostat.calendar_year == y)]
            if len(o):
                o = o.iloc[0]
                rec.update(output_rows=int(o.output_rows), distinct_players=int(o.distinct_players), distinct_teams=int(o.distinct_teams),
                           points_in_table=int(o.points_in_table), first_game_date=o.first_game_date, last_game_date=o.last_game_date,
                           stages=o.stages, season_labels=o.season_labels)
            else:
                rec.update(output_rows=0)
            k = chk[(chk.competition == comp) & (chk.calendar_year == y)]
            if len(k):
                k = k.iloc[0]
                rec.update(team_games_points_checked=int(k.team_games), points_equal_team_box_or_header_ref1="%d/%d" % (k.ref1_match, k.ref1_available),
                           points_equal_final_score_ref2="%d/%d" % (k.ref2_match, k.ref2_available))
            rec["notes"] = NOTES.get(src, "")
            rows.append(rec)
    # games without a date, per competition
    for comp in comps:
        n = nodate[nodate.competition == comp]
        if len(n):
            rows.append(dict(table=src + "_player_year", source=label, source_type=stype, competition=comp, calendar_year="(no date)", player_data="per-player box scores",
                             game_table=gtname, games_without_date_excluded=len(n), output_rows=0, notes="games with no date are excluded from every table"))
    return rows


PRE = {}


def other_rows():
    rows = []

    def add(src, comp, fy, n_all, n_late, n_nodate, note, extra=""):
        rows.append(dict(table="(none)", source=src, source_type="original/reference", competition=comp, calendar_year=fy, player_data="NONE: " + extra,
                         game_table=src, games_in_game_table=n_all, games_after_cutoff_excluded=n_late, games_without_date_excluded=n_nodate, output_rows=0, notes=note))
    # B.League
    b = rc("bleague_games.csv")
    b["d"] = C.dates_series(b.date)
    b["comp"] = "B.League " + b.league_tier
    # FIBA
    f = rc("fiba_games.csv.gz")
    f["d"] = C.dates_series(f.game_date_time_local)
    f = f.drop_duplicates(["competition_id", "game_id"])
    f["comp"] = "FIBA " + f.competition_name
    w1 = rc("wiki_games.csv")
    w1["d"] = C.dates_series(w1.date)
    w1["comp"] = "Wikipedia: " + w1.competition
    w2 = rc("wiki_games_other_comps.csv")
    w2["d"] = C.dates_series(w2.date)
    w2["comp"] = "Wikipedia: " + w2.competition
    w3 = rc("wiki_grid_results.csv")
    w3["d"] = ""
    w3["comp"] = "Wikipedia grid: " + w3.competition
    for name, df, note, extra in [
        ("bleague_games.csv", b, "Japan B.League: scores, arena, tier only; box scores are JavaScript-drawn and were not saved", "results only"),
        ("fiba_games.csv.gz", f, "FIBA events: scores, venue, spectators only; no box scores in the pages", "results only"),
        ("wiki_games.csv", w1, "Wikipedia game boxes: quarter scores, top scorer / rebounder / assister text only", "wiki-only (top-performer text, not per-player tables)"),
        ("wiki_games_other_comps.csv", w2, "Wikipedia game boxes (competitions parse_wiki.py does not know)", "wiki-only"),
        ("wiki_grid_results.csv", w3, "Wikipedia results grid: final score only, no game date in the source", "wiki-only"),
    ]:
        for comp, g in df.groupby("comp"):
            nd = int((g.d == "").sum())
            win = g[(g.d != "") & (g.d >= C.FIRST_DATE) & (g.d <= C.CUTOFF)]
            late = g[g.d > C.CUTOFF]
            wy = win.d.str[:4].astype(int).value_counts().to_dict()
            ly = late.d.str[:4].astype(int).value_counts().to_dict()
            for y in sorted(set(wy) | set(ly)):
                add(name, comp, y, int(wy.get(y, 0)), int(ly.get(y, 0)), "", note, extra)
            if nd:
                add(name, comp, "(no date)", "", "", nd, note + " | games with no date are not assigned to a year", extra)
            early = int(((g.d != "") & (g.d < C.FIRST_DATE)).sum())
            PRE[name] = PRE.get(name, 0) + early
    return rows


def main():
    rows = []
    for s in TABLES:
        rows += player_rows(s)
    rows += other_rows()
    cov = pd.DataFrame(rows)
    print("games dated before 2021 not listed for the no-player sources:", PRE)
    front = ["table", "source", "source_type", "competition", "calendar_year", "player_data", "game_table", "games_in_game_table",
             "games_completed_in_game_table", "games_with_player_rows", "completed_games_without_player_rows",
             "games_with_player_rows_not_in_game_table", "player_game_rows", "output_rows", "distinct_players", "distinct_teams",
             "points_in_table", "first_game_date", "last_game_date", "stages", "season_labels", "team_games_points_checked",
             "points_equal_team_box_or_header_ref1", "points_equal_final_score_ref2", "games_after_cutoff_excluded", "games_without_date_excluded", "notes"]
    cov = cov[front]
    cov["_y"] = pd.to_numeric(cov.calendar_year, errors="coerce").fillna(9999)
    cov = cov.sort_values(["table", "competition", "_y"], kind="stable").drop(columns="_y")
    w = C.write_table(cov, "coverage_by_competition_year")
    print(w, len(cov))


if __name__ == "__main__":
    main()
