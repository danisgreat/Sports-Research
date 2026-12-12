#!/usr/bin/env python3 -I
"""Checks 1-3 for the AFL player-year tables. Run after build_afl_player_year.py.
Writes data/coverage_by_competition_year.csv and verify_*.csv/.log in the afl folder."""
import os, csv, gzip, random, json
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
SRC = os.path.join(B, "afl_r2", "data")
CUTOFF = "2026-12-09"
log = open(os.path.join(OUT, "verify_afl.log"), "w")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    log.write(s + "\n")


def rd(name, **k):
    return pd.read_csv(os.path.join(SRC, name), low_memory=False, **k)


def outp(name):
    for ext in (".csv", ".csv.gz"):
        f = os.path.join(OUT, "data", name + ext)
        if os.path.exists(f):
            return pd.read_csv(f, low_memory=False)
    raise FileNotFoundError(name)


AFL_STATS = ["kicks", "marks", "handballs", "disposals", "goals", "behinds", "hit_outs", "tackles", "rebound_50s",
             "inside_50s", "clearances", "clangers", "frees_for", "frees_against", "brownlow_votes",
             "contested_possessions", "uncontested_possessions", "contested_marks", "marks_inside_50",
             "one_percenters", "bounces", "goal_assists"]
WAFL_STATS = ["kicks", "handballs", "disposals", "marks", "hitouts", "tackles", "inside_50s", "shepherds", "spoils",
              "smothers", "50m_penalties", "frees_for", "frees_against", "goals", "behinds",
              "contested_possessions", "uncontested_possessions", "contested_marks", "uncontested_marks",
              "clearances"]

# ------------------------------------------------------------------ CHECK 1
P("=== CHECK 1a: AFL Tables, per game x team: sum of player lines vs 'totals' row (blank = 0) ===")
ps = rd("afltables_player_stats.csv.gz")
gm = rd("afltables_games.csv")
tt = rd("afltables_team_totals.csv")
tt = tt[tt.row_type == "totals"]
ps[AFL_STATS] = ps[AFL_STATS].apply(pd.to_numeric, errors="coerce").fillna(0)
tt = tt.copy()
tt[AFL_STATS] = tt[AFL_STATS].apply(pd.to_numeric, errors="coerce").fillna(0)
s = ps.groupby(["game_code", "team"])[AFL_STATS].sum()
t = tt.set_index(["game_code", "team"])[AFL_STATS]
j = s.join(t, lsuffix="_p", rsuffix="_t", how="outer")
res = []
for c in AFL_STATS:
    j["d_" + c] = j[c + "_p"] - j[c + "_t"]
dcols = ["d_" + c for c in AFL_STATS]
j["any_diff"] = (j[dcols].abs().sum(axis=1) > 0)
j = j.reset_index()
j["season"] = j.game_code.map(gm.drop_duplicates("game_code").set_index("game_code")["season"])
rows = []
for y, g in j.groupby("season"):
    r = dict(competition="AFL", year=y, team_games=len(g), team_games_all_stats_equal=int((~g.any_diff).sum()),
             team_games_with_any_diff=int(g.any_diff.sum()))
    for c in AFL_STATS:
        r["diff_games_" + c] = int((g["d_" + c] != 0).sum())
        r["net_diff_" + c] = float(g["d_" + c].sum())
    rows.append(r)
c1 = pd.DataFrame(rows)
c1.to_csv(os.path.join(OUT, "verify_check1_afltables_game_team.csv"), index=False)
P(c1[["year", "team_games", "team_games_all_stats_equal", "team_games_with_any_diff"]].to_string(index=False))
nz = [(c, int(c1["diff_games_" + c].sum())) for c in AFL_STATS if c1["diff_games_" + c].sum() > 0]
P("stats with any game-team difference (stat, #team-games):", nz)
j[j.any_diff][["game_code", "team"] + dcols].to_csv(os.path.join(OUT, "verify_check1_afltables_discrepancies.csv"), index=False)

rb_ = rd("afltables_team_totals.csv")
rb_ = rb_[rb_.row_type == "rushed_behinds"].set_index(["game_code", "team"])["rushed_behinds"]
jj = j.set_index(["game_code", "team"]) if "game_code" in j.columns else j
jj = jj.assign(rushed_same_team=rb_.reindex(jj.index).fillna(0))
jj["opp_rushed"] = [rb_.get((gc, [x for x in jj.index.get_level_values(1)[jj.index.get_level_values(0) == gc] if x != tm][0]), 0) for gc, tm in jj.index]
P("Totals-row behinds minus player behinds equals the 'rushed behinds' recorded for the SAME team in", int((jj.d_behinds.abs() == jj.rushed_same_team).sum()), "of", len(jj),
  "team-games; for the OPPOSING team's rushed-behinds row in", int((jj.d_behinds.abs() == jj.opp_rushed).sum()))
P("=== CHECK 1b: AFL Tables, output player-year table summed per year vs sum of team 'totals' rows (by game date year) ===")
o = outp("afltables_player_year")
tt["year"] = tt.game_code.map(gm.drop_duplicates("game_code").set_index("game_code")["date"]).str[:4].astype(int)
ty = tt.groupby("year")[AFL_STATS].sum()
oy = o.groupby("year")[AFL_STATS].sum()
d = (oy - ty)
d.to_csv(os.path.join(OUT, "verify_check1_afltables_year_output_minus_totals.csv"))
P("output-minus-totals per year (non-zero columns only):")
P(d.loc[:, (d != 0).any()].to_string() if (d != 0).any().any() else "all zero")
P("games: output table sum of games per year vs 2 x games in afltables_games*23 =", o.groupby("year").games.sum().to_dict())

P("=== CHECK 1c: output games vs AFL Tables' own season player totals (s_GM) ===")
sp = rd("afltables_season_player_totals.csv.gz")
sp = sp[sp.table_kind == "team_players_totals"].copy()
sp["source_player_id"] = "../../" + sp.player_url
m = o.merge(sp[["season", "team", "source_player_id", "s_GM", "s_KI", "s_GL", "s_TK", "s_DI"]], on=["season", "team", "source_player_id"], how="outer", indicator=True)
P("merge:", m._merge.value_counts().to_dict(), "games==s_GM:", int((m.games == m.s_GM).sum()), "of", len(m))
for a, b in [("kicks", "s_KI"), ("goals", "s_GL"), ("tackles", "s_TK"), ("disposals", "s_DI")]:
    mm = m[m._merge == "both"]
    diff = mm[(mm[a].fillna(0) - pd.to_numeric(mm[b], errors="coerce").fillna(0)).abs() > 0.01]
    P(f"{a} vs AFL Tables season total {b}: differing player-team-seasons = {len(diff)} of {len(mm)}")

P("=== CHECK 1d: goals*6+behinds (players) vs final score; difference = rushed behinds (not credited to players) ===")
pg = ps.groupby(["game_code", "side"])[["goals", "behinds"]].sum().reset_index()
pg["pts"] = pg.goals * 6 + pg.behinds
sc = pd.concat([gm[["game_code", "season", "home_final_total", "home_final_g", "home_final_b"]].rename(columns=lambda c: c.replace("home_", "")).assign(side="home"),
                gm[["game_code", "season", "away_final_total", "away_final_g", "away_final_b"]].rename(columns=lambda c: c.replace("away_", "")).assign(side="away")])
mm = pg.merge(sc, on=["game_code", "side"])
mm["goal_diff"] = mm.goals - mm.final_g
mm["pts_diff"] = mm.pts - mm.final_total
mm["behind_diff"] = mm.behinds - mm.final_b
rb = mm.groupby("season").agg(team_games=("game_code", "size"), goals_equal=("goal_diff", lambda s: int((s == 0).sum())),
                              points_equal=("pts_diff", lambda s: int((s == 0).sum())),
                              behinds_differ=("behind_diff", lambda s: int((s != 0).sum())),
                              behind_diff_total=("behind_diff", "sum"), pts_diff_total=("pts_diff", "sum"))
rb.to_csv(os.path.join(OUT, "verify_check1_afltables_score.csv"))
P(rb.to_string())
P("(player behinds can differ from the score because AFL Tables credits rushed behinds to the team only; recorded as is.)")

P("=== CHECK 1e: WAFL 2026, per match x side: player sum vs team totals; goals/behinds vs quarter-4 score ===")
wp = rd("wafl2026_player_stats.csv")
wt = rd("wafl2026_team_totals.csv")
wm = rd("wafl2026_matches.csv")
wp[WAFL_STATS] = wp[WAFL_STATS].apply(pd.to_numeric, errors="coerce").fillna(0)
WT_STATS = [c for c in WAFL_STATS if c in wt.columns]
P("WAFL team totals table carries only these stats (others not comparable):", WT_STATS)
wt[WT_STATS] = wt[WT_STATS].apply(pd.to_numeric, errors="coerce").fillna(0)
s = wp.groupby(["match_id", "side"])[WT_STATS].sum()
t = wt.set_index(["match_id", "side"])[WT_STATS]
j = s.join(t, lsuffix="_p", rsuffix="_t", how="outer")
for c in WT_STATS:
    j["d_" + c] = j[c + "_p"] - j[c + "_t"]
dc = ["d_" + c for c in WT_STATS]
j["any_diff"] = j[dc].abs().sum(axis=1) > 0
P("team-matches:", len(j), "all stats equal:", int((~j.any_diff).sum()), "with diff:", int(j.any_diff.sum()))
P("stats with differences:", [(c, int((j["d_" + c] != 0).sum())) for c in WT_STATS if (j["d_" + c] != 0).any()])
j.reset_index()[j.reset_index().any_diff][["match_id", "side"] + dc].to_csv(os.path.join(OUT, "verify_check1_wafl2026_discrepancies.csv"), index=False)
j.reset_index().to_csv(os.path.join(OUT, "verify_check1_wafl2026_match_team.csv"), index=False)
wo = outp("wafl2026_player_year")
P("output-minus-team-totals, WAFL 2026 league season:", {c: float(wo[c].sum() - wt[c].sum()) for c in WT_STATS if wo[c].sum() != wt[c].sum()} or "all zero")
gg = wp.groupby(["match_id", "side"])[["goals", "behinds"]].sum().reset_index()
wm2 = wm.set_index("match_id")
gg["q4g"] = [wm2.loc[m, f"{sd}_4_goals"] for m, sd in zip(gg.match_id, gg.side)]
gg["q4b"] = [wm2.loc[m, f"{sd}_4_behinds"] for m, sd in zip(gg.match_id, gg.side)]
gg["q4t"] = [wm2.loc[m, f"{sd}_4_total"] for m, sd in zip(gg.match_id, gg.side)]
P("players' goals == match final goals:", int((gg.goals == gg.q4g).sum()), "of", len(gg),
  "; players' goals*6+behinds == match total:", int((gg.goals * 6 + gg.behinds == gg.q4t).sum()),
  "(source: quarter behinds can exceed team-total behinds; rushed behinds)")
gg.to_csv(os.path.join(OUT, "verify_check1_wafl2026_score.csv"), index=False)

# ------------------------------------------------------------------ CHECK 2
P("=== CHECK 2: 20 random player-rows per output table recomputed from raw game rows with the csv module ===")
random.seed(20261212)


def opencsv(path):
    return gzip.open(path, "rt", newline="") if path.endswith(".gz") else open(path, newline="")


def num(x):
    return float(x) if x not in ("", None) else 0.0


hand = []
g_dates = {}
with opencsv(os.path.join(SRC, "afltables_games.csv")) as f:
    for r in csv.DictReader(f):
        g_dates[r["game_code"]] = r["date"]
raw = list(csv.DictReader(opencsv(os.path.join(SRC, "afltables_player_stats.csv.gz"))))
for i in random.sample(range(len(o)), 20):
    r = o.iloc[i]
    sel = [x for x in raw if x["player_url"] == r.source_player_id and x["team"] == r.team and g_dates[x["game_code"]][:4] == str(r.year)]
    ok = len(sel) == r.games
    bad = []
    for c in AFL_STATS:
        v = sum(num(x[c]) for x in sel)
        if abs(v - r[c]) > 1e-9:
            ok = False
            bad.append((c, v, r[c]))
    ok = ok and sum(1 for x in sel if x["sub_flag"] == "on") == r.sub_on and sum(1 for x in sel if x["sub_flag"] == "off") == r.sub_off
    hand.append(dict(table="afltables_player_year", row=i, year=int(r.year), team=r.team, player=r.player_name_source, games=int(r.games), ok=ok, bad=bad))
raw = list(csv.DictReader(opencsv(os.path.join(SRC, "wafl2026_player_stats.csv"))))
wd = {r["match_id"]: r["start_datetime"][:10] for r in csv.DictReader(opencsv(os.path.join(SRC, "wafl2026_matches.csv")))}
for i in random.sample(range(len(wo)), 20):
    r = wo.iloc[i]
    sel = [x for x in raw if x["player_id"] == r.source_player_id and x["team_name"] == r.team and wd[x["match_id"]][:4] == str(r.year)]
    ok = len(sel) == r.games
    bad = []
    for c in WAFL_STATS:
        v = sum(num(x[c]) for x in sel)
        if abs(v - r[c]) > 1e-9:
            ok = False
            bad.append((c, v, r[c]))
    hand.append(dict(table="wafl2026_player_year", row=i, year=int(r.year), team=r.team, player=r.player_name_source, games=int(r.games), ok=ok, bad=bad))
h = pd.DataFrame(hand)
h.to_csv(os.path.join(OUT, "verify_check2_handcheck.csv"), index=False)
P(h.groupby("table").ok.agg(["sum", "count"]).to_string())
P("failures:", h[~h.ok].to_dict("records"))

# ------------------------------------------------------------------ CHECK 3 coverage
api = rd("aflapi_matches.csv.gz")
api["date"] = api.utc_start_time.str[:10]
api["year"] = api.date.str[:4].astype(int)
cov = []
for (comp, y), g in api.groupby(["competition_name", "year"]):
    gp = g[g.date <= CUTOFF]
    cov.append(dict(sport="AFL", competition=comp, year=y, matches_in_schedule_source=len(gp), schedule_source="aflapi.afl.com.au (aflapi_matches)",
                    matches_concluded=int((gp.status == "CONCLUDED").sum()), matches_after_cutoff_excluded=int((g.date > CUTOFF).sum()),
                    matches_with_player_stats=0, player_year_rows=0, player_table="", status="NO per-player data in any extracted source",
                    note="aflapi has no player stats; api.afl.com.au 403, footywire challenge-blocked"))
cov = pd.DataFrame(cov)
# AFL premiership has player stats
afl_m = rd("afltables_games.csv")
afl_m = afl_m[afl_m.date <= CUTOFF]
mask = cov.competition == "Toyota AFL Premiership"
for i in cov[mask].index:
    y = cov.at[i, "year"]
    cov.loc[i, "matches_with_player_stats"] = int((afl_m.season == y).sum() and ps[ps.season == y].game_code.nunique())
    cov.loc[i, "player_year_rows"] = int((o.year == y).sum())
    cov.loc[i, "player_table"] = "afltables_player_year"
    cov.loc[i, "status"] = "per-player stats (22 counting stats + games + sub on/off)"
    cov.loc[i, "note"] = "AFL Tables; squiggle_games is team-level only (no player data); crosschecked vs Totals rows"
mask = cov.competition == "WAFL Premiership"
for i in cov[mask].index:
    y = cov.at[i, "year"]
    if y == 2026:
        pass
    cov.loc[i, "note"] = "2021-25 results only (aflapi); no per-player stats; WAFL.com.au year selector is client-side"
# WAFL 2026 league (aflapi has 0 matches for 2026)
cov = pd.concat([cov, pd.DataFrame([dict(sport="AFL", competition="WAFL League", year=2026, matches_in_schedule_source=len(wm),
                 schedule_source="wafl.com.au match pages (wafl2026_matches); aflapi lists 0 WAFL 2026 matches", matches_concluded=int(wm.completed.sum()),
                 matches_after_cutoff_excluded=int((wm.start_datetime.str[:10] > CUTOFF).sum()), matches_with_player_stats=wp.match_id.nunique(),
                 player_year_rows=len(wo), player_table="wafl2026_player_year", status="per-player stats (20 counting stats + games)",
                 note="2026 League only; dates are UTC start; players sum to team totals")])], ignore_index=True)
cov = pd.concat([cov, pd.DataFrame([dict(sport="AFL", competition="AFLW (any source)", year="2021-2026", matches_in_schedule_source="",
                 schedule_source="aflapi (results)", matches_concluded="", matches_after_cutoff_excluded="", matches_with_player_stats=0, player_year_rows=0,
                 player_table="", status="NO per-player data", note="memory/README: AFLW per-game stats have no permitted source")])], ignore_index=True)
cov = cov.sort_values(["competition", "year"], key=lambda s: s.astype(str)).reset_index(drop=True)
cov.to_csv(os.path.join(OUT, "data", "coverage_by_competition_year.csv"), index=False)
P("=== CHECK 3: coverage rows:", len(cov), "; with player tables:", int((cov.player_year_rows.astype(float) > 0).sum()))
P(cov[cov.player_year_rows.astype(float) > 0][["competition", "year", "matches_in_schedule_source", "matches_with_player_stats", "player_year_rows"]].to_string(index=False))
log.close()
