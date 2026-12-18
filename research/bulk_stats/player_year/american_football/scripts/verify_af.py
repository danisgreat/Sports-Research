#!/usr/bin/env python3 -I
"""Checks 1-3 for the American football player-year tables (run after build_af_player_year.py)."""
import os, re, csv, gzip, random, importlib.util
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
R2 = os.path.join(B, "american_football_r2", "data")
FOX = os.path.join(B, "fox_r2", "data", "nfl")
CUTOFF = "2026-12-09"
log = open(os.path.join(OUT, "verify_af.log"), "w")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    log.write(s + "\n")


spec = importlib.util.spec_from_file_location("bf", os.path.join(HERE, "build_af_player_year.py"))
bf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bf)


def outp(name):
    for ext in (".csv", ".csv.gz"):
        f = os.path.join(OUT, "data", name + ext)
        if os.path.exists(f):
            return pd.read_csv(f, low_memory=False, dtype={"source_player_id": str})
    raise FileNotFoundError(name)


def xy(s):
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", str(s))
    return (int(m.group(1)), int(m.group(2))) if m else (np.nan, np.nan)


# ================================================================== CHECK 1: Fox NFL player lines vs team totals
P("=== CHECK 1a: Fox NFL, per game x team: sum of player lines vs the 'TOTALS' team rows of team_game_stats ===")
long, raw, dups, games = bf.fox_long()
long = long[(long.date <= CUTOFF)]
tg = pd.read_csv(os.path.join(FOX, "team_game_stats.csv"), low_memory=False)
MAPT = {("PASSING TOTALS", "COM"): ("pass_completions", "pass_attempts"), ("PASSING TOTALS", "YDS"): "pass_yards", ("PASSING TOTALS", "TD"): "pass_td", ("PASSING TOTALS", "INT"): "pass_int_thrown",
        ("RUSHING TOTALS", "ATT"): "rush_att", ("RUSHING TOTALS", "YDS"): "rush_yards", ("RUSHING TOTALS", "TD"): "rush_td",
        ("RECEIVING TOTALS", "REC"): "receptions", ("RECEIVING TOTALS", "TGT"): "targets", ("RECEIVING TOTALS", "YDS"): "rec_yards", ("RECEIVING TOTALS", "TD"): "rec_td",
        ("DEFENSIVE TOTALS", "TCK"): "tackles_total", ("DEFENSIVE TOTALS", "SOL"): "tackles_solo", ("DEFENSIVE TOTALS", "SCK"): "sacks", ("DEFENSIVE TOTALS", "TFL"): "tackles_for_loss",
        ("DEFENSIVE TOTALS", "INT"): "def_interceptions", ("DEFENSIVE TOTALS", "PD"): "passes_defended", ("DEFENSIVE TOTALS", "TD"): "def_td",
        ("FUMBLES TOTALS", "FUM"): "fumbles", ("FUMBLES TOTALS", "LST"): "fumbles_lost", ("FUMBLES TOTALS", "FF"): "fumbles_forced", ("FUMBLES TOTALS", "REC"): "fumbles_recovered",
        ("KICK RETURN TOTALS", "RET"): "kr_returns", ("KICK RETURN TOTALS", "YDS"): "kr_yards", ("KICK RETURN TOTALS", "TD"): "kr_td",
        ("PUNT RETURN TOTALS", "RET"): "pr_returns", ("PUNT RETURN TOTALS", "YDS"): "pr_yards", ("PUNT RETURN TOTALS", "TD"): "pr_td",
        ("KICKING TOTALS", "FG"): ("fg_made", "fg_att"), ("KICKING TOTALS", "XP"): ("xp_made", "xp_att"), ("KICKING TOTALS", "PTS"): "kicking_points",
        ("PUNTING TOTALS", "NO"): "punts", ("PUNTING TOTALS", "20"): "punts_inside_20", ("PUNTING TOTALS", "TB"): "punt_touchbacks", ("PUNTING TOTALS", "BLK"): "punts_blocked"}
side = long.merge(games[["game_id", "away_abbr", "home_abbr"]], on="game_id")
side["side"] = np.where(side.team_abbr == side.away_abbr, "away", np.where(side.team_abbr == side.home_abbr, "home", None))
ps = side.groupby(["game_id", "side"])[bf.FOX_STATS].sum(min_count=1)
tt = tg[tg.group.isin({g for g, _ in MAPT})]
piv = {}
for (g, st), dst in MAPT.items():
    x = tt[(tt.group == g) & (tt.stat == st)]
    for gid, sd, v in zip(x.game_id, x.side, x.value):
        if isinstance(dst, tuple):
            a, b = xy(v)
            piv.setdefault((gid, sd), {})[dst[0]] = a
            piv.setdefault((gid, sd), {})[dst[1]] = b
        else:
            piv.setdefault((gid, sd), {})[dst] = pd.to_numeric(v, errors="coerce")
team = pd.DataFrame(piv).T
team.index.names = ["game_id", "side"]
j = ps.join(team, rsuffix="_team", how="inner")
gt = games.set_index("game_id").game_type
rows = []
for c in bf.FOX_STATS:
    if c + "_team" not in j:
        continue
    a = j[c].fillna(0)
    b = j[c + "_team"].fillna(0)
    rows.append(dict(stat=c, team_games=len(j), equal=int((a == b).sum()), differ=int((a != b).sum()), net_player_minus_team=float((a - b).sum())))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_fox_nfl_team_totals.csv"), index=False)
P(r.to_string(index=False))
d = j.reset_index()
d["season"] = d.game_id.map(games.set_index("game_id").season)
d["game_type"] = d.game_id.map(gt)
d["any_diff"] = False
for c in bf.FOX_STATS:
    if c + "_team" in d:
        d["any_diff"] |= (d[c].fillna(0) != d[c + "_team"].fillna(0))
rr = d.groupby(["season", "game_type"]).agg(team_games=("game_id", "size"), all_stats_equal=("any_diff", lambda s: int((~s).sum()))).reset_index()
rr.to_csv(os.path.join(OUT, "verify_check1_fox_nfl_by_comp_year.csv"), index=False)
P(rr.to_string(index=False))
P("=== CHECK 1b: Fox NFL points: 6 x (rush TD + rec TD + KR TD + PR TD + defensive TD) + kicking points vs final score (2-pt tries and safeties are not in the lines) ===")
ps2 = ps.copy()
ps2["pts"] = 6 * (ps2.rush_td.fillna(0) + ps2.rec_td.fillna(0) + ps2.kr_td.fillna(0) + ps2.pr_td.fillna(0) + ps2.def_td.fillna(0)) + ps2.kicking_points.fillna(0)
ps2 = ps2.reset_index()
gm = games.set_index("game_id")
ps2["score"] = [gm.at[g, "away_score"] if s == "away" else gm.at[g, "home_score"] for g, s in zip(ps2.game_id, ps2.side)]
ps2["season"] = ps2.game_id.map(gm.season)
ps2["game_type"] = ps2.game_id.map(gm.game_type)
ps2["diff"] = ps2.pts - ps2.score
sc = ps2.groupby(["season", "game_type"]).agg(team_games=("diff", "size"), points_eq_score=("diff", lambda s: int((s == 0).sum())), sum_diff=("diff", "sum")).reset_index()
sc.to_csv(os.path.join(OUT, "verify_check1_fox_nfl_points_vs_score.csv"), index=False)
P(sc.to_string(index=False))
P("=== CHECK 1c: Fox NFL output player-year summed per competition-year vs game-level player sums ===")
fo = outp("fox_nfl_player_year")
lg = long[long.date >= "2021-01-01"].copy()
lg["competition"] = "NFL " + lg.game_type.fillna("unknown")
lg["year"] = lg.date.str[:4].astype(int)
a = fo.groupby(["competition", "year"])[bf.FOX_STATS].sum()
b = lg.groupby(["competition", "year"])[bf.FOX_STATS].sum()
P("max abs difference output vs game-level:", float((a - b).abs().max().max()))

# ================================================================== CFB
P("=== CHECK 1d: ESPN college football, per game x team: player sums vs cfb_team_box ===")
cl, cstats, craw, cdups, sched = bf.cfb_long()
cl = cl[(cl.date.notna()) & (cl.date <= CUTOFF)]
tb = pd.read_csv(os.path.join(R2, "cfb_team_box.csv.gz"), low_memory=False).drop_duplicates(["game_id", "team_id"])
ps = cl.groupby(["game_id", "team_id"])[cstats].sum(min_count=1)
ca = tb.completionAttempts.map(xy)
tb["pass_completions"] = [a for a, b in ca]
tb["pass_attempts"] = [b for a, b in ca]
tb = tb.set_index(["game_id", "team_id"]).rename(columns={"netPassingYards": "pass_yards_net", "rushingYards": "rush_yards", "rushingAttempts": "rush_att", "interceptions": "pass_int_thrown", "fumblesLost": "fumbles_lost"})
j = ps.join(tb[["pass_completions", "pass_attempts", "pass_yards_net", "rush_yards", "rush_att", "pass_int_thrown", "fumbles_lost"]], rsuffix="_team", how="inner")
rows = []
for c, t_ in [("pass_completions", "pass_completions_team"), ("pass_attempts", "pass_attempts_team"), ("pass_yards", "pass_yards_net"), ("rush_yards", "rush_yards_team"),
              ("rush_att", "rush_att_team"), ("pass_int_thrown", "pass_int_thrown_team"), ("fumbles_lost", "fumbles_lost_team")]:
    x = j[[c, t_]].dropna(how="all").fillna(0)
    rows.append(dict(player_stat=c, team_stat=t_, team_games=len(x), equal=int((x[c] == x[t_]).sum()), differ=int((x[c] != x[t_]).sum()), net_player_minus_team=float((x[c] - x[t_]).sum())))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_cfb_team_box.csv"), index=False)
P(r.to_string(index=False))
P("(pass_yards player sum is gross; team netPassingYards is net of sack yards, so differences there are expected; ESPN rushing excludes/includes sacks inconsistently, kept as recorded)")
P("=== CHECK 1e: ESPN college football points from lines (6 x TDs + kicking points) vs schedule scores, by season ===")
cl2 = cl.copy()
cl2["td6"] = 6 * (cl2.rush_td.fillna(0) + cl2.rec_td.fillna(0) + cl2.kr_td.fillna(0) + cl2.pr_td.fillna(0) + cl2.int_return_td.fillna(0) + cl2.def_td.fillna(0))
cl2["pts"] = cl2.td6 + cl2.kicking_points.fillna(0)
tp = cl2.groupby(["game_id", "team_id"]).pts.sum().reset_index()
s2 = sched.set_index("game_id")
tp["score"] = [s2.at[g, "home_score"] if t == s2.at[g, "home_id"] else (s2.at[g, "away_score"] if t == s2.at[g, "away_id"] else np.nan) for g, t in zip(tp.game_id, tp.team_id)]
tp["season"] = tp.game_id.map(s2.season)
tp["diff"] = tp.pts - tp.score
sc = tp.groupby("season").agg(team_games=("diff", "size"), points_eq_score=("diff", lambda s: int((s == 0).sum())), sum_diff=("diff", "sum")).reset_index()
sc.to_csv(os.path.join(OUT, "verify_check1_cfb_points_vs_score.csv"), index=False)
P(sc.to_string(index=False))
P("(2-point conversions and safeties are not in the lines, so equality is not expected for every game)")
co = outp("cfb_player_year")
cl["year"] = cl.date.str[:4].astype(int)
cmpn = "NCAA football (ESPN, FBS-involved games) "
a = co.groupby("year")[cstats].sum()
b = cl[cl.date >= "2021-01-01"].groupby("year")[cstats].sum()
P("CFB output vs game-level, max abs difference per stat summed:", float((a - b).abs().max().max()))

# ================================================================== CFL
P("=== CHECK 1f: CFL game logs summed per player-season vs the player pages' own season rows (cfl_player_seasons) ===")
a_ = pd.read_csv(os.path.join(R2, "cfl_player_game_logs_2026.csv"), low_memory=False)
b_ = pd.read_csv(os.path.join(R2, "cfl_player_game_logs_before_2026.csv.gz"), low_memory=False)
lg = pd.concat([a_, b_], ignore_index=True).drop_duplicates(["player_id", "fixture_id"])
ss = pd.read_csv(os.path.join(R2, "cfl_player_seasons.csv"), low_memory=False)
CMP = ["rushes", "rushing_yards", "passes_attempted", "passes_succeeded", "passes_succeeded_yards", "receptions", "receptions_yards", "tackles", "tackles_solo",
       "sacks", "points", "games_played", "touchdowns_rushing", "touchdowns_receptions", "touchdowns_passes", "interceptions", "field_goals_succeeded", "punts", "fumbles_forced"]
CMP = [c for c in CMP if c in lg.columns and c in ss.columns]
for c in CMP:
    lg[c] = pd.to_numeric(lg[c], errors="coerce")
    ss[c] = pd.to_numeric(ss[c], errors="coerce")
x = lg[lg.season >= 2021].groupby(["player_id", "season"])[CMP].sum(min_count=1)
y = ss[ss.season >= 2021].groupby(["player_id", "season"])[CMP].sum(min_count=1)
j = x.join(y, rsuffix="_season", how="inner")
rows = []
for c in CMP:
    u = j[[c, c + "_season"]].dropna(how="all").fillna(0)
    rows.append(dict(stat=c, player_seasons=len(u), equal=int((u[c] == u[c + "_season"]).sum()), differ=int((u[c] != u[c + "_season"]).sum()), net_log_minus_season=float((u[c] - u[c + "_season"]).sum())))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_cfl_logs_vs_season_rows.csv"), index=False)
P("player-seasons present in both:", len(j), "; logs-only:", len(x.index.difference(y.index)), "; season-rows-only:", len(y.index.difference(x.index)))
P(r.to_string(index=False))
P("=== CHECK 1g: CFL 2026 game logs summed per team vs cfl_team_season_stats (logs cover only the 566 listed players) ===")
ts = pd.read_csv(os.path.join(R2, "cfl_team_season_stats.csv"), low_memory=False).set_index("team_abbreviation")
l26 = lg[lg.season == 2026].groupby("team_abbreviation")[CMP].sum(min_count=1)
rows = []
for c in ["rushing_yards", "passes_succeeded_yards", "receptions_yards", "receptions", "rushes", "passes_attempted", "sacks", "touchdowns_rushing", "touchdowns_receptions", "touchdowns_passes", "field_goals_succeeded", "punts", "interceptions", "fumbles_forced"]:
    if c in ts.columns and c in l26.columns:
        u = pd.DataFrame({"logs": l26[c], "team": pd.to_numeric(ts[c], errors="coerce")}).dropna()
        rows.append(dict(stat=c, teams=len(u), teams_equal=int((u.logs == u.team).sum()), sum_logs=float(u.logs.sum()), sum_team_table=float(u.team.sum()),
                         ratio=round(float(u.logs.sum() / u.team.sum()), 4) if u.team.sum() else np.nan))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_cfl_team_season.csv"), index=False)
P(r.to_string(index=False))
cflo = outp("cfl_player_year")
P("CFL output rows:", len(cflo), "; output games sum", int(cflo.games.sum()), "vs distinct player-fixture rows dated 2021+ and <= cutoff:",
  int(len(lg[(pd.to_datetime(lg.start_at, utc=True, errors='coerce') - pd.Timedelta(hours=5)).dt.strftime('%Y-%m-%d').between('2021-01-01', CUTOFF)])))

# ================================================================== CHECK 2
P("=== CHECK 2: 20 random player-rows per output table recomputed from raw rows (csv module) ===")
random.seed(20261212)


def opencsv(path):
    return gzip.open(path, "rt", newline="") if path.endswith(".gz") else open(path, newline="")


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


hand = []


def rec(tab, i, ok, det):
    hand.append(dict(table=tab, row=i, ok=bool(ok), detail=str(det)[:300]))


# Fox
FC = {"passing": ("YDS", "pass_yards"), "rushing": ("ATT", "rush_att"), "receiving": ("REC", "receptions"), "defensive": ("TCK", "tackles_total")}
gdict = {r["game_id"]: r for r in csv.DictReader(opencsv(os.path.join(FOX, "games.csv")))}
rawf = {k: list(csv.DictReader(opencsv(os.path.join(FOX, f"player_game_stats_{k}.csv")))) for k in ["passing", "rushing", "receiving", "defensive", "kicking"]}
for i in random.sample(range(len(fo)), 20):
    x = fo.iloc[i]
    ct = x.competition.split(" ", 1)[1]
    ok = True
    det = []
    games_seen = set()
    for k, (src, dst) in FC.items():
        tot = 0.0
        for r in rawf[k]:
            if r["player_uri"] == x.source_player_id and r["team_abbr"] == x.team and r["date"][:4] == str(x.year) and gdict[r["game_id"]]["game_type"] == ct:
                tot += f(r[src]) or 0
        exp = x[dst] if pd.notna(x[dst]) else 0
        ok &= tot == exp
        det.append((dst, tot, exp))
    made = att = 0
    for r in rawf["kicking"]:
        if r["player_uri"] == x.source_player_id and r["team_abbr"] == x.team and r["date"][:4] == str(x.year) and gdict[r["game_id"]]["game_type"] == ct:
            a, b = xy(r["FG"])
            made += 0 if np.isnan(a) else a
            att += 0 if np.isnan(b) else b
    ok &= made == (x.fg_made if pd.notna(x.fg_made) else 0) and att == (x.fg_att if pd.notna(x.fg_att) else 0)
    rec("fox_nfl_player_year", i, ok, (x.competition, x.year, x.team, x.player_name_source, det, made, att))
# CFB
pb = pd.read_csv(os.path.join(R2, "cfb_player_box.csv.gz"), low_memory=False)
sch = pd.read_csv(os.path.join(R2, "cfb_schedules.csv"), low_memory=False).drop_duplicates("game_id").set_index("game_id")
pb["date"] = (pd.to_datetime(pb.game_id.map(sch.game_date), utc=True, errors="coerce") - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
for i in random.sample(range(len(co)), 20):
    x = co.iloc[i]
    q = pb[(pb.athlete_id.astype(str) == str(x.source_player_id)) & (pb.team_id.astype(str) == str(x.team_id)) & (pb.date.str[:4] == str(x.year))]
    q = q[q.game_id.map(sch.season_type).map({2: "regular season", 3: "postseason", 4: "other (all-star/bowl-week)"}).map(lambda t: cmpn + str(t)) == x.competition]
    ok = q.game_id.nunique() == x.games
    det = []
    for dst, col, cat in [("rush_yards", "rushingYards", "rushing"), ("rec_yards", "receivingYards", "receiving"), ("pass_yards", "passingYards", "passing"),
                          ("tackles_total", "totalTackles", "defensive"), ("sacks", "sacks", "defensive")]:
        v = pd.to_numeric(q[q.category == cat][col], errors="coerce").sum()
        exp = x[dst] if pd.notna(x[dst]) else 0
        ok &= abs(v - exp) < 1e-9
        det.append((dst, v, exp))
    v = pd.to_numeric(q[q.category == "interceptions"]["interceptions"], errors="coerce").sum()
    ok &= abs(v - (x.def_interceptions if pd.notna(x.def_interceptions) else 0)) < 1e-9
    v2 = pd.to_numeric(q[q.category == "passing"]["interceptions"], errors="coerce").sum()
    ok &= abs(v2 - (x.pass_int_thrown if pd.notna(x.pass_int_thrown) else 0)) < 1e-9
    rec("cfb_player_year", i, ok, (x.competition, x.year, x.team_name, x.player_name_source, x.games, det))
# CFL
lg["date"] = (pd.to_datetime(lg.start_at, utc=True, errors="coerce") - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
for i in random.sample(range(len(cflo)), 20):
    x = cflo.iloc[i]
    q = lg[(lg.player_id.astype(str) == str(x.source_player_id)) & (lg.team_abbreviation == x.team) & (lg.date.str[:4] == str(x.year))]
    ok = len(q) == x.games
    det = []
    for c in ["rushing_yards", "passes_succeeded_yards", "receptions_yards", "tackles", "sacks", "points", "games_played"]:
        if c in cflo.columns:
            v = pd.to_numeric(q[c], errors="coerce").sum()
            exp = x[c] if pd.notna(x[c]) else 0
            ok &= abs(v - exp) < 1e-9
            det.append((c, v, exp))
    rec("cfl_player_year", i, ok, (x.year, x.team, x.player_name_source, x.games, det))
h = pd.DataFrame(hand)
h.to_csv(os.path.join(OUT, "verify_check2_handcheck.csv"), index=False)
P(h.groupby("table").ok.agg(["sum", "count"]).to_string())
P("failures:", h[~h.ok].to_dict("records"))

# ================================================================== CHECK 3 coverage
P("=== CHECK 3: coverage ===")
rows = []
gp = long.groupby("game_id").size()
gg = games.copy()
gg["year"] = gg.date.str[:4].astype(int)
gg["has_player_lines"] = gg.game_id.isin(gp.index)
ng = pd.read_csv(os.path.join(R2, "nfl_games.csv"), low_memory=False)
ng = ng[(ng.date.astype(str) <= CUTOFF) & (ng.phase.astype(str).str.startswith("FINAL"))]
ng["ct"] = ng.season_type.map({"REG": "regular", "PRE": "preseason", "POST": "postseason"})
ng["year"] = ng.date.astype(str).str[:4].astype(int)
off = ng.groupby(["ct", "year"]).size().to_dict()
for (ct, y), x in gg[gg.date <= CUTOFF].groupby(["game_type", "year"]):
    sub = fo[(fo.competition == "NFL " + ct) & (fo.year == y)]
    rows.append(dict(sport="American football", competition="NFL " + ct, year=y, source="fox_nfl_player_year", games_in_schedule_source=len(x),
                     games_with_player_stats=int(x.has_player_lines.sum()), player_year_rows=len(sub), status="per-player box scores", note=f"games_in_schedule_source = Fox games.csv; official final games in nfl_games.csv (JSON schedule) = {off.get((ct, y), 0)}"))
csch = sched[sched.status == "STATUS_FINAL"].copy()
csch["date"] = (pd.to_datetime(csch.game_date, utc=True, errors="coerce") - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
csch["year"] = csch.date.str[:4].astype(int)
pbg = set(cl.game_id)
for (st_, y), x in csch[csch.date <= CUTOFF].groupby(["season_type", "year"]):
    nm = {2: "regular season", 3: "postseason", 4: "other (all-star/bowl-week)"}.get(st_, str(st_))
    sub = co[co.competition == cmpn + nm]
    rows.append(dict(sport="American football", competition=cmpn + nm, year=y, source="cfb_player_year", games_in_schedule_source=len(x),
                     games_with_player_stats=int(x.game_id.isin(pbg).sum()), player_year_rows=int((sub.year == y).sum()), status="per-player box scores (workaround mirror)",
                     note="mirror ends 2026-11-29: no conference championship week" if y == 2026 else ""))
cg = pd.read_csv(os.path.join(R2, "cfl_games.csv"), low_memory=False)
cg["year"] = cg.date.astype(str).str[:4].astype(int)
cg = cg[(cg.date.astype(str) <= CUTOFF)]
for y in range(2021, 2027):
    n_reg = int(((cg.year == y) & (cg.phase == "regular")).sum())
    sub = cflo[cflo.year == y]
    rows.append(dict(sport="American football", competition="CFL regular season (stats.cfl.ca game logs)", year=y, source="cfl_player_year", games_in_schedule_source=n_reg,
                     games_with_player_stats=int(lg[lg.season == y].fixture_id.nunique()), player_year_rows=len(sub), status="per-player game logs (survivor-only before 2026)",
                     note="only players listed on the 2026 CFL pages; no preseason/playoff logs"))
for y in range(2021, 2027):
    rows.append(dict(sport="American football", competition="CFL postseason / preseason / Grey Cup", year=y, source="cfl_greycup_player_year" if y < 2026 or True else "", games_in_schedule_source="",
                     games_with_player_stats="1 (Grey Cup only)", player_year_rows=int((outp("cfl_greycup_player_year").year == y).sum()), status="Grey Cup individual stats from Wikipedia only",
                     note="no other CFL playoff or preseason player stats"))
for comp, note in [("NFL 2021 season (Fox)", "Fox has 1 game for 2021; NFL JSON mirror (sportsdataverse/nfl-raw) has play-level player stat rows only, not tabled per player (stat-type code dictionary not in the source)"),
                   ("NFL via nfl_play_player_stats (JSON mirror)", "1,093,169 play-level rows 2021-2026 not aggregated: statType codes undefined in the source"),
                   ("nfldata (nflverse/nfldata games, standings, rosters, draft)", "team/schedule/roster data only: no per-player counting stats"),
                   ("NCAA FCS (non-FBS) games", "only FCS opponents of FBS teams appear (ESPN FBS-involved schedule)"),
                   ("UFL, ELF, GFL, LFA, IFAF, U SPORTS, XFL", "Wikipedia season pages only; no per-player stats in any extracted source"),
                   ("CFB conference championships / games after 2026-11-29", "mirror ends 2026-11-29"),
                   ("CFL 2021-2025 players not on 2026 lists", "game logs exist only for the 566 players found on 2026 pages")]:
    rows.append(dict(sport="American football", competition=comp, year="2021-2026", source="none", games_in_schedule_source="", games_with_player_stats=0, player_year_rows=0,
                     status="NO per-player table", note=note))
cov = pd.DataFrame(rows)
cov.to_csv(os.path.join(OUT, "data", "coverage_by_competition_year.csv"), index=False)
P(cov.to_string(index=False))
log.close()
