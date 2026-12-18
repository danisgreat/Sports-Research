"""Committed coverage summary of the improve_data tables (no per-game rows, no prices).

    OMP_NUM_THREADS=1 python3 -I coverage.py

Writes results/coverage_by_comp_year.csv, results/coverage_summary.csv, results/checks.csv, results/sources.csv.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

TB = F.PRIV / "tables"
RES = HERE / "results"
RES.mkdir(exist_ok=True)


def main():
    G = F.augmented_games()
    G["year"] = G.date.dt.year
    G = G[G.year >= 2013]
    lin = pd.read_parquet(TB / "lineups.parquet", columns=["gid", "starter", "src"])
    lg = lin[lin.starter == 1].groupby("gid").src.first()
    xg = pd.read_parquet(TB / "xg.parquet").set_index("gid").src
    rf = pd.read_parquet(TB / "referees.parquet").set_index("gid").src
    GF = F.load_game_features().set_index("gid")
    G["lineups"] = G.gid.map(lg)
    G["xg"] = G.gid.map(xg)
    G["referee"] = G.gid.map(rf)
    G["lu_feat"] = G.gid.map(GF.lu_att_h.notna() & GF.lu_att_a.notna()).fillna(False).astype(int)
    G["xg_feat"] = G.gid.map(GF.xg_tot.notna()).fillna(False).astype(int)
    agg = G.groupby(["comp", "year"]).agg(
        games=("gid", "size"),
        with_lineups=("lineups", lambda s: int(s.notna().sum())),
        lineup_feature=("lu_feat", "sum"),
        with_xg=("xg", lambda s: int(s.notna().sum())),
        xg_feature=("xg_feat", "sum"),
        with_referee=("referee", lambda s: int(s.notna().sum())),
        ht_games_table=("ht_src", lambda s: int((s == "games").sum())),
        ht_added=("ht_src", lambda s: int((s.notna() & (s != "games")).sum())),
        corners_games_table=("c_src", lambda s: int((s == "games").sum())),
        corners_added=("c_src", lambda s: int((s.notna() & (s != "games")).sum())),
    ).reset_index()
    agg["comp"] = agg.comp.str.replace("Soccer/", "", regex=False)
    keep = agg[(agg[["with_lineups", "with_xg", "with_referee", "ht_added", "corners_added"]].sum(1) > 0)]
    keep.to_csv(RES / "coverage_by_comp_year.csv", index=False)
    # summary by table and source
    rows = []
    for name, col in (("lineups (starting XI)", "lineups"), ("xG per match", "xg"), ("referee", "referee")):
        for src, n in G[col].value_counts().items():
            s = G[G[col] == src]
            rows.append(dict(table=name, source=src, games=int(n), first=str(s.date.min().date()),
                             last=str(s.date.max().date()), competitions=int(s.comp.nunique())))
    for name, col in (("half-time score added", "ht_src"), ("corners added", "c_src")):
        for src, n in G[col][G[col].notna() & (G[col] != "games")].value_counts().items():
            s = G[G[col] == src]
            rows.append(dict(table=name, source=src, games=int(n), first=str(s.date.min().date()),
                             last=str(s.date.max().date()), competitions=int(s.comp.nunique())))
    ex = pd.read_parquet(TB / "sched_extra.parquet")
    rows.append(dict(table="extra team-games for rest/congestion (not in games table)", source="tm", games=len(ex),
                     first=str(ex.date.min().date()), last=str(ex.date.max().date()), competitions=ex.comp.nunique()))
    for c in F.FEATURES:
        rows.append(dict(table="game feature (walk-forward)", source=c, games=int(GF[c].notna().sum())))
    pd.DataFrame(rows).to_csv(RES / "coverage_summary.csv", index=False)
    ch = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(TB / "checks_*.csv")))], ignore_index=True)
    ch.drop_duplicates(["source", "check"], keep="last").to_csv(RES / "checks.csv", index=False)
    commit = (F.PRIV / "repo_bulk/SOURCE_COMMIT.txt").read_text().strip()
    src = [
        ("tm", "Transfermarkt via dcaribou/transfermarkt-datasets mirror (CC0-1.0)", "workaround (mirror; transfermarkt.com blocks scripts)",
         "tm_games_1212, tm_game_lineups_1212_part01-04, tm_appearances_1212_part01-02, tm_game_events_1212_part01-02, tm_competitions_1212"),
        ("fotmob", "FotMob match pages www.fotmob.com/match/<id> (robots allow pages)", "original",
         "fotmob_matches, fotmob_team_stats, fotmob_lineups, fotmob_player_stats"),
        ("fbref", "FBref match results via JaseZiv/worldfootballR_data (archived, no licence file)", "workaround (mirror; fbref.com refused)",
         "worldfootballr_match_results"),
        ("pl_sdp", "Premier League match-centre feed (sdp-prem-prod...pulselive.com, keyless)", "original", "pl_sdp_matches, pl_sdp_team_stats"),
        ("jleague", "J.League Data Site data.j-league.or.jp", "original", "jleague_matches_1212"),
        ("bundesliga", "bundesliga.com (DFL)", "original", "bundesliga_matches_1212"),
        ("11v11", "www.11v11.com match pages (robots allowed)", "original", "m11_matches, m11x_matches, m11_goals, m11x_goals"),
        ("martj42", "martj42/international_results (CC0-1.0)", "original", "martj42_results, martj42_goalscorers"),
        ("brasileirao", "Brasileirao 2021-24 match statistics (bulk round two)", "original", "brasileirao_games, brasileirao_team_game_stats"),
        ("fdcouk", "football-data.co.uk Referee column (England/Scotland), joined by the best round", "original",
         "~/sports_private_data/.../soccer/best/referee_join.parquet"),
        ("wikipedia (probe)", "en.wikipedia.org 2016-17 FA Cup and EFL Trophy pages, 2 pages, 18 Dec 2026", "original",
         "raw/wiki (receipts_wiki_probe.csv); not parsed"),
    ]
    pd.DataFrame(src, columns=["src", "provider", "source_type", "tables"]).assign(
        copied_from=f"git branch origin/claude/dreamy-ramanujan-t028gt commit {commit}, research/bulk_stats/soccer_r2/data/ "
                    "(their RECEIPTS.csv.gz has per-file URL, time and sha256)").to_csv(RES / "sources.csv", index=False)
    print(pd.DataFrame(rows).to_string())


if __name__ == "__main__":
    main()
