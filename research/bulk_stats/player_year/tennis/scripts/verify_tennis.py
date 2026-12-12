#!/usr/bin/env python3 -I
"""Checks 1-3 for the tennis player-year tables (run after build_tennis_player_year.py).  Writes verify_tennis.log + verify_*.csv
and data/coverage_by_competition_year.csv."""
import os, re, csv, gzip, random
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
R2 = os.path.join(B, "tennis_r2", "data")
R1 = os.path.join(B, "tennis", "data")
CUTOFF = "2026-12-09"
log = open(os.path.join(OUT, "verify_tennis.log"), "w")


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    log.write(s + "\n")


def outp(name):
    for ext in (".csv", ".csv.gz"):
        f = os.path.join(OUT, "data", name + ext)
        if os.path.exists(f):
            return pd.read_csv(f, low_memory=False, dtype={"source_player_id": str})
    raise FileNotFoundError(name)


SOURCES = ["tml", "wta_api", "mcp", "slams2026", "slams2026_dayfeed", "te_round1", "te_lower"]
SURF = {s: outp(f"{s}_player_year_surface") for s in SOURCES}
ALL = {s: outp(f"{s}_player_year_allsurf") for s in SOURCES}

# ================================================================== CHECK 1
P("=== CHECK 1a: every match has one winner and one loser, so per competition-year the totals of matches won = matches lost,")
P("             sets won = sets lost and games won = games lost across all players (singles and doubles alike) ===")
rows = []
for s in SOURCES:
    if s == "mcp":
        continue
    d = ALL[s]
    for (c, y), g in d.groupby(["competition", "year"]):
        rows.append(dict(source=s, competition=c, year=y, players=len(g), matches_won=g.matches_won.sum(), matches_lost=g.matches_lost.sum(),
                         sets_won=g.sets_won.sum(), sets_lost=g.sets_lost.sum(), games_won=g.games_won.sum(), games_lost=g.games_lost.sum()))
c1 = pd.DataFrame(rows)
c1["won_eq_lost"] = c1.matches_won == c1.matches_lost
c1["sets_eq"] = c1.sets_won == c1.sets_lost
c1["games_eq"] = c1.games_won == c1.games_lost
c1.to_csv(os.path.join(OUT, "verify_check1_win_loss_symmetry.csv"), index=False)
P(c1.groupby("source")[["won_eq_lost", "sets_eq", "games_eq"]].agg(["sum", "count"]).to_string())
bad = c1[~(c1.won_eq_lost & c1.sets_eq & c1.games_eq)]
P("competition-years where a symmetry fails:", len(bad), "(a set count differs when a retirement leaves an unfinished set that one side is credited with in the source; see csv)")
P(bad[["source", "competition", "year", "matches_won", "matches_lost", "sets_won", "sets_lost", "games_won", "games_lost"]].head(30).to_string(index=False))

P("=== CHECK 1b: TML output totals vs sum of w_/l_ columns of the raw match rows (aces, df, svpt, minutes, bp) per year ===")
t = pd.read_csv(os.path.join(R2, "tml_matches.csv.gz"), low_memory=False)
t["date"] = pd.to_datetime(t.tourney_date.astype(str), format="%Y%m%d").dt.strftime("%Y-%m-%d")
t = t[(t.date <= CUTOFF)].drop_duplicates(["tourney_id", "match_num", "winner_id", "loser_id"])
t["year"] = t.date.str[:4].astype(int)
wo = t.score.fillna("").str.lower().str.contains("w/o|walkover")
t = t[~wo]
rows = []
for y, g in t.groupby("year"):
    o = ALL["tml"][ALL["tml"].year == y]
    rows.append(dict(year=y, raw_aces=g.w_ace.sum() + g.l_ace.sum(), out_aces=o.aces.sum(), raw_df=g.w_df.sum() + g.l_df.sum(), out_df=o.double_faults.sum(),
                     raw_svpt=g.w_svpt.sum() + g.l_svpt.sum(), out_svpt=o.service_points.sum(), raw_bpfaced=g.w_bpFaced.sum() + g.l_bpFaced.sum(), out_bpfaced=o.bp_faced.sum(),
                     raw_minutes_x2=2 * g.minutes.sum(), out_minutes=o.minutes.sum(), matches=len(g), out_matches_played_half=o.matches_played.sum() / 2))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(OUT, "verify_check1_tml_totals.csv"), index=False)
P(r.to_string(index=False))

P("=== CHECK 1c: WTA API: per-set stats (set 1..n) sum to whole-match stats (set 0); winner code vs result_string; num_sets vs set scores ===")
s_ = pd.read_csv(os.path.join(R2, "wta_match_stats.csv.gz"), low_memory=False)
K = ["tournament_group_id", "tournament_year", "event_id", "match_id", "side"]
cols = ["aces", "dblflt", "ptswon1stserv", "ptsplayed1stserv", "ptstotwonserv", "totservplayed", "breakptsconv", "breakptsplayed", "servgamesplayed", "totptswon", "acesss"]
m0 = s_[s_.set_num == 0].set_index(K)[cols]
ms = s_[s_.set_num > 0].groupby(K)[cols].sum()
j = m0.join(ms, rsuffix="_sets", how="inner")
res = []
for c in cols:
    res.append(dict(stat=c, match_side_rows=len(j), equal=int((j[c] == j[c + "_sets"]).sum()), differ=int((j[c] != j[c + "_sets"]).sum())))
r = pd.DataFrame(res)
r.to_csv(os.path.join(OUT, "verify_check1_wta_set_vs_match.csv"), index=False)
P(r.to_string(index=False))
P("acesss equals aces in", int((m0.aces == m0.acesss).sum()), "of", len(m0), "(column 'acesss' is not kept in the output)")
w = pd.read_csv(os.path.join(R2, "wta_matches.csv.gz"), low_memory=False)
w = w[w.match_state == "F"]
wo_ = w[w.winner.isin([6, 7])]
ok = 0
for _, r_ in wo_.iterrows():
    first = str(r_.result_string).split(" d ")[0]
    side = "a" if r_.winner == 6 else "b"
    ln = str(r_[f"player_name_last_{side}"])
    ok += ln.split()[-1].lower() in first.lower()
P("walkover rows (winner 6/7):", len(wo_), "; result_string winner name matches the side implied by the code in", ok)
rt = w[w.winner.isin([4, 5])]
ok = 0
for _, r_ in rt.iterrows():
    first = str(r_.result_string).split(" d ")[0]
    side = "a" if r_.winner == 4 else "b"
    ok += str(r_[f"player_name_last_{side}"]).split()[-1].lower() in first.lower()
P("retirement rows (winner 4/5):", len(rt), "; result_string winner name matches in", ok)

P("=== CHECK 1d: Slams 2026 stats: serve points of one player = return points played by the opponent; service points won + opponent return points won = serve points ===")
from collections import defaultdict
st = defaultdict(dict)
for t_, f in (("us_open", "usopen"), ("wimbledon", "wimbledon")):
    x = pd.read_csv(os.path.join(R2, f"{f}2026_match_stats.csv.gz"), low_memory=False, dtype={"value": str})
    x = x[(x.scope == "match") & x.stat.isin(["t_p", "t_p_w", "t_rtn_p", "t_rtn_p_w", "t_ace"])]
    for mid, tn, sname, v in zip(x.match_id, x.team_no, x.stat, x.value):
        st[(t_, mid)].setdefault(int(tn), {})[sname] = float(v)
n = e1 = e2 = 0
for k, d in st.items():
    if 1 in d and 2 in d and all(q in d[1] and q in d[2] for q in ("t_p", "t_rtn_p", "t_p_w", "t_rtn_p_w")):
        n += 1
        e1 += d[1]["t_p"] == d[2]["t_rtn_p"] and d[2]["t_p"] == d[1]["t_rtn_p"]
        e2 += d[1]["t_p_w"] + d[2]["t_rtn_p_w"] == d[1]["t_p"] and d[2]["t_p_w"] + d[1]["t_rtn_p_w"] == d[2]["t_p"]
P("US Open + Wimbledon matches compared:", n, "; serve pts = opponent return pts:", e1, "; serve pts won + opp return pts won = serve pts:", e2)
sl = ALL["slams2026"]
P("slams2026 output: sum of service_points", float(sl.service_points.sum()), "vs sum of return_points_played", float(sl.return_points_played.sum()),
  "(RG feed has return points played only for part)")

P("=== CHECK 1e: TennisExplorer round-one: parsed sets vs source winner_sets/loser_sets (completed matches) ===")
m = pd.read_csv(os.path.join(R1, "matches.csv"), low_memory=False)
import importlib.util
spec = importlib.util.spec_from_file_location("bt", os.path.join(HERE, "build_tennis_player_year.py"))
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)
cm = m[m.status == "completed"]
agree = tot = 0
for sc, a, b in zip(cm.score, cm.winner_sets, cm.loser_sets):
    p = bt.parse_score(sc)
    tot += 1
    agree += (p["sets_w"] == a) and (p["sets_l"] == b)
P("completed TE round-one matches:", tot, "; parsed sets equal source winner_sets/loser_sets:", agree)
P("output te_round1 matches_played total / 2 =", ALL["te_round1"].matches_played.sum() / 2, "; source rows not walkover_or_unplayed:", int((m.status != "walkover_or_unplayed").sum()))

P("=== CHECK 1f: MCP: Total row vs sum of per-set rows (aces, double faults, serve points) ===")
o = pd.read_csv(os.path.join(R2, "mcp_stats_Overview.csv.gz"), low_memory=False)
tot_ = o[o["set"] == "Total"].drop_duplicates(["tour", "match_id", "player"]).set_index(["tour", "match_id", "player"])
sets_ = o[o["set"] != "Total"].groupby(["tour", "match_id", "player"])[["aces", "dfs", "serve_pts", "winners", "unforced"]].sum()
j = tot_[["aces", "dfs", "serve_pts", "winners", "unforced"]].join(sets_, rsuffix="_sets", how="inner")
P("MCP player-matches:", len(j), {c: int((j[c] == j[c + "_sets"]).sum()) for c in ["aces", "dfs", "serve_pts", "winners", "unforced"]})

# ================================================================== CHECK 2
P("=== CHECK 2: 20 random player-rows per output table recomputed from raw match rows (independent code, csv module) ===")
random.seed(20261212)


def opencsv(path):
    return gzip.open(path, "rt", newline="") if path.endswith(".gz") else open(path, newline="")


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


hand = []


def record(tab, rowid, ok, detail):
    hand.append(dict(table=tab, row=rowid, ok=bool(ok), detail=str(detail)[:300]))


# --- TML
raw = [r for r in csv.DictReader(opencsv(os.path.join(R2, "tml_matches.csv.gz")))]
LV = {"G": "ATP Grand Slam singles", "M": "ATP Masters 1000 singles", "500": "ATP 500 singles", "250": "ATP 250 singles", "A": "ATP Tour (other) singles",
      "F": "ATP Finals singles", "D": "Davis Cup singles (TML)", "O": "Olympics singles (TML)"}
seen = set()
rec = []
for r in raw:
    k = (r["tourney_id"], r["match_num"], r["winner_id"], r["loser_id"])
    if k in seen:
        continue
    seen.add(k)
    rec.append(r)
d = SURF["tml"]
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    played = won = lost = aces = svpt = 0
    for r in rec:
        if LV.get(r["tourney_level"], "ATP other singles") != x.competition or r["tourney_date"][:4] != str(x.year):
            continue
        if (r["surface"] or "unknown") != x.surface:
            continue
        if "w/o" in r["score"].lower() or "walkover" in r["score"].lower():
            continue
        for me, pre in (("winner_id", "w_"), ("loser_id", "l_")):
            if r[me] == x.source_player_id:
                played += 1
                won += me == "winner_id"
                lost += me == "loser_id"
                a = fnum(r[pre + "ace"])
                aces += a or 0
                svpt += fnum(r[pre + "svpt"]) or 0
    ok = played == x.matches_played and won == x.matches_won and lost == x.matches_lost and aces == (x.aces if pd.notna(x.aces) else 0) and svpt == (x.service_points if pd.notna(x.service_points) else 0)
    record("tml_player_year_surface", i, ok, (x.competition, x.year, x.surface, x.player_name_source, played, x.matches_played, aces, x.aces))
# --- WTA
mw = pd.read_csv(os.path.join(R2, "wta_matches.csv.gz"), low_memory=False)
sw = pd.read_csv(os.path.join(R2, "wta_match_stats.csv.gz"), low_memory=False)
tw = pd.read_csv(os.path.join(R2, "wta_tournaments.csv"), low_memory=False).drop_duplicates(["tournament_group_id", "year"])
mw = mw[mw.match_state == "F"].merge(tw[["tournament_group_id", "year", "level", "surface"]].rename(columns={"year": "tournament_year"}), on=["tournament_group_id", "tournament_year"], how="left")
d = SURF["wta_api"]
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    pid = str(x.source_player_id)
    won = lost = played = 0
    aces = 0
    cmp_ = x.competition
    parts = cmp_.split()
    fmt = {"singles": "S", "doubles": "D", "mixed": "X"}[parts[-2]]
    lq = "Q" if parts[-1] == "qualifying" else "M"
    sub = mw[(mw.draw_match_type == fmt) & (mw.match_time_stamp.str[:4] == str(x.year)) & (mw.surface.fillna("unknown") == x.surface)]
    sub = sub[sub.level.map(lambda L: (L if str(L).startswith("WTA") else "WTA " + str(L))) == " ".join(parts[:-2])]
    sub = sub[(sub.draw_level_type == lq) | ((lq == "M") & (sub.draw_level_type == "X"))]
    for _, r in sub.iterrows():
        side = None
        for sd in ("a", "b"):
            for suf in ("", "2"):
                if str(r[f"player_id_{sd}{suf}"]).replace(".0", "") == pid:
                    side = sd.upper()
        if side is None or r.winner not in (2, 3, 4, 5):
            continue
        played += 1
        win = (r.winner in (2, 4) and side == "A") or (r.winner in (3, 5) and side == "B")
        won += win
        lost += not win
        q = sw[(sw.tournament_group_id == r.tournament_group_id) & (sw.tournament_year == r.tournament_year) & (sw.event_id == r.event_id) & (sw.match_id == r.match_id) & (sw.set_num == 0) & (sw.side == side)]
        if len(q):
            aces += q.aces.iloc[0]
    exp_aces = x.aces if pd.notna(x.aces) else 0
    ok = played == x.matches_played and won == x.matches_won and lost == x.matches_lost and aces == exp_aces
    record("wta_api_player_year_surface", i, ok, (x.competition, x.year, x.surface, x.player_name_source, played, x.matches_played, aces, x.aces))
# --- MCP
mm = pd.read_csv(os.path.join(R2, "mcp_matches.csv.gz"), low_memory=False)
mm["date"] = pd.to_datetime(mm.Date.astype("Int64").astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
oo = o[o["set"] == "Total"].drop_duplicates(["tour", "match_id", "player"])
oo = oo.merge(mm[["tour", "match_id", "date", "Surface"]].drop_duplicates(["tour", "match_id"]), on=["tour", "match_id"], how="left")
d = SURF["mcp"]
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    tour = x.competition.split()[2]
    q = oo[(oo.tour == tour) & (oo.player == x.source_player_id) & (oo.date.str[:4] == str(x.year)) & (oo.Surface.fillna("unknown") == x.surface)]
    ok = len(q) == x.matches_charted and q.aces.sum() == x.aces and q.serve_pts.sum() == x.service_points and q.unforced.sum() == x.unforced_errors
    record("mcp_player_year_surface", i, ok, (x.competition, x.year, x.surface, x.player_name_source, len(q), x.matches_charted))
# --- Slams (stats)
d = SURF["slams2026"]
sstat = {}
for t_, f in (("us_open", "usopen"), ("wimbledon", "wimbledon"), ("roland_garros", "rolandgarros")):
    x = pd.read_csv(os.path.join(R2, f"{f}2026_match_stats.csv.gz"), low_memory=False, dtype={"value": str, "match_id": str})
    x = x[(x.scope == "match") & x.stat.isin(["t_ace", "aces"])]
    for mid, tn, v in zip(x.match_id, x.team_no, x.value):
        sstat[(t_, str(mid), int(tn))] = float(v)
slm = {}
for t_, f in (("us_open", "usopen"), ("wimbledon", "wimbledon"), ("roland_garros", "rolandgarros")):
    slm[t_] = pd.read_csv(os.path.join(R2, f"{f}2026_matches.csv"), low_memory=False, dtype={"match_id": str, "team1_player_id": str, "team2_player_id": str})
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    pref = [(k, v) for k, v in (("US Open", "us_open"), ("Wimbledon", "wimbledon"), ("Roland-Garros", "roland_garros")) if x.competition.startswith(k)][0]
    t_ = pref[1]
    ev = x.competition[len(pref[0]) + 1:]
    mt = slm[t_]
    mt = mt[mt.event_name == ev]
    played = won = 0
    aces = 0
    for _, r in mt.iterrows():
        for tm in (1, 2):
            if str(r[f"team{tm}_player_id"]) == str(x.source_player_id) and str(r.status).lower() != "walkover" and pd.notna(r.match_date):
                played += 1
                won += r.winner == tm
                aces += sstat.get((t_, str(r.match_id), tm), 0)
    exp = x.aces if pd.notna(x.aces) else 0
    record("slams2026_player_year_surface", i, played == x.matches_played and won == x.matches_won and aces == exp, (x.competition, x.player_name_source, played, x.matches_played, aces, exp))
# --- Day feed
dm = pd.read_csv(os.path.join(R2, "slams2026_day_feed_matches.csv"), low_memory=False, dtype=str)
d = SURF["slams2026_dayfeed"]
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    t_ = "us_open" if x.competition.startswith("US Open") else "wimbledon"
    ev = x.competition.split(" ", 2)[2] if x.competition.startswith("US Open") else x.competition.split(" ", 1)[1]
    sub = dm[(dm.tournament == t_) & (dm.event_name == ev)]
    played = won = 0
    for _, r in sub.iterrows():
        for tm in ("1", "2"):
            ids = [r.get(f"team{tm}_player_a_id"), r.get(f"team{tm}_player_b_id")]
            if str(x.source_player_id) in [str(z) for z in ids if isinstance(z, str)] and r.status != "Walkover":
                played += 1
                won += r.winner == tm
    record("slams2026_dayfeed_player_year_surface", i, played == x.matches_played and won == x.matches_won, (x.competition, x.player_name_source, played, x.matches_played))
# --- TE round one
d = SURF["te_round1"]
mr = pd.read_csv(os.path.join(R1, "matches.csv"), low_memory=False)
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    tour = x.competition.split()[1]
    q = mr[(mr.tour == tour) & (mr.date.str[:4] == str(x.year)) & (mr.surface == x.surface)]
    q = q[q.tier.str.replace(" (inferred)", "", regex=False).map(lambda t: f"TE {tour} {t} singles") == x.competition]
    q = q[q.status != "walkover_or_unplayed"]
    won = int((q.winner_id == x.source_player_id).sum())
    lost = int((q.loser_id == x.source_player_id).sum())
    sw_ = q[q.winner_id == x.source_player_id].winner_sets.sum() + q[q.loser_id == x.source_player_id].loser_sets.sum()
    record("te_round1_player_year_surface", i, won == x.matches_won and lost == x.matches_lost and sw_ == x.sets_won, (x.competition, x.player_name_source, won, x.matches_won, lost, x.matches_lost, sw_, x.sets_won))
# --- TE lower
import glob
ml = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted(glob.glob(os.path.join(R2, "te_lower_matches_20*.csv")))], ignore_index=True)
ml = ml[ml.date.notna() & (ml.date <= CUTOFF)]
d = SURF["te_lower"]
for i in random.sample(range(len(d)), 20):
    x = d.iloc[i]
    tour = x.competition.split()[1]
    cc = " ".join(x.competition.split()[2:-1])
    q = ml[(ml.tour == tour) & (ml.date.str[:4] == str(x.year)) & (ml.competition_class.astype(str).str.split(" \\(").str[0] == cc)]
    q = q[(q.side1_id == x.source_player_id) | (q.side2_id == x.source_player_id)]
    q = q[q.side1_sets.notna() & q.side2_sets.notna() & (q.side1_sets != q.side2_sets) & q.score.notna()]
    won = int(((q.side1_id == x.source_player_id) & (q.side1_sets > q.side2_sets)).sum() + ((q.side2_id == x.source_player_id) & (q.side2_sets > q.side1_sets)).sum())
    record("te_lower_player_year_surface", i, won == x.matches_won and len(q) == x.matches_played, (x.competition, x.player_name_source, won, x.matches_won, len(q), x.matches_played))
h = pd.DataFrame(hand)
h.to_csv(os.path.join(OUT, "verify_check2_handcheck.csv"), index=False)
P(h.groupby("table").ok.agg(["sum", "count"]).to_string())
P("failures:", h[~h.ok].to_dict("records"))

# ================================================================== CHECK 3 coverage
rows = []
descr = {"tml": "TML ATP tour-level singles with serve stats (to 2026-01-21)", "wta_api": "WTA official API with serve stats", "mcp": "Match Charting Project charted subset (stats, no results)",
         "slams2026": "Slam 2026 official feeds singles with stats", "slams2026_dayfeed": "Slam 2026 day feeds, results only incl. doubles",
         "te_round1": "TennisExplorer ATP/WTA tour-level singles results only", "te_lower": "TennisExplorer lower tiers results only"}
HAS_STATS = {"tml", "wta_api", "mcp", "slams2026"}
for s in SOURCES:
    d = ALL[s]
    for (c, y), g in d.groupby(["competition", "year"]):
        mp = g.matches_played.sum() if "matches_played" in g else g.matches_charted.sum()
        mws = g.matches_with_stats.sum() if "matches_with_stats" in g else mp
        rows.append(dict(sport="Tennis", source=s, source_description=descr[s], competition=c, year=y, player_year_rows=len(g),
                         player_matches=int(mp), player_matches_with_serve_stats=int(mws) if s in HAS_STATS else 0,
                         per_match_stats="yes" if s in HAS_STATS else "NO (results only)",
                         note="singles/doubles are separate competitions; doubles stats are team stats given to both partners" if s == "wta_api" else ""))
cov = pd.DataFrame(rows)
# competitions / sources with no per-player table at all
none = [("ATP tour-level singles after 2026-01-21 (serve stats)", "no permitted source (TML stopped; atptour.com refused); only charted matches in MCP and the 4 slam feeds"),
        ("ATP/WTA Grand Slams 2021-2024 serve stats (WTA API lists slams only from 2025; slam sites unreachable)", "no per-match stats; results only in TennisExplorer"),
        ("ITF men / ITF women match stats", "none: ITF match lists never fetched; TennisExplorer ITF women results only (te_lower)"),
        ("ATP Challenger / WTA 125 (ATP side) serve stats", "WTA 125 has stats in the WTA API; ATP Challenger results only"),
        ("Davis Cup / BJK Cup / United Cup serve stats", "none (official pages carry rosters only); results via TML (Davis Cup singles) and TennisExplorer"),
        ("Doubles (ATP, Grand Slam 2021-2025, Challenger, ITF)", "no doubles source except WTA API doubles and slam 2026 day feed"),
        ("Slam 2026 doubles stats", "day feed has results only")]
cov = pd.concat([cov, pd.DataFrame([dict(sport="Tennis", source="none", source_description=a, competition=a, year="2021-2026", player_year_rows=0, player_matches=0,
                                         player_matches_with_serve_stats=0, per_match_stats="NO", note=b) for a, b in none])], ignore_index=True)
cov.to_csv(os.path.join(OUT, "data", "coverage_by_competition_year.csv"), index=False)
P("coverage rows:", len(cov))
P(cov[cov.source.isin(["tml", "wta_api"])].groupby(["source", "year"])[["player_matches", "player_matches_with_serve_stats"]].sum().to_string())
log.close()
