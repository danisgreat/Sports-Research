#!/usr/bin/env python3 -I
"""Checks 1-3 for the rugby league player-year tables (run after build_rl_player_year.py)."""
import os, csv, gzip, random, re
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
SRC = os.path.join(B, "rugby_league", "data")
CUTOFF = "2026-12-09"
log = open(os.path.join(OUT, "verify_rl.log"), "w")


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


exec(open(os.path.join(HERE, "build_rl_player_year.py")).read().split("def write_table")[0].split("CUTOFF =")[1].split("\n", 1)[1])  # NRL_STATS, RLP_STATS, SL_STATS

# ================================================================ CHECK 1 NRL.com
P("=== CHECK 1a: NRL.com, per team-match: player sums vs final score / team scoring / team stats ===")
n = rd("nrlcom_player_match_stats.csv")
m = rd("nrlcom_matches.csv")
for c in NRL_STATS:
    n[c] = pd.to_numeric(n[c], errors="coerce").fillna(0)
s = n.groupby(["nrl_match_id", "side"])[NRL_STATS].sum().reset_index()
mm = m.set_index("nrl_match_id")
s["score"] = [mm.at[i, f"{sd}_score"] for i, sd in zip(s.nrl_match_id, s.side)]
s["competition"] = s.nrl_match_id.map(mm.competition)
s["season"] = s.nrl_match_id.map(mm.season)
s["year"] = s.nrl_match_id.map(mm.kickoff_utc.str[:4]).astype(int)
sc = rd("nrlcom_team_scoring.csv.gz")
sc = sc[sc.section == "scoring"]
made = sc.pivot_table(index=["nrl_match_id", "side"], columns="item", values="made", aggfunc="first").reset_index()
att = sc.pivot_table(index=["nrl_match_id", "side"], columns="item", values="attempts", aggfunc="first").reset_index()
s = s.merge(made[["nrl_match_id", "side", "tries", "conversions", "penaltyGoals", "fieldGoals", "onePointFieldGoals", "twoPointFieldGoals"]].rename(
    columns=lambda c: c if c in ("nrl_match_id", "side") else "t_" + c), on=["nrl_match_id", "side"], how="left")
s["pts_diff_vs_score"] = s.points - s.score
s["tries_diff"] = s.tries - s.t_tries.fillna(0)
s["conv_diff"] = s.conversions - s.t_conversions.fillna(0)
s["pen_goal_diff"] = s.penaltyGoals - s.t_penaltyGoals.fillna(0)
s["fg1_diff"] = s.onePointFieldGoals - s.t_onePointFieldGoals.fillna(0)
s["fg2_diff"] = s.twoPointFieldGoals - s.t_twoPointFieldGoals.fillna(0)
rows = []
for (c, y), g in s.groupby(["competition", "year"]):
    rows.append(dict(competition=c, year=y, team_matches=len(g), points_eq_score=int((g.pts_diff_vs_score == 0).sum()),
                     tries_eq_team_tries=int((g.tries_diff == 0).sum()), conversions_eq=int((g.conv_diff == 0).sum()),
                     penalty_goals_eq=int((g.pen_goal_diff == 0).sum()), fg1_eq=int((g.fg1_diff == 0).sum()), fg2_eq=int((g.fg2_diff == 0).sum()),
                     points_sum_players=float(g.points.sum()), score_sum=float(g.score.sum())))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_nrlcom_score_by_comp_year.csv"), index=False)
P(r.to_string(index=False))
s[(s.pts_diff_vs_score != 0) | (s.tries_diff != 0)][["nrl_match_id", "side", "competition", "season", "points", "score", "tries", "t_tries"]].to_csv(
    os.path.join(OUT, "verify_check1_nrlcom_score_discrepancies.csv"), index=False)
P("team-matches with points != score or tries != team tries:", int(((s.pts_diff_vs_score != 0) | (s.tries_diff != 0)).sum()), "of", len(s))

P("--- NRL.com player sums vs nrlcom_team_match_stats (long form), per stat: team-matches equal / compared ---")
tm = rd("nrlcom_team_match_stats.csv")
MAP = {"All Run Metres": "allRunMetres", "All Runs": "allRuns", "Kick Return Metres": "kickReturnMetres", "Line Breaks": "lineBreaks",
       "Post Contact Metres": "postContactMetres", "Tackle Breaks": "tackleBreaks", "Ineffective Tackles": "ineffectiveTackles",
       "Intercepts": "intercepts", "Missed Tackles": "missedTackles", "Tackles Made": "tacklesMade", "Bombs": "bombKicks",
       "Forced Drop Outs": "forcedDropOutKicks", "Grubbers": "grubberKicks", "Kicking Metres": "kickMetres", "Kicks": "kicks",
       "Errors": "errors", "Inside 10 Metres": "offsideWithinTenMetres", "On Reports": "onReport", "Penalties Conceded": "penalties",
       "Ruck Infringements": "ruckInfringements", "Send Offs": "sendOffs", "Sin Bins": "sinBins", "Dummy Passes": "dummyPasses",
       "Offloads": "offloads", "Receipts": "receipts", "Total Passes": "passes"}
tm = tm[tm.stat.isin(MAP)]
tw = tm.pivot_table(index=["nrl_match_id", "side"], columns="stat", values="value", aggfunc="first").reset_index()
j = s.merge(tw, on=["nrl_match_id", "side"], how="inner", suffixes=("", "_team"))
rows = []
for stat, col in MAP.items():
    if stat not in j.columns:
        continue
    jj = j[j[stat].notna()]
    d = jj[col] - jj[stat]
    rows.append(dict(team_stat=stat, player_col=col, compared=len(jj), equal=int((d == 0).sum()), differ=int((d != 0).sum()),
                     net_player_minus_team=float(d.sum())))
r2 = pd.DataFrame(rows)
r2.to_csv(os.path.join(OUT, "verify_check1_nrlcom_team_stats.csv"), index=False)
P(r2.to_string(index=False))

P("=== CHECK 1b: output nrlcom_player_year summed per competition-year == sum of the game-level rows ===")
o = outp("nrlcom_player_year")
chk = o.groupby(["competition", "year"])[["tries", "points", "tacklesMade", "allRunMetres", "minutesPlayed"]].sum()
ref = s.groupby(["competition", "year"])[["tries", "points", "tacklesMade", "allRunMetres", "minutesPlayed"]].sum()
dd = chk - ref
P("output minus game-level sums, max abs:", float(dd.abs().max().max()))

# ================================================================ RLP
P("=== CHECK 1c: RLP player scoring (tries 4, goals 2, FG 1, FG-2 2) vs team score, per competition-year ===")
r = rd("player_game_stats.csv")
g = rd("games.csv").drop_duplicates("match_id")
for c in ["tries", "goals", "field_goals", "field_goals_2pt"]:
    r[c] = pd.to_numeric(r[c], errors="coerce").fillna(0)
r = r[r.match_id.isin(g[g.status == "Completed"].match_id)]
ps = r.groupby(["match_id", "side"])[["tries", "goals", "field_goals", "field_goals_2pt"]].sum().reset_index()
ps["pts"] = ps.tries * 4 + ps.goals * 2 + ps.field_goals + ps.field_goals_2pt * 2
gi = g.set_index("match_id")
ps["score"] = [gi.at[i, f"{sd}_score"] for i, sd in zip(ps.match_id, ps.side)]
ps["competition"] = ps.match_id.map(gi.competition)
ps["date"] = ps.match_id.map(gi.date)
ps["year"] = ps.date.str[:4]
ps["diff"] = ps.pts - ps.score
rows = []
for (c, y), x in ps.groupby(["competition", "year"], dropna=False):
    rows.append(dict(competition=c, year=y, team_matches=len(x), points_eq_score=int((x["diff"] == 0).sum()),
                     pct_equal=round(100 * (x["diff"] == 0).mean(), 1), sum_diff=float(x["diff"].sum())))
r3 = pd.DataFrame(rows)
r3.to_csv(os.path.join(OUT, "verify_check1_rlp_score_by_comp_year.csv"), index=False)
P(r3.to_string(index=False))
ps[ps["diff"] != 0].to_csv(os.path.join(OUT, "verify_check1_rlp_score_discrepancies.csv"), index=False)
P("RLP team-matches where players' scoring != score:", int((ps["diff"] != 0).sum()), "of", len(ps), "(penalty tries / scoresheet gaps; recorded as is)")
ro = outp("rlp_player_year")
dated = ps[ps.date.notna() & (ps.date <= CUTOFF)]
P("RLP output tries total", float(ro.tries.sum()), "vs game-level (dated, <=cutoff, completed)", float(dated.tries.sum()))

# ================================================================ SL
P("=== CHECK 1d: Super League, player table tries/goals vs match-page header lists (try scorers, goal kickers) ===")
sl = rd("superleague_player_stats.csv.gz", dtype=str)
slm = rd("superleague_matches.csv", dtype=str).set_index("report_id")
for c in ["tries", "goals", "drop_goals"]:
    sl[c] = pd.to_numeric(sl[c].replace("-", 0), errors="coerce").fillna(0)
sl["name"] = (sl.first_name.fillna("") + " " + sl.last_name.fillna("")).str.strip()
sl = sl.drop_duplicates(["report_id", "side", "name"])
a = sl.groupby(["report_id", "side"]).agg(rows=("name", "size"), tries=("tries", "sum"), goals=("goals", "sum")).reset_index()


def cnt(txt):
    if not isinstance(txt, str) or not txt.strip():
        return 0
    t = 0
    for part in txt.split(";"):
        mm_ = re.search(r"x(\d+)\s*$", part.strip())
        t += int(mm_.group(1)) if mm_ else 1
    return t


a["hdr_tries"] = [cnt(slm.at[i, f"{sd}_try_scorers"]) for i, sd in zip(a.report_id, a.side)]
a["hdr_goals"] = [cnt(slm.at[i, f"{sd}_goal_kickers"]) for i, sd in zip(a.report_id, a.side)]
a["season"] = a.report_id.map(slm.season)
a["complete_rows"] = a.rows >= 17
rows = []
for sea, x in a.groupby("season"):
    xc = x[x.complete_rows]
    rows.append(dict(season=sea, team_matches_with_rows=len(x), tries_eq_header_all=int((x.tries == x.hdr_tries).sum()),
                     team_matches_with_17plus_rows=len(xc), tries_eq_header_when_17plus=int((xc.tries == xc.hdr_tries).sum()),
                     goals_eq_header_when_17plus=int((xc.goals == xc.hdr_goals).sum())))
r4 = pd.DataFrame(rows)
r4.to_csv(os.path.join(OUT, "verify_check1_superleague_header.csv"), index=False)
P(r4.to_string(index=False))
P("(Super League per-player table is partial in the source: sums are lower bounds, not season totals.)")
so = outp("superleague_player_year")
P("SL output tries total", float(so.tries.sum()), "vs game-level", float(a.tries.sum()))

# ================================================================ CHECK 2
P("=== CHECK 2: 20 random player-rows per output table recomputed from raw rows with the csv module ===")
random.seed(20261212)


def opencsv(path):
    return gzip.open(path, "rt", newline="") if path.endswith(".gz") else open(path, newline="")


def f(x):
    x = (x or "").strip()
    return 0.0 if x in ("", "-") else float(x)


hand = []
dates = {r_["nrl_match_id"]: r_["kickoff_utc"][:10] for r_ in csv.DictReader(opencsv(os.path.join(SRC, "nrlcom_matches.csv")))}
raw = list(csv.DictReader(opencsv(os.path.join(SRC, "nrlcom_player_match_stats.csv"))))
for i in random.sample(range(len(o)), 20):
    x = o.iloc[i]
    sel = [q for q in raw if q["player_id"] == str(x.source_player_id) and q["team"] == x.team and q["competition"] == x.competition
           and dates[q["nrl_match_id"]][:4] == str(x.year)]
    bad = [(c, sum(f(q[c]) for q in sel), x[c]) for c in NRL_STATS if abs(sum(f(q[c]) for q in sel) - x[c]) > 1e-9]
    ok = len(sel) == x.games and not bad
    hand.append(dict(table="nrlcom_player_year", comp=x.competition, year=int(x.year), team=x.team, player=x.player_name_source, games=int(x.games), ok=ok, bad=bad))
gd = {r_["match_id"]: (r_["date"], r_["status"]) for r_ in csv.DictReader(opencsv(os.path.join(SRC, "games.csv")))}
raw = list(csv.DictReader(opencsv(os.path.join(SRC, "player_game_stats.csv"))))
for i in random.sample(range(len(ro)), 20):
    x = ro.iloc[i]
    sel = [q for q in raw if q["player_id"] == str(x.source_player_id) and q["team"] == x.team and q["competition"] == x.competition
           and gd[q["match_id"]][1] == "Completed" and gd[q["match_id"]][0][:4] == str(x.year)]
    bad = [(c, sum(f(q[c]) for q in sel), x[c]) for c in RLP_STATS if abs(sum(f(q[c]) for q in sel) - x[c]) > 1e-9]
    ok = len(sel) == x.games and not bad
    hand.append(dict(table="rlp_player_year", comp=x.competition, year=int(x.year), team=x.team, player=x.player_name_source, games=int(x.games), ok=ok, bad=bad))
sd = {r_["report_id"]: r_["date"] for r_ in csv.DictReader(opencsv(os.path.join(SRC, "superleague_matches.csv")))}
raw = list(csv.DictReader(opencsv(os.path.join(SRC, "superleague_player_stats.csv.gz"))))
for i in random.sample(range(len(so)), 20):
    x = so.iloc[i]
    sel, seen = [], set()
    for q in raw:
        nm = (q["first_name"] + " " + q["last_name"]).strip()
        if nm == x.player_name_source and q["team"] == x.team and sd[q["report_id"]][:4] == str(x.year):
            k = (q["report_id"], q["side"], nm)
            if k not in seen:
                seen.add(k)
                sel.append(q)
    bad = [(c, sum(f(q[c]) for q in sel), x[c]) for c in SL_STATS if abs(sum(f(q[c]) for q in sel) - x[c]) > 1e-9]
    ok = len(sel) == x.games_with_stats_row and not bad
    hand.append(dict(table="superleague_player_year", comp="Super League", year=int(x.year), team=x.team, player=x.player_name_source, games=int(x.games_with_stats_row), ok=ok, bad=bad))
h = pd.DataFrame(hand)
h.to_csv(os.path.join(OUT, "verify_check2_handcheck.csv"), index=False)
P(h.groupby("table").ok.agg(["sum", "count"]).to_string())
P("failures:", h[~h.ok].to_dict("records"))

# ================================================================ CHECK 3 coverage
P("=== CHECK 3: coverage ===")
g2 = g.copy()
g2["year"] = g2.date.str[:4]
rowsC = []
rlp_matches_with_players = set(rd("player_game_stats.csv", usecols=["match_id"]).match_id)
nm_ = m.copy()
nm_["year"] = nm_.kickoff_utc.str[:4]
nstat_matches = set(n.nrl_match_id)
slm2 = slm.reset_index()
slm2["year"] = slm2.date.str[:4]
sl_with = set(sl.report_id)
sl_full = set(a[a.rows >= 17].groupby("report_id").size().loc[lambda x: x == 2].index)
rlp_o = ro.groupby(["competition", "year"]).size()
nrl_o = o.groupby(["competition", "year"]).size()
for (c, y), x in g2.groupby(["competition", "year"], dropna=False):
    comp = x[(x.status == "Completed") & (x.date <= CUTOFF)]
    rowsC.append(dict(sport="Rugby league", competition=c, year=y, source="rugbyleagueproject.org (rlp_player_year)",
                      matches_in_source=len(comp), matches_with_player_rows=int(comp.match_id.isin(rlp_matches_with_players).sum()),
                      player_year_rows=int(rlp_o.get((c, int(y)), 0)),
                      stats_available="games, tries, goals, goal attempts, field goals (1pt/2pt), sin bins, send offs (no minutes, tackles, runs)",
                      note=("Completed matches with a date only; " + str(int((x.status != "Completed").sum())) + " non-completed (postponed/cancelled/forfeit) and " + str(int(x.date.isna().sum())) + " undated matches not in player table (RLP 58410 Super League 2023 has no date)") if ((x.status != "Completed").any() or x.date.isna().any()) else "Completed matches with a date only"))
    if c in ("NRL", "NRLW", "State of Origin", "Women's State of Origin"):
        mx = nm_[(nm_.competition == c) & (nm_.year == y)]
        rowsC.append(dict(sport="Rugby league", competition=c, year=y, source="nrl.com (nrlcom_player_year)", matches_in_source=len(mx),
                          matches_with_player_rows=int(mx.nrl_match_id.isin(nstat_matches).sum()), player_year_rows=int(nrl_o.get((c, int(y)), 0)),
                          stats_available="~55 counting stats incl. minutes, runs, run metres, tackles, errors, kicks, line breaks", note="NRLW 2021 season = calendar 2022"))
    if c == "Super League":
        mx = slm2[slm2.year == y]
        so_y = so[so.year == int(y)]
        rowsC.append(dict(sport="Rugby league", competition=c, year=y, source="superleague.co.uk (superleague_player_year)", matches_in_source=len(mx),
                          matches_with_player_rows=int(mx.report_id.isin(sl_with).sum()), player_year_rows=len(so_y),
                          stats_available="PARTIAL Opta table (tries, tackles, metres, errors ...)",
                          note=f"matches with >=17 rows both sides: {int(mx.report_id.isin(sl_full).sum())}; rows missing in source"))
cov = pd.DataFrame(rowsC)
nots = [dict(sport="Rugby league", competition=c, year="2021-2026", source="none", matches_in_source=0, matches_with_player_rows=0, player_year_rows=0,
             stats_available="", note=nt) for c, nt in [
    ("Championship / League 1 / Challenge Cup / pre-season", "not downloaded (never requested)"),
    ("Women's internationals", "not downloaded"),
    ("NRL Women's 2026 finals after 2026-10-04 / RL World Cup 2026 after 2026-11-21", "not checked on nrl.com (competition ids unknown) per README"),
]]
cov = pd.concat([cov, pd.DataFrame(nots)], ignore_index=True)
cov.to_csv(os.path.join(OUT, "data", "coverage_by_competition_year.csv"), index=False)
P(cov.to_string(index=False))
log.close()
