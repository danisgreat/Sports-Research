"""Check (1): summed player points per team-game against the source's own team totals / final scores.

Usage: python3 -I check_team_totals.py [source ...]
Per team-game (game x team) the player points of ALL game-level rows in the date window 2021-01-01 .. 2026-12-09 are summed
(rows without a player identity are included, so the sum is what the box score itself says) and compared with
  ref1 = the source's team box total (or the team score on the box rows),
  ref2 = the final / header / line-score score of the game table.
Writes verify/points_vs_team_totals_by_competition_year.csv (+ _<source>_mismatches.csv.gz) and verify/team_totals_<source>.log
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


def window(df):
    return df[(df["game_date"] >= C.FIRST_DATE) & (df["game_date"] <= C.CUTOFF) & (df["game_date"] != "")]


def tg_gleague():
    pb = rc("gleague_player_box.csv.gz")
    ga = rc("gleague_games.csv")
    pb["pts"] = C.num(pb.pts)
    pb["game_date"] = C.dates_series(pb.game_date)
    pb = pb.merge(ga[["game_id", "season_type"]], on="game_id", how="left")
    t = pb.groupby(["game_id", "team_id"]).agg(pts_players=("pts", "sum"), n_players=("pts", "size"), minutes_sec=("min", lambda s: s.map(C.sec_mmss).sum()),
                                               game_date=("game_date", "first"), stage=("season_type", "first")).reset_index()
    tb = rc("gleague_team_box.csv.gz")[["game_id", "team_id", "pts"]]
    t = t.merge(tb.assign(ref1=C.num(tb.pts)).drop(columns="pts"), on=["game_id", "team_id"], how="left")
    ref2 = pd.concat([ga[["game_id", "home_team_id", "home_pts"]].set_axis(["game_id", "team_id", "ref2"], axis=1),
                      ga[["game_id", "visitor_team_id", "visitor_pts"]].set_axis(["game_id", "team_id", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2, on=["game_id", "team_id"], how="left")
    t["competition"] = "NBA G League"
    t["team"] = t.team_id
    return t, "team box PTS (boxscoretraditionalv2 TeamStats)", "game log / line-score points (gleague_games home_pts, visitor_pts)"


def tg_acb():
    pb = rc("acb_player_box.csv.gz")
    ga = rc("acb_games.csv")
    pb["points"] = C.num(pb.points)
    pb = pb.merge(ga[["match_id", "competition_id", "start_utc"]], on="match_id", how="left")
    pb["game_date"] = C.dates_series(pb.start_utc)
    t = pb.groupby(["match_id", "team_id"]).agg(pts_players=("points", "sum"), n_players=("points", "size"), minutes_sec=("play_time", lambda s: s.map(C.sec_mmss).sum()),
                                                game_date=("game_date", "first"), competition_id=("competition_id", "first")).reset_index()
    tb = rc("acb_team_box.csv")
    tb = tb[tb.row_kind == "total"][["match_id", "team_id", "points"]]
    t = t.merge(tb.assign(ref1=C.num(tb.points)).drop(columns="points"), on=["match_id", "team_id"], how="left")
    ref2 = pd.concat([ga[["match_id", "home_team_id", "home_score"]].set_axis(["match_id", "team_id", "ref2"], axis=1),
                      ga[["match_id", "away_team_id", "away_score"]].set_axis(["match_id", "team_id", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2, on=["match_id", "team_id"], how="left").rename(columns={"match_id": "game_id"})
    comp = {"1": "Liga Endesa (ACB)", "2": "Copa del Rey (ACB)", "3": "Supercopa (ACB)"}
    t["competition"] = t.competition_id.map(comp).fillna("ACB competition_id " + t.competition_id + " (name not given by the source)")
    t["stage"] = ""
    t["team"] = t.team_id
    return t, "box 'total' row points (acb_team_box)", "match header score (acb_games home_score, away_score)"


def tg_esake():
    pb = rc("esake_player_box.csv.gz")
    ga = rc("esake_games.csv")
    pb["points"] = C.num(pb.points)
    pb = pb.merge(ga[["game_id", "game_date", "phase_id"]], on="game_id", how="left")
    pb["game_date"] = C.dates_series(pb.game_date.fillna(""))
    t = pb.groupby(["game_id", "team_id"]).agg(pts_players=("points", "sum"), n_players=("points", "size"), minutes_sec=("minutes", lambda s: s.map(C.sec_hms).sum()),
                                               game_date=("game_date", "first"), phase_id=("phase_id", "first")).reset_index()
    tb = rc("esake_team_box.csv")
    tb = tb[tb.row_kind == "total"][["game_id", "team_id", "points"]]
    t = t.merge(tb.assign(ref1=C.num(tb.points)).drop(columns="points"), on=["game_id", "team_id"], how="left")
    ref2 = pd.concat([ga[["game_id", "home_team_id", "home_score"]].set_axis(["game_id", "team_id", "ref2"], axis=1),
                      ga[["game_id", "away_team_id", "away_score"]].set_axis(["game_id", "team_id", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2, on=["game_id", "team_id"], how="left")
    t["competition"] = "Greek Basket League (ESAKE)"
    t["stage"] = t.phase_id.map({"00000001": "Regular season (phase 1)", "00000002": "Playoffs (phase 2, 'B Phase')"})
    t["team"] = t.team_id
    return t, "box 'total' row points (esake_team_box)", "headline score on the round list page (esake_games home_score, away_score)"


def tg_nbl():
    pb = rc("nbl_player_box.csv")
    ga = rc("nbl_games.csv")
    gi = rc("nbl_game_info.csv")
    pb["pts"] = C.num(pb.pts)
    pb = pb.merge(ga[["game_id", "date", "home_team", "away_team", "home_pts", "away_pts"]], on="game_id", how="left").merge(gi[["game_id", "round_label"]], on="game_id", how="left")
    pb["game_date"] = C.dates_series(pb.date.fillna(""))
    t = pb.groupby(["game_id", "team"]).agg(pts_players=("pts", "sum"), n_players=("pts", "size"), minutes_sec=("minutes", lambda s: s.map(C.sec_decimal_minutes).sum()),
                                            game_date=("game_date", "first"), round_label=("round_label", "first")).reset_index()
    tb = rc("nbl_team_box.csv")[["game_id", "team", "pts"]]
    t = t.merge(tb.assign(ref1=C.num(tb.pts)).drop(columns="pts"), on=["game_id", "team"], how="left")
    ref2 = pd.concat([ga[["game_id", "home_team", "home_pts"]].set_axis(["game_id", "team", "ref2"], axis=1),
                      ga[["game_id", "away_team", "away_pts"]].set_axis(["game_id", "team", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2, on=["game_id", "team"], how="left")
    t["competition"] = "Australia NBL"
    lab = t.round_label.fillna("")
    t["stage"] = np.where(lab.str.startswith("Play-in"), "Play-in", np.where(lab.str.startswith(("Semi-final", "Grand Final")), "Finals series (semi-finals / grand final)",
                          np.where(lab.str.startswith("Round") | (lab == ""), "Regular season", lab)))
    return t, "team box PTS (nbl_team_box, fancrew)", "game table final score (nbl_games home_pts, away_pts)"


def _espn(pbfiles, tbfile, schedfile, comp, stagemap):
    pb = pd.concat([rc(f) for f in pbfiles], ignore_index=True)
    pb["points"] = C.num(pb.points)
    pb["game_date"] = C.dates_series(pb.game_date)
    t = pb.groupby(["game_id", "team_id"]).agg(pts_players=("points", "sum"), n_players=("points", "size"), minutes_sec=("minutes", lambda s: C.num(s).sum() * 60),
                                               game_date=("game_date", "first"), season_type=("season_type", "first"), team_score_on_row=("team_score", "first")).reset_index()
    tb = rc(tbfile)[["game_id", "team_id", "team_score"]]
    t = t.merge(tb.assign(ref1=C.num(tb.team_score)).drop(columns="team_score"), on=["game_id", "team_id"], how="left")
    sc = rc(schedfile)
    ref2 = pd.concat([sc[["game_id", "home_id", "home_score"]].set_axis(["game_id", "team_id", "ref2"], axis=1),
                      sc[["game_id", "away_id", "away_score"]].set_axis(["game_id", "team_id", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2.drop_duplicates(["game_id", "team_id"]), on=["game_id", "team_id"], how="left")
    t["competition"] = comp
    t["stage"] = t.season_type.map(stagemap).fillna("season_type " + t.season_type)
    t["team"] = t.team_id
    return t, "team_box team_score (ESPN team box)", "schedule final score (sdv_*_schedules home_score, away_score)"


def tg_espn_nba():
    return _espn(["sdv_nba_player_box.csv.gz"], "sdv_nba_team_box.csv.gz", "sdv_nba_schedules.csv.gz", "NBA", {"2": "Regular season", "3": "Postseason (playoffs)", "5": "Play-in"})


def tg_espn_wnba():
    return _espn(["sdv_wnba_player_box.csv.gz"], "sdv_wnba_team_box.csv", "sdv_wnba_schedules.csv.gz", "WNBA", {"2": "Regular season", "3": "Postseason (playoffs)"})


def tg_espn_mbb():
    return _espn(["sdv_mbb_player_box_part01.csv.gz", "sdv_mbb_player_box_part02.csv.gz"], "sdv_mbb_team_box.csv.gz", "sdv_mbb_schedules.csv.gz",
                 "NCAA Division I men's basketball (ESPN)", {"2": "Regular season", "3": "Postseason"})


def tg_ncaa_mbb():
    cols = ["game_date", "team", "player", "mins", "pts", "contest_id", "season"]
    pb = pd.concat([rc(f, usecols=cols) for f in ["sdv_ncaa_mbb_player_box_part01.csv.gz", "sdv_ncaa_mbb_player_box_part02.csv.gz"]], ignore_index=True)
    raw = C.read_parquet_gz(os.path.join(C.R2, "raw", "probe3", "nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz"))[cols]
    raw = raw.astype(object).where(raw.notna(), "").astype(str)
    raw["contest_id"] = raw.contest_id.str.replace(r"\.0$", "", regex=True)
    pb = pd.concat([pb, raw], ignore_index=True)
    pb["pts"] = C.num(pb.pts)
    pb["game_date"] = C.dates_series(pb.game_date)
    t = pb.groupby(["contest_id", "team"]).agg(pts_players=("pts", "sum"), n_players=("pts", "size"), minutes_sec=("mins", lambda s: C.num(s).sum() * 60),
                                               game_date=("game_date", "first")).reset_index().rename(columns={"contest_id": "game_id"})
    tb = rc("sdv_ncaa_mbb_team_box.csv.gz", usecols=["contest_id", "team", "pts"])
    tb = tb.assign(ref1=C.num(tb.pts)).drop(columns="pts").rename(columns={"contest_id": "game_id"}).drop_duplicates(["game_id", "team"])
    t = t.merge(tb, on=["game_id", "team"], how="left")
    sc = pd.concat([rc("sdv_ncaa_mbb_schedule.csv.gz"), C.read_parquet_gz(os.path.join(C.R2, "raw", "probe3", "nbastats_schedule_parquet_ncaa_mbb_schedule_2026.parquet.gz")).astype(str)], ignore_index=True)
    sc["contest_id"] = sc.contest_id.str.replace(r"\.0$", "", regex=True)
    for c in ["home_score", "away_score"]:
        sc[c] = sc[c].str.replace(r"\.0$", "", regex=True)
    ref2 = pd.concat([sc[["contest_id", "home", "home_score"]].set_axis(["game_id", "team", "ref2"], axis=1),
                      sc[["contest_id", "away", "away_score"]].set_axis(["game_id", "team", "ref2"], axis=1)])
    ref2["ref2"] = C.num(ref2.ref2)
    t = t.merge(ref2.drop_duplicates(["game_id", "team"]), on=["game_id", "team"], how="left")
    t["competition"] = "NCAA men's basketball (stats.ncaa.org)"
    t["stage"] = ""
    return t, "team_box pts (stats.ncaa.org team box)", "schedule final score (sdv_ncaa_mbb_schedule, + raw 2026 schedule)"


def tg_fox_nba():
    pb = C.read_csv(os.path.join(C.FOX, "player_game_stats.csv.gz"))
    ga = C.read_csv(os.path.join(C.FOX, "games.csv"))
    pb["pts"] = C.num(pb.PTS)
    pb = pb.merge(ga[["game_id", "date", "game_type", "home_abbr", "away_abbr", "home_score", "away_score"]].rename(columns={"date": "gdate"}), on="game_id", how="left")
    pb["game_date"] = C.dates_series(pb.gdate.fillna(pb.date))
    t = pb.groupby(["game_id", "team_abbr"]).agg(pts_players=("pts", "sum"), n_players=("pts", "size"), minutes_sec=("MIN", lambda s: C.num(s).sum() * 60),
                                                 game_date=("game_date", "first"), stage=("game_type", "first"), home_abbr=("home_abbr", "first"),
                                                 hs=("home_score", "first"), as_=("away_score", "first")).reset_index()
    t["ref1"] = np.where(t.team_abbr == t.home_abbr, C.num(t.hs), C.num(t.as_))
    t["ref2"] = np.nan
    t["competition"] = "NBA"
    t["team"] = t.team_abbr
    return t, "final score in games.csv (Fox game header)", "(none)"


TG = {"gleague": tg_gleague, "acb": tg_acb, "esake": tg_esake, "nbl": tg_nbl, "espn_nba": tg_espn_nba, "espn_wnba": tg_espn_wnba,
      "espn_mbb": tg_espn_mbb, "ncaa_mbb": tg_ncaa_mbb, "fox_nba": tg_fox_nba}


def summarise(src, t, r1name, r2name):
    t = window(t).copy()
    t["calendar_year"] = t.game_date.str[:4].astype(int)
    if "stage" not in t:
        t["stage"] = ""
    t["stage"] = t["stage"].fillna("")
    rows = []
    for (comp, stage, yr), d in t.groupby(["competition", "stage", "calendar_year"]):
        rec = dict(source=src, competition=comp, stage=stage, calendar_year=yr, team_games=len(d), game_count=d.game_id.nunique())
        for k, nm in (("ref1", r1name), ("ref2", r2name)):
            av = d[k].notna()
            m = av & (d.pts_players == d[k])
            rec[k + "_available"] = int(av.sum())
            rec[k + "_match"] = int(m.sum())
            rec[k + "_mismatch"] = int((av & ~m).sum())
            rec[k + "_match_rate"] = round(m.sum() / av.sum(), 4) if av.sum() else ""
            rec[k + "_basis"] = nm
        both = d.ref1.notna() & d.ref2.notna()
        rec["both_refs_agree_with_each_other"] = int((both & (d.ref1 == d.ref2)).sum())
        rec["both_refs_available"] = int(both.sum())
        rec["sum_player_points"] = int(d.pts_players.sum())
        rec["sum_ref1_points"] = int(d.ref1.sum()) if d.ref1.notna().any() else ""
        rows.append(rec)
    return pd.DataFrame(rows), t


def main(names):
    os.makedirs(C.VER, exist_ok=True)
    path = os.path.join(C.VER, "points_vs_team_totals_by_competition_year.csv")
    prev = pd.read_csv(path, dtype=str, keep_default_na=False) if os.path.exists(path) else pd.DataFrame()
    parts = []
    for src in names:
        t, r1, r2 = TG[src]()
        s, tw = summarise(src, t, r1, r2)
        parts.append(s)
        mm = tw[(tw.ref1.notna() & (tw.pts_players != tw.ref1)) | (tw.ref2.notna() & (tw.pts_players != tw.ref2))]
        keep = [c for c in ["game_id", "game_date", "competition", "stage", "team", "n_players", "pts_players", "ref1", "ref2"] if c in mm]
        mm[keep].sort_values(["game_date", "game_id"]).to_csv(os.path.join(C.VER, "points_mismatches_%s.csv.gz" % src), index=False)
        lines = ["source %s: team-games in window %d (games %d). ref1 = %s; ref2 = %s" % (src, len(tw), tw.game_id.nunique(), r1, r2)]
        for k in ("ref1", "ref2"):
            av = tw[k].notna().sum()
            m = (tw[k].notna() & (tw.pts_players == tw[k])).sum()
            lines.append("  %s: available %d, equal to summed player points %d, differ %d, match rate %s; team-games with no %s: %d" %
                         (k, av, m, av - m, ("%.4f" % (m / av)) if av else "n/a", k, len(tw) - av))
        mins = (tw.minutes_sec / 60.0)
        lines.append("  summed player minutes per team-game: median %.1f, p1 %.1f, p99 %.1f, max %.1f" % (mins.median(), mins.quantile(.01), mins.quantile(.99), mins.max()))
        lines.append("  mismatch rows written to verify/points_mismatches_%s.csv.gz: %d" % (src, len(mm)))
        with open(os.path.join(C.VER, "team_totals_%s.log" % src), "w") as fh:
            fh.write("\n".join(lines) + "\n")
        print("\n".join(lines), flush=True)
    new = pd.concat(parts, ignore_index=True)
    if len(prev):
        prev = prev[~prev.source.isin(names)]
        new = pd.concat([prev, new.astype(str)], ignore_index=True)
    new.sort_values(["source", "competition", "stage", "calendar_year"], kind="stable").to_csv(path, index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or list(TG))
